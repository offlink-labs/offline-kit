"""Owned suspended-child and native lifecycle fixtures; no filter activation."""
from pathlib import Path
import argparse
import json
import os
import plistlib
import re
import shutil
import signal
import subprocess
import tempfile
import time
import uuid

from native_fixture_cleanup import remove_fixture_service

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
results = []
with tempfile.TemporaryDirectory(prefix='offlink-lifecycle-', dir='/private/tmp') as directory:
    tmp = Path(directory)
    source = ROOT/'tools/offline-mode/native'
    binary = tmp/'fixture'
    policy = tmp/'policy.json'
    shutil.copyfile(ROOT/'packages/contracts/offline-capabilities.json', policy)
    subprocess.run(['xcrun', 'swiftc', '-module-cache-path', str(tmp/'modules'), '-D', 'OFFLINK_PROTOCOL_FIXTURES',
                    *[str(source/name) for name in ('NetworkPolicy.swift','SessionProtocol.swift','SessionTransport.swift',
                                                    'ProcessAdmission.swift','SessionLifecycle.swift')],
                    str(ROOT/'tests/native/session_lifecycle/main.swift'), '-o', str(binary)], check=True, timeout=90)
    subprocess.run(['codesign','--force','--sign','-','--identifier','org.offlink.disposable.lifecycle',str(binary)],
                   check=True, capture_output=True, timeout=15)
    info = subprocess.run(['codesign','-d','--verbose=4',str(binary)],capture_output=True,text=True,check=True)
    digest = re.search(r'^CDHash=([a-f0-9]+)$',info.stderr,re.M).group(1)
    requirement = 'cdhash H"'+digest+'"'
    command = [str(binary),'unit',str(policy),requirement,str(tmp/'unit.marker')]
    # A fixture-only process group lets the runner reap suspended descendants if
    # the test aborts. This is never used for real applications or host services.
    with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True) as process:
        try:
            stdout,stderr = process.communicate(timeout=30)
            assert process.returncode == 0, f"fixture exit {process.returncode}: {stdout}{stderr}"
            results.append({'case':'owned-admission-and-flow-regression','detail':stdout.strip(),'status':'passed'})
        finally:
            if process.returncode != 0:
                try: os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError: pass
            if process.poll() is None: process.wait(timeout=5)
    for case in ('revoke','expire','disconnect','workspace','startup-timeout'):
        service = 'org.offlink.lifecycle.'+uuid.uuid4().hex
        domain = 'gui/'+str(os.getuid()); target = domain+'/'+service
        marker = tmp/(case+'.marker'); state = tmp/(case+'.json')
        plist = tmp/(case+'.plist'); log = tmp/(case+'.log')
        plist.write_bytes(plistlib.dumps({'Label':service,'ProgramArguments':[str(binary),'server',str(policy),requirement,
             str(marker),service,str(state),case], 'MachServices':{service:True},
             'StandardOutPath':str(log),'StandardErrorPath':str(tmp/(case+'.err'))}))
        registered = False
        try:
            subprocess.run(['launchctl','bootstrap',domain,str(plist)],check=True,capture_output=True,timeout=15)
            registered = True
            subprocess.run(['launchctl','kickstart',target],check=True,capture_output=True,timeout=15)
            deadline = time.monotonic()+10
            while time.monotonic()<deadline:
                if log.exists() and 'READY' in log.read_text(): break
                time.sleep(.05)
            else: raise AssertionError('Lifecycle server did not become ready: '+(tmp/(case+'.err')).read_text())
            if case != 'startup-timeout':
                run = subprocess.run([str(binary),'client',str(policy),requirement,str(marker),service,str(state),case],
                                     capture_output=True,text=True,timeout=10)
                assert run.returncode == 0, case+': '+run.stdout+run.stderr
                if case in {'revoke', 'expire', 'workspace'}:
                    assert 'PASS teardown observed before client disconnect' in run.stdout
                elif case == 'disconnect':
                    assert 'PASS teardown observed after client cancel before exit' in run.stdout
            deadline = time.monotonic()+7
            while time.monotonic()<deadline and not state.exists(): time.sleep(.05)
            result = json.loads(state.read_text())
            expected = {'opened':case != 'startup-timeout','drops':0 if case == 'startup-timeout' else 2,
                        'child_reaped':True,'child_executed':False}
            assert result == expected, (case,result)
            results.append({'case':case,'status':'passed',
                            'trigger_evidence': ('server-state-before-client-disconnect' if case in {'revoke','expire','workspace'}
                                                 else 'server-state-without-client' if case == 'startup-timeout'
                                                 else 'server-state-after-client-cancel-before-exit'), **result})
        finally:
            if registered:
                remove_fixture_service(target)
report = {'status':'passed','cases':results,'cleanup':'disposable processes and launchd services removed',
          'scope':'Real suspended-child identities and XPC lifecycle; simulated flow-drop callbacks, no active NetworkExtension or packet qualification.'}
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(report,indent=2)+'\n')
print('Native admission and lifecycle cases passed:',len(results),'; activation remains disabled.')
