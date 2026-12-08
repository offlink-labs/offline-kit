"""Exercise Music browsing and personal library against a private, generated SSD.

Run after building the frontend. MUSIC_DIST may point to an isolated build.
"""
from contextlib import contextmanager
from pathlib import Path
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlparse

import uvicorn
from playwright.sync_api import expect, sync_playwright

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / 'src'), str(REPO / 'tests')]
from music_fixture import populate
from offline_kit.web import create_app


def tagged_sources(root):
    source = root / 'knowledge/music/Field Notes/Morning Light.wav'
    # Unrelated recording titles and sequence numbers prove tags drive album order.
    for title, sequence in [('Zulu', 1), ('Alpha', 2)]:
        subprocess.run([
            'ffmpeg', '-loglevel', 'error', '-nostdin', '-i', str(source),
            '-metadata', f'title={title}', '-metadata', 'album=Tagged album',
            '-metadata', 'artist=Fixture Trio', '-metadata', 'album_artist=Fixture Trio',
            '-metadata', f'track={sequence}', str(source.parent / f'{title}.flac'),
        ], check=True)
    # Copy distinct paths to exercise a complete album spanning a response page.
    for number in range(49):
        shutil.copyfile(source.parent / 'Alpha.flac', source.parent / f'copy-{number}.flac')


