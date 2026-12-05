#!/usr/bin/env python3
"""Rehearse real candidate lifecycle failures in automatically removed temp roots.

No HTTP transfers: an injected fetch copies explicit local archives. Simulated
crashes are exceptions at persistence boundaries, not real power loss.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import socket
import sys
import tempfile
import threading
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from fastapi import HTTPException
from offline_kit.map_packages import RegionPackages


class Crash(BaseException):
    pass


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def require(value, message):
    if not value:
        raise AssertionError(message)


def rehearse(entry, archive):
    require(archive.stat().st_size == entry['bytes'], 'Input size mismatch')
    require(digest(archive) == entry['sha256'], 'Input checksum mismatch')
    checks = []
    with tempfile.TemporaryDirectory(prefix='map02-recovery-') as directory:
        root = Path(directory)
        sentinels = [root/'maps/packages/global-overview/world.pmtiles',
                     root/'maps/saved-user-data/pins.json', root/'maps/imports/unmanaged.txt']
        for file in sentinels:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b'unrelated disposable sentinel; preserve exactly')
        sentinel_hashes = {file: digest(file) for file in sentinels}
        def copy(_url, target, _size):
            shutil.copyfile(archive, target)
        def manager(item=entry, fetch=copy):
            return RegionPackages(root, [item], fetch=fetch)
        def installed(item=entry):
            return root/'maps/packages/regions'/item['id']/item['edition']/'region.pmtiles'
        def verified(item=entry):
            state = manager(item).listing()['packages'][0]
            require(state['verification_state'] == 'verified', 'Not verified after restart')
            require(state['installed_edition'] == item['edition'], 'Wrong active edition')
            require(digest(installed(item)) == entry['sha256'], 'Installed bytes changed')
        def expect_rejection(action, status):
            try:
                action()
            except HTTPException as exc:
                require(exc.status_code == status, f'Unexpected failure: {exc}')
            else:
                raise AssertionError('Expected operation to fail')
        def clean_staging():
            require(not list((root/'maps/staging').iterdir()), 'Staging debris remains')
        m = manager()
        expect_rejection(lambda: m.install(entry['id'], False), 400)
        checks.append('consent_required')
        m.install(entry['id'], True)
        verified()
        checks.append('install_and_fresh_manager_restart')
        newer = dict(entry, edition=entry['edition']+'-rehearsal')
        # New edition label, identical real bytes: exercises replacement mechanics,
        # not changed upstream map semantics.
        def bad(_url, target, _size):
            copy(_url, target, _size)
            with Path(target).open('r+b') as stream:
                stream.seek(-1, 2)
                byte = stream.read(1)
                stream.seek(-1, 2)
                stream.write(bytes([byte[0] ^ 1]))
        expect_rejection(lambda: manager(newer, bad).install(entry['id'], True), 502)
        verified(); clean_staging()
        checks.append('same_size_checksum_failure_preserves_old_edition')
        def interrupted(_url, target, _size):
            with archive.open('rb') as source, Path(target).open('wb') as dest:
                dest.write(source.read(1024 * 1024))
            raise OSError('Injected interruption')
        expect_rejection(lambda: manager(newer, interrupted).install(entry['id'], True), 502)
        verified(); clean_staging()
        checks.append('interrupted_copy_preserves_old_edition')
        event = threading.Event()
        def cancelled(_url, target, _size):
            copy(_url, target, _size)
            event.set()
        expect_rejection(lambda: manager(newer, cancelled).install(entry['id'], True, cancel_event=event), 502)
        verified(); clean_staging()
        checks.append('cancel_before_activation_preserves_old_edition')
        fetch = mock.Mock(side_effect=AssertionError('Low disk must not start transfer'))
        with mock.patch('offline_kit.map_packages.shutil.disk_usage', return_value=mock.Mock(total=100, used=99, free=1)):
            expect_rejection(lambda: manager(newer, fetch).install(entry['id'], True), 507)
        fetch.assert_not_called(); verified()
        checks.append('low_disk_rejected_before_copy')
        updating = manager(newer)
        try:
            with mock.patch.object(updating, '_atomic_json', side_effect=Crash):
                updating.install(entry['id'], True)
        except Crash:
            pass
        else:
            raise AssertionError('Crash injection did not execute')
        verified(newer)
        require(not installed().exists(), 'Old edition not cleaned after recovery')
        checks.append('promoted_update_adopted_after_simulated_registry_crash')
        removing = manager(newer)
        try:
            with mock.patch.object(removing, '_atomic_json', side_effect=Crash):
                removing.remove(entry['id'], True)
        except Crash:
            pass
        else:
            raise AssertionError('Removal crash injection did not execute')
        verified(newer)
        checks.append('removal_before_registry_commit_restored')
        installed(newer).write_bytes(b'corrupted disposable installed copy')
        require(manager(newer).listing()['packages'][0]['verification_state']=='corrupted', 'Corruption not detected')
        manager(newer).install(entry['id'], True)
        verified(newer)
        checks.append('corrupted_install_detected_and_restored')
        try:
            with mock.patch('offline_kit.map_packages.shutil.rmtree', side_effect=Crash):
                manager(newer).remove(entry['id'], True)
        except Crash:
            pass
        else:
            raise AssertionError('Post-commit removal crash injection did not execute')
        require(not manager(newer).listing()['packages'][0]['installed'], 'Committed removal not recovered')
        clean_staging()
        checks.append('removal_after_registry_commit_completed')
        manager(newer).install(entry['id'], True)
        verified(newer)
        manager(newer).remove(entry['id'], True)
        require(not manager(newer).listing()['packages'][0]['installed'], 'Removal not persisted')
        clean_staging()
        checks.append('removal_persists_across_restart_and_staging_clean')
        for file, expected in sentinel_hashes.items():
            require(digest(file)==expected, 'Unrelated sentinel changed')
        checks.append('overview_pins_and_unmanaged_import_preserved')
    require(digest(archive)==entry['sha256'], 'Original candidate changed')
    checks.append('original_archive_unchanged')
    return {'package_id':entry['id'], 'sha256':entry['sha256'], 'bytes':entry['bytes'],
            'passed':True, 'checks':checks}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog',type=Path,required=True)
    parser.add_argument('--archive',action='append',required=True,metavar='ID=PATH')
    args=parser.parse_args()
    result={'checked_at_utc':datetime.now(timezone.utc).isoformat(),
            'scope':'Real archive bytes, injected local copies and simulated crash boundaries; not HTTP, actual power loss or physical device acceptance',
            'results':[], 'passed':False}
    try:
        entries=json.loads(args.catalog.read_text())['packages']
        mappings={}
        for value in args.archive:
            key,path=value.split('=',1)
            require(key not in mappings, 'Duplicate archive mapping')
            mappings[key]=Path(path).resolve(strict=True)
        require(entries and len({x['id'] for x in entries})==len(entries), 'Empty or duplicate catalog')
        require(set(mappings)=={x['id'] for x in entries}, 'Mappings must match catalog exactly')
        with mock.patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden')):
            for entry in entries:
                result['results'].append(rehearse(entry,mappings[entry['id']]))
        result['passed']=True
    except Exception as exc:
        result['error']=str(exc)
    print(json.dumps(result,indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
