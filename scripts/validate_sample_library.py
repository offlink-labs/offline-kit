"""Exercise bundled sample install and proof-backed walkthrough on disposable data.

The child policy denies external networking, live-checkout access and writes to
application resources. HTTP acknowledgements are distinct from browser rendering.
"""
import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import uuid
from urllib.parse import urlsplit, quote

from validate_launcher_backend import Backend, http, inventory


def validate(app, workspace_parent):
    resources = app / 'Contents/Resources'
    python = resources / 'python/bin/python3'
    before = inventory(resources)
    checks = {}
    children = []
    with tempfile.TemporaryDirectory(prefix='mac014-sample-fixture-', dir=workspace_parent) as temporary, \
         tempfile.TemporaryDirectory(prefix='mac014-host-') as host:
        parent = Path(temporary)
        sentinel = parent / 'unrelated.txt'; sentinel.write_text('Unrelated file preserved.\n')
        env = {'PATH':'/usr/bin:/bin:/usr/sbin:/sbin', 'HOME':host, 'TMPDIR':host, 'LANG':'C'}
        profile = Path(host) / 'isolation.sb'
        source = Path(__file__).resolve().parents[1]
        profile.write_text('\n'.join([
            '(version 1)', '(allow default)', '(deny network*)',
            '(allow network-inbound (local ip "localhost:*"))',
            '(allow network-outbound (remote ip "localhost:*"))',
            '(allow network-bind (local ip "localhost:*"))',
            f'(deny file-read* file-write* (subpath {json.dumps(str(source))}))',
            '(deny file-read* (subpath "/opt/homebrew") (subpath "/usr/local"))',
            f'(deny file-write* (subpath {json.dumps(str(resources))}))']))
        prefix = ['/usr/bin/sandbox-exec', '-f', str(profile)]
        probe = subprocess.run(prefix + [str(python), '-I', '-B', '-c',
            'import socket,errno; s=socket.socket(); s.settimeout(1); assert s.connect_ex(("203.0.113.1",9)) in (errno.EPERM,errno.EACCES)'],
            cwd=host, env=env, capture_output=True, timeout=10)
        assert probe.returncode == 0, 'External network denial probe failed'
        checks['external_network_denied'] = True

        def setup(body):
            result = subprocess.run(prefix + [str(python), '-I', '-B', str(resources/'backend/scripts/workspace_setup.py')],
                input=json.dumps(body), text=True, capture_output=True, cwd=host, env=env, timeout=45)
            finals = [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]
            finals = [line for line in finals if 'ok' in line]
            assert result.returncode == 0 and len(finals) == 1 and finals[0]['ok'], 'Sample workspace setup failed'
            return finals[0]['result']
        plan = setup({'action':'inspect','path':str(parent)})
        kit = setup({'action':'create','parent':str(parent),'name':'Samples é','expected_parent_identity':plan['parent_identity']})
        assert kit['sample_library_installed'], 'New kit samples not ready'
        checks['new_kit_installs_verified_samples'] = True
        workspace = Path(kit['workspace'])
        arguments = prefix + [str(python), '-I', '-B', str(resources/'backend/scripts/serve_packaged.py'),
            '--launcher-mode', '--resource-root', str(resources/'backend'), '--workspace', str(workspace),
            '--host-state-root', str(Path(host)/'state'), '--static-root', str(resources/'ui'),
            '--expected-workspace-identity',kit['workspace_identity'],'--expected-kit-id',kit['kit_id'],
            '--expected-volume-uuid',kit['volume_uuid']]

        def session():
            backend = Backend(arguments, env, host); children.append(backend)
            ready = backend.event(); assert ready.get('event') == 'ready', 'Backend startup failed'
            port = ready['port']; request_id = str(uuid.uuid4()); backend.send('open', request_id)
            handoff = backend.event(); assert handoff.get('request_id') == request_id
            token = urlsplit(handoff['url']).fragment
            code, _, raw = http(port, '/launcher/exchange', 'POST', json.dumps({'token':token}),
                {'Origin':f'http://127.0.0.1:{port}','Content-Type':'application/json'})
            assert code == 200, 'Private authentication failed'
            authorization = 'Bearer ' + json.loads(raw)['session_token']
            code, _, data = http(port, '/api/session', headers={'Authorization':authorization}); assert code == 200
            csrf = json.loads(data)['csrf_token']
            def api(path, body=None, expected=200):
                headers = {'Authorization':authorization}
                if body is not None: headers.update({'Origin':f'http://127.0.0.1:{port}', 'X-CSRF-Token':csrf,'Content-Type':'application/json'})
                code, _, raw = http(port, path, 'POST' if body is not None else 'GET', json.dumps(body) if body is not None else None, headers)
                assert code == expected, 'Walkthrough HTTP check failed at '+path.split('?')[0]
                return json.loads(raw)
            return backend,api

        def stop(backend):
            backend.send('stop'); assert backend.event().get('event') == 'stopped'; assert backend.wait() == 0

        try:
            backend, api = session()
            status = api('/api/onboarding'); sample = status['sample']
            assert status['enabled'] and status['completed'] == [] and sample['status'] == 'ready'
            assert all(sample['readiness'].values()) and len(sample['documents']) == 3
            checks['separate_file_read_search_readiness'] = True
            api('/api/onboarding/events', {'action':'read','proof':'x'*43}, expected=409)
            assert api('/api/onboarding')['completed'] == []
            checks['unobserved_completion_rejected'] = True
            welcome = sample['welcome_item_id']; packing = sample['packing_item_id']
            preview = api(f'/api/items/{welcome}/preview')
            assert 'Welcome to Offline Kit' in preview['text'] and not preview['truncated']
            api('/api/onboarding/events', {'action':'read','proof':preview['onboarding_evidence']['read']})
            checks['normal_preview_and_read_acknowledgement'] = True
            result = api('/api/catalog?q='+quote(sample['query']))
            assert any(item['id']==packing for item in result['items'])
            api('/api/onboarding/events', {'action':'search','proof':result['onboarding_evidence']['search']})
            checks['real_catalog_search_and_acknowledgement'] = True
            metadata = api(f'/api/items/{packing}')
            assert metadata['source_url'].startswith('bundled://offline-kit-samples/1/') and metadata['license']=='AGPL-3.0-only' and metadata['source_version']=='1'
            preview = api(f'/api/items/{packing}/preview'); assert sample['query'] in preview['text']
            api('/api/onboarding/events', {'action':'source','proof':preview['onboarding_evidence']['source']})
            assert api('/api/onboarding/events', {'action':'finish'})['finished']
            checks['normal_source_metadata_and_completion'] = True
            unchanged = inventory(workspace/'knowledge')
            stop(backend)
            backend, api = session()
            assert api('/api/onboarding')['finished'] and api('/api/onboarding')['completed']==['read','search','source']
            checks['progress_persists_across_backend_restart'] = True
            replay = api('/api/onboarding/events',{'action':'replay'}); assert replay['completed']==[] and not replay['finished']
            assert api('/api/onboarding/events',{'action':'skip'})['skipped']
            stop(backend); backend, api = session(); assert api('/api/onboarding')['skipped']
            assert inventory(workspace/'knowledge') == unchanged
            checks['skip_replay_preserve_samples_and_persist'] = True
            api('/api/onboarding/events',{'action':'replay'})
            changed = workspace/'knowledge/docs/offline-kit-sample/welcome.md'; changed.write_text('Edited sample must remain.\n')
            assert not api('/api/onboarding')['sample']['readiness']['files_verified']
            api('/api/onboarding/install',{},expected=409)
            assert changed.read_text()=='Edited sample must remain.\n'
            checks['edited_sample_preserved_and_readiness_revoked'] = True
            stop(backend)
            assert sentinel.read_text()=='Unrelated file preserved.\n'
            checks['unrelated_file_preserved'] = True
        finally:
            for child in children: child.close()
        assert inventory(resources)==before
        checks['application_resources_unchanged'] = True
    return {'schema_version':1,'passed':True,'checks':checks,'scope':'Real bundled install and normal HTTP preview/search/provenance; browser rendering tested separately',
        'resources_inventory_sha256':hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest(),
        'notes':['Child sandbox denied external networking and access to live checkout.','Only marked temporary fixture data was written and removed.','No credentials or proof tokens retained.']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app',type=Path,required=True);parser.add_argument('--workspace-parent',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(); result=validate(args.app.resolve(strict=True),args.workspace_parent.resolve(strict=True))
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'passed':result['passed'],'checks':result['checks']}))

if __name__=='__main__':main()