@contextmanager
def fixture(source_builder=tagged_sources, prepare_app=None, handoffs=None):
    with tempfile.TemporaryDirectory(prefix='music-views-') as temporary:
        root = Path(temporary)
        populate(root)
        if source_builder:
            source_builder(root)
        dist = Path(os.environ.get('MUSIC_DIST', REPO / 'frontend/dist'))
        app_paths={}
        def capture(name, path):
            assert path.samefile(root / 'knowledge/music/Field Notes/Zulu.flac')
            handoffs.append(name)
        if handoffs is not None:
            vlc=root / 'VLC.app'
            vlc.mkdir()
            app_paths['vlc']=vlc
        app = create_app(root, dist, app_paths=app_paths, login_password='fixture-only',
                         launcher=lambda _,path:capture('VLC',path),
                         revealer=lambda path:capture('Finder',path),
                         model_probe=lambda _:False, model_list_probe=lambda:[])
        if prepare_app:
            prepare_app(app)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            url = f'http://127.0.0.1:{sock.getsockname()[1]}'
            server = uvicorn.Server(uvicorn.Config(app, log_level='error'))
            thread = threading.Thread(target=server.run, kwargs={'sockets':[sock]}, daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(.05)
                assert server.started
                yield url
            finally:
                server.should_exit = True
                thread.join(5)


def check(page, url):
    page.goto(url)
    page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Library', exact=True).click()
    page.get_by_role('group', name='Library categories').get_by_role('button', name='Music', exact=True).click()
    tabs = page.get_by_role('group', name='Music views')
    view = page.get_by_role('region', name='Music library')
    expect(page.get_by_text('Scanned 52 music files.')).to_be_visible(timeout=60000)
    expect(view.get_by_role('heading', name='Recently added')).to_be_visible()

    tabs.get_by_role('button', name='Artists', exact=True).click()
    view.get_by_role('searchbox').fill('Trio')
    view.get_by_role('button', name='Fixture Trio 51 songs').click()
    expect(view.get_by_role('heading', name='Fixture Trio', exact=True)).to_be_focused()
    view.get_by_role('button', name='Tagged album Fixture Trio · 51 songs').click()
    expect(view.get_by_role('heading', name='Tagged album', exact=True)).to_be_focused()
    expect(view.locator('.music-songs .music-title-button').first).to_have_text('Zulu')
    expect(view.locator('.music-songs > li')).to_have_count(24)
    view.get_by_role('button', name='Next page', exact=True).click()
    expect(view.get_by_text('Page 2', exact=True)).to_be_visible()
    view.get_by_role('button', name='Play album', exact=True).click()
    tabs.get_by_role('button', name='Queue', exact=True).click()
    queue = view.get_by_role('complementary', name='Play queue')
    expect(queue.locator('li')).to_have_count(51)
    expect(queue.locator('li').first).to_contain_text('Zulu')
    queue.get_by_role('button', name='Close queue').click()
    dock = page.get_by_role('region', name='Music player')
    dock.get_by_role('button', name='Pause', exact=True).click()

    tabs.get_by_role('button', name='Songs', exact=True).click()
    view.get_by_role('searchbox').fill('Zulu')
    row = view.locator('.music-songs li').first
    expect(row.get_by_label('Time')).to_have_text('Time 0:12')
    row.get_by_label('Queue actions for Zulu').click()
    row.get_by_role('button', name='Add to favorites').click()
    expect(row.get_by_role('button', name='Remove from favorites')).to_have_attribute('aria-pressed','true')

    def add_to_list(create=False):
        row.get_by_role('button', name='Add to playlist').click()
        picker = page.get_by_role('dialog', name='Add to playlist')
        if create:
            picker.get_by_role('textbox', name='Playlist name').fill('Listening list')
        else:
            picker.get_by_role('combobox', name='Playlist', exact=True).select_option(label='Listening list')
        picker.get_by_role('button', name='Add song').click()
        expect(picker).to_have_count(0)
    add_to_list(True)
    add_to_list()
    tabs.get_by_role('button', name='Playlists', exact=True).click()
    view.get_by_role('button', name='Listening list 2 songs').click()
    expect(view.get_by_role('heading', name='Listening list')).to_be_visible()
    expect(view.locator('.music-songs li')).to_have_count(2)
    view.get_by_role('button', name='Move playlist entry 2 up').click()
    view.get_by_role('button', name='Rename', exact=True).click()
    view.get_by_role('textbox', name='Playlist name').fill('Renamed list')
    view.get_by_role('button', name='Save name').click()
    expect(view.get_by_role('heading', name='Renamed list')).to_be_visible()
    view.get_by_role('button', name='Play playlist').click()
    page.wait_for_function('()=>!document.querySelector("audio").paused')
    view.get_by_role('button', name='Remove playlist entry 1').click()
    expect(view.locator('.music-songs li')).to_have_count(1)
    view.get_by_role('button', name='Delete playlist').click()
    page.get_by_role('dialog', name='Delete playlist', exact=True).get_by_role('button', name='Cancel', exact=True).click()
    expect(view.get_by_role('heading',name='Renamed list')).to_be_visible()
    view.get_by_role('button', name='Delete playlist').click()
    page.get_by_role('dialog', name='Delete playlist', exact=True).get_by_role('button', name='Delete playlist', exact=True).click()
    expect(view.get_by_text('You have no playlists yet.')).to_be_visible()
    tabs.get_by_role('button', name='Overview', exact=True).click()
    favorite_rows = view.get_by_role('region', name='Favorites')
    expect(favorite_rows.get_by_role('button', name='Zulu',exact=True)).to_be_visible()
    # The player records actual listening after half this 12-second fixture.
    history = view.get_by_role('region', name='Recently played')
    expect(history.get_by_role('button',name='Clear listening history')).to_be_visible(timeout=20000)
    history.get_by_role('button',name='Clear listening history').click()
    page.get_by_role('dialog', name='Clear listening history', exact=True).get_by_role('button', name='Clear listening history', exact=True).click()
    expect(history).to_have_count(0)
    expect(favorite_rows.get_by_role('button',name='Zulu',exact=True)).to_be_visible()
    favorite_rows.get_by_role('button',name='Zulu',exact=True).click()
    expect(view.get_by_role('heading',name='Zulu',exact=True)).to_be_focused()
    expect(view.get_by_text('flac',exact=True)).to_be_visible()
    expect(view.get_by_text('knowledge/music/Field Notes/Zulu.flac',exact=True)).to_be_visible()
    view.get_by_role('button',name='Open in VLC').click()
    expect(view.get_by_text('Opened Zulu in VLC.')).to_be_visible()
    view.get_by_role('button',name='Locate in Finder').click()
    page.get_by_role('dialog', name='Reveal in Finder', exact=True).get_by_role('button', name='Reveal in Finder', exact=True).click()
    expect(view.get_by_text('Revealed in Finder.')).to_be_visible()
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.emulate_media(reduced_motion='reduce')
    view.get_by_role('button',name='Back to collection').click()
    expect(tabs.get_by_role('button',name='Overview')).to_have_attribute('aria-pressed','true')
    expect(favorite_rows.get_by_role('button',name='Zulu',exact=True)).to_be_focused()
    tabs.get_by_role('button',name='Songs',exact=True).focus()
    page.keyboard.press('Space')
    expect(tabs.get_by_role('button',name='Songs',exact=True)).to_have_attribute('aria-pressed','true')
    view.get_by_role('searchbox').fill('Zulu')
    song=view.locator('.music-songs li').first
    song.get_by_label('Queue actions for Zulu').focus()
    page.keyboard.press('Enter')
    expect(song.get_by_role('button',name='Add to playlist')).to_be_visible()
    song.get_by_role('button',name='Add to playlist').focus()
    page.keyboard.press('Space')
    expect(page.get_by_role('dialog',name='Add to playlist')).to_be_visible()
    page.keyboard.press('Escape')
    expect(song.get_by_role('button',name='Add to playlist')).to_be_focused()
    song.get_by_label('Queue actions for Zulu').click()
    contrast=page.evaluate('''() => {
      const root=document.documentElement;
      const lum=rgb=>rgb.map(channel=>channel/255).map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4)
        .reduce((sum,value,i)=>sum+value*[.2126,.7152,.0722][i],0);
      const ratio=(text,bg)=>{
        const channels=color=>color.match(/[0-9.]+/g).slice(0,3).map(Number);
        const a=lum(channels(text)),b=lum(channels(bg));return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
      };
      const reports={};
      for(const theme of ['light','dark','contrast']){
        root.dataset.theme=theme;
        const samples=['.music-title-button','.music-time','.music-song-title small','.music-tabs button[aria-pressed=true]'];
        reports[theme]=samples.map(selector=>{
          const el=document.querySelector(selector);
          let parent=el;
          while(parent && getComputedStyle(parent).backgroundColor==='rgba(0, 0, 0, 0)')parent=parent.parentElement;
          return ratio(getComputedStyle(el).color,parent?getComputedStyle(parent).backgroundColor:'rgb(255,255,255)');
        });
      }
      return reports;
    }''')
    assert min(min(group) for group in contrast.values())>=4.5,contrast
    min_contrast={theme:round(min(values),2) for theme,values in contrast.items()}
    print('Minimum contrast of song title, duration, credit and selected tab:',min_contrast)
    motion=song.get_by_role('button',name='Play Zulu').evaluate("""el=>({
        transition:getComputedStyle(el).transitionDuration,
        animation:getComputedStyle(el).animationName
    })""")
    assert motion=={'transition':'0s','animation':'none'},motion
    page.set_viewport_size({'width':1280,'height':1000})
    page.evaluate("document.documentElement.style.zoom='2'")
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.evaluate("document.documentElement.style.zoom='1';document.documentElement.style.fontSize='200%'")
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.evaluate("document.documentElement.style.fontSize='100%'")
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.reload()
    page.wait_for_selector('audio', state='attached')
    assert page.locator('audio').evaluate('el=>el.paused')
    print('Music views passed: metadata search, album order across pages, artist context, favorites, playlists, history, narrow layout and paused reload.')


if __name__ == '__main__':
    native_actions=[]
    with fixture(handoffs=native_actions) as url, sync_playwright() as playwright:
        browser=playwright.chromium.launch(headless=True)
        context=browser.new_context(http_credentials={'username':'kit','password':'fixture-only'}, viewport={'width':1440,'height':1000})
        page=context.new_page()
        errors=[]
        external=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        def enforce_local(route):
            if urlparse(route.request.url).hostname=='127.0.0.1':
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()
        context.route('**/*',enforce_local)
        check(page,url)
        assert native_actions==['VLC','Finder'],native_actions
        assert not errors, errors
        assert not external, external
        browser.close()
