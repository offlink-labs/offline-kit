"""Exercise native macOS remounts using only two disposable disk images."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect
import uvicorn

repo = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(repo/'tests'), str(repo/'src'), str(repo)]
from music_fixture import populate
from offline_kit.web import create_app

HDI = '/usr/bin/hdiutil'
DISK = '/usr/sbin/diskutil'


def command(*args):
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    if result.returncode:
        raise RuntimeError(f'{Path(args[0]).name} {args[1]} failed: {result.stderr.decode().strip()}')
    return result.stdout


def mounted_image(image):
    matches = [entry for entry in plistlib.loads(command(HDI,'info','-plist'))['images']
               if entry.get('image-path') and Path(entry['image-path']).resolve()==image]
    if len(matches)>1:
        raise RuntimeError('Owned fixture image is attached more than once')
    return matches[0] if matches else None


@contextmanager
def mounted(image, mount):
    if mounted_image(image) or os.path.ismount(mount):
        raise RuntimeError('Fixture destination is already mounted')
    mount.mkdir(exist_ok=True)
    attached = plistlib.loads(command(HDI,'attach','-nobrowse','-noautoopen','-owners','on','-plist',
                                      '-mountpoint',str(mount),str(image)))
    devices = [row['dev-entry'] for row in attached['system-entities'] if row.get('mount-point')==str(mount)]
    if len(devices)!=1 or not re.fullmatch(r'/dev/disk\d+(?:s\d+)*',devices[0]):
        raise RuntimeError('Attach returned an unexpected fixture device')
    device = devices[0]
    def verify():
        owner = mounted_image(image)
        if not owner or not any(row.get('dev-entry')==device and row.get('mount-point')==str(mount)
                                for row in owner['system-entities']):
            raise RuntimeError('Refusing operation because image, mount and device no longer match')
        details=plistlib.loads(command(DISK,'info','-plist',str(mount)))
        if (details.get('DeviceNode')!=device or details.get('MountPoint')!=str(mount)
                or not details.get('VolumeUUID') or not os.path.ismount(mount)):
            raise RuntimeError('Fixture volume identity check failed')
        return details['VolumeUUID']
    volume_id=verify()
    try:
        yield volume_id
    finally:
        if verify()!=volume_id:
            raise RuntimeError('Refusing to detach changed volume')
        command(HDI,'detach',device)
        if mounted_image(image) or os.path.ismount(mount):
            raise RuntimeError('Fixture image did not detach')


@contextmanager
def serve(root, dist, password):
    app=create_app(root,dist,app_paths={},login_password=password,model_probe=lambda _:False,model_list_probe=lambda:[])
    uv=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=0,log_level='error'))
    thread=threading.Thread(target=uv.run,daemon=True)
    thread.start()
    deadline=time.monotonic()+10
    try:
        while not uv.started and time.monotonic()<deadline:
            time.sleep(.02)
        if not uv.started:
            raise RuntimeError('Fixture service failed to start')
        yield 'http://127.0.0.1:'+str(uv.servers[0].sockets[0].getsockname()[1])
    finally:
        uv.should_exit=True
        thread.join(10)


def wait_for(page, expression):
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        if page.evaluate(expression):
            return
        time.sleep(.1)
    raise AssertionError('The expected Music playback state did not appear')


def run(dist):
    if sys.platform!='darwin' or not dist.joinpath('index.html').is_file():
        raise RuntimeError('This check requires macOS and a local production UI build')
    tmp=Path(tempfile.mkdtemp(prefix='music-remount-',dir='/private/tmp'))
    images=[tmp/'original.dmg',tmp/'replacement.dmg']
    first,second=tmp/'first',tmp/'second'
    try:
        for image in images:
            command(HDI,'create','-quiet','-size','64m','-fs','HFS+','-volname','MusicTest-'+uuid4().hex[:8],str(image))
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch(headless=True)
            password=secrets.token_urlsafe(24)
            context=browser.new_context(http_credentials={'username':'kit','password':password})
            page=context.new_page()
            # Start the old process while its volume is mounted and leave it running
            # until both the absent and the differently identified source have been tested.
            with mounted(images[0],first) as original_uuid:
                root=first/'kit'
                populate(root)
                original_stat=root.stat()
                source='knowledge/music/Field Notes/Morning Light.wav'
                source_sha=hashlib.sha256((root/source).read_bytes()).hexdigest()
                old=serve(root,dist,password)
                old_url=old.__enter__()
                try:
                    page.goto(old_url)
                    nav=page.get_by_role('navigation',name='Main navigation')
                    nav.get_by_role('button',name='Library',exact=True).click()
                    page.get_by_role('group',name='Library categories').get_by_role('button',name='Music',exact=True).click()
                    page.get_by_role('button',name='Songs',exact=True).click()
                    page.get_by_role('button',name='Play Morning Light',exact=True).click()
                    wait_for(page, 'document.querySelector("audio").currentTime > 0.4')
                    dock=page.get_by_role('region',name='Music player')
                    dock.get_by_role('button',name='Pause',exact=True).click()
                    page.get_by_label('Seek',exact=True).fill('4')
                    wait_for(page, '''async () => {const r=await fetch('/api/music/playback');
                        return (await r.json()).state?.position >= 3.8;}''')
                    state=context.request.get(old_url+'/api/music/playback').json()['state']
                    track=context.request.get(old_url+'/api/music/tracks').json()['items'][0]
                    headers={'origin':old_url,'x-csrf-token':context.request.get(old_url+'/api/session').json()['csrf_token']}
                    favorite=old_url+'/api/music/favorites/'+track['track_id']
                    assert context.request.put(favorite,headers=headers,data={'favorite':True}).ok
                    playlist_id=str(uuid4())
                    assert context.request.put(old_url+'/api/music/playlists/'+playlist_id,headers=headers,
                                               data={'name':'Remount fixture','revision':0,'items':state['queue']}).ok
                except BaseException:
                    old.__exit__(*sys.exc_info())
                    raise
            try:
                no_disk=context.request.get(old_url+'/api/music/tracks').status
                assert no_disk==503
                expect(dock.locator('.music-now strong')).to_have_text('Morning Light')
                assert page.locator('audio').evaluate('a=>a.paused')
                with mounted(images[1],first) as replacement_uuid:
                    assert replacement_uuid!=original_uuid
                    # A populated library at exactly the previous path must still be refused.
                    populate(first/'kit')
                    wrong_disk=context.request.get(old_url+'/api/music/tracks').status
                    wrong_write=context.request.put(favorite,headers=headers,data={'favorite':False}).status
                    same_stat=(original_stat.st_dev,original_stat.st_ino)==((first/'kit').stat().st_dev,(first/'kit').stat().st_ino)
                    assert wrong_disk==503 and wrong_write==503, (wrong_disk,wrong_write,same_stat,
                                                                  (first/'kit/runtime/browser-auth/session.key').exists())
                    assert not (first/'kit/runtime/browser-auth/session.key').exists()
                    with mounted(images[0],second) as returned_uuid:
                        assert returned_uuid==original_uuid and first!=second
                        assert hashlib.sha256((second/'kit'/source).read_bytes()).hexdigest()==source_sha
                        with serve(second/'kit',dist,password) as new_url:
                            page.goto(new_url)
                            expect(dock.locator('.music-now strong')).to_have_text('Morning Light')
                            assert page.locator('audio').evaluate('a=>a.paused')
                            restored=context.request.get(new_url+'/api/music/playback').json()['state']
                            assert restored['queue']==state['queue'] and restored['active_id']==state['active_id']
                            assert abs(restored['position']-state['position'])<0.25
                            assert context.request.get(new_url+'/api/music/favorites').json()['items']==[track['track_id']]
                            assert context.request.get(new_url+'/api/music/playlists/'+playlist_id).json()['items']==state['queue']
                            returned=context.request.get(new_url+'/api/music/tracks').json()['items'][0]
                            assert returned['track_id']==track['track_id'] and returned['library_id']==track['library_id']
                            dock.get_by_role('button',name='Play',exact=True).click()
                            wait_for(page, '''document.querySelector("audio").currentTime > 4.3 &&
                                                     !document.querySelector("audio").paused''')
                            dock.get_by_role('button',name='Pause',exact=True).click()
                            context.close()
            finally:
                old.__exit__(None,None,None)
            version=browser.version
            browser.close()
        return {'os':platform.mac_ver()[0],'architecture':platform.machine(),'browser':version,
                'source':'generated WAV on disposable macOS HFS+ disk images',
                'device_identity_checks':'matching hdiutil image, mountpoint, BSD device and diskutil volume UUID',
                'original_volume_detached':True,'old_service_read_after_detach':no_disk,
                'different_volume_at_original_path_read':wrong_disk,'different_volume_at_original_path_write':wrong_write,
                'different_volume_reused_device_and_inode':same_stat,'different_volume_session_key_created':False,
                'saved_position_seconds':state['position'],'restored_position_seconds':restored['position'],
                'queue_visible_while_detached':True,'same_volume_reopened_at_different_path':True,
                'stable_after_relaunch':['library ID','track ID','favorite','playlist entries','queue','position','source SHA-256'],
                'restored_paused':True,'explicit_resume_advanced_from_saved_position':True,
                'workspace_ssd_ejected':False,'network_settings_changed':False}
    finally:
        # Leave a fixture intact if detach failed. Never recurse into a mount.
        if not any(mounted_image(image) for image in images if image.exists()) and not any(os.path.ismount(p) for p in (first,second)):
            shutil.rmtree(tmp)
        else:
            print(f'Fixture retained at {tmp} because a volume is still attached.',file=sys.stderr)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,default=repo/'frontend/dist')
    args=parser.parse_args()
    print(json.dumps(run(args.dist.resolve()),indent=2))
