"""Disposable ad-hoc signed XPC processes; no production enrollment or filter."""
from pathlib import Path
import argparse
import json
import os
import plistlib
import re
import shutil
import subprocess
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
results = []
with tempfile.TemporaryDirectory(prefix='offlink-xpc-', dir='/private/tmp') as directory:
    tmp = Path(directory)
    binary = tmp/'fixture'
    policy = tmp/'policy.json'
    shutil.copyfile(ROOT/'packages/contracts/offline-capabilities.json',policy)
    sources = ROOT/'tools/offline-mode/native'
    subprocess.run(['xcrun', 'swiftc', '-module-cache-path', str(tmp/'modules'),
                    *[str(sources/name) for name in ('NetworkPolicy.swift','SessionProtocol.swift','SessionTransport.swift')],
                    str(ROOT/'tests/native/session_transport/main.swift'), '-o', str(binary)], check=True, timeout=90)
    subprocess.run(['codesign','--force','--sign','-','--identifier','org.offlink.disposable.fixture',str(binary)],
                   check=True,capture_output=True,timeout=15)
    info = subprocess.run(['codesign','-d','--verbose=4',str(binary)],capture_output=True,text=True,check=True)
    digest = re.search(r'^CDHash=([a-f0-9]+)$',info.stderr,re.M).group(1)
    requirement = 'cdhash H"'+digest+'"'
    stranger = tmp/'stranger'; shutil.copyfile(binary,stranger); stranger.chmod(0o700)
    subprocess.run(['codesign','--force','--sign','-','--identifier','org.offlink.disposable.stranger',str(stranger)],
                   check=True,capture_output=True,timeout=15)
    service = 'org.offlink.fixture.'+uuid.uuid4().hex
    domain = 'gui/'+str(os.getuid())
    target = domain+'/'+service
    plist = tmp/'fixture.plist'
    plist.write_bytes(plistlib.dumps({'Label':service,'ProgramArguments':[str(binary),'server',service,requirement,
        str(policy)], 'MachServices':{service:True},
        'StandardOutPath':str(tmp/'server.log'),'StandardErrorPath':str(tmp/'server.err')}))
    registered = False
    try:
        subprocess.run(['launchctl','bootstrap',domain,str(plist)],check=True,capture_output=True,timeout=15)
        registered = True
        subprocess.run(['launchctl','kickstart',target],check=True,capture_output=True,timeout=15)
        deadline = time.monotonic()+10
        while time.monotonic() < deadline:
            if (tmp/'server.err').exists() and 'server ready' in (tmp/'server.err').read_text(): break
            time.sleep(.05)
        else:
            state = subprocess.run(['launchctl','print',target],capture_output=True,text=True,timeout=10).stdout
            details = [line.strip() for line in state.splitlines() if any(key in line for key in ('state =','pid =','last exit','last terminating'))]
            errors = (tmp/'server.err').read_text() if (tmp/'server.err').exists() else 'No stderr file'
            raise AssertionError('Disposable server did not become ready: '+repr(details)+' '+errors[:1000])
        for mode, executable, pin in [('allow',binary,requirement),('allow',binary,requirement),
                ('wrong-client',stranger,requirement),('wrong-provider',binary,'identifier "org.offlink.nonexistent"'),
                ('replay',binary,requirement),('oversize',binary,requirement),('expire',binary,requirement),('interrupted',binary,requirement),('allow',binary,requirement)]:
            command = [str(executable),mode,service,pin,str(policy)]
            if mode == 'interrupted':
                with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) as client:
                    import selectors
                    selector = selectors.DefaultSelector(); selector.register(client.stdout, selectors.EVENT_READ)
                    try:
                        assert selector.select(15), 'No interruption readiness signal'
                        assert client.stdout.readline().strip() == 'READY interruption'
                        subprocess.run(['launchctl','kill','SIGKILL',target],check=True,capture_output=True,timeout=10)
                        stdout,stderr = client.communicate(timeout=15)
                        run = subprocess.CompletedProcess(command,client.returncode,stdout,stderr)
                    finally:
                        selector.close()
                        if client.poll() is None: client.kill(); client.wait(timeout=5)
            else:
                run = subprocess.run(command,capture_output=True,text=True,timeout=20)
            if run.returncode:
                raise AssertionError(f'{mode}: {run.stdout.strip()} {run.stderr.strip()} server: '+(tmp/'server.err').read_text())
            results.append({'case':mode,'status':'passed','detail':run.stdout.strip()})
    finally:
        if registered:
            subprocess.run(['launchctl','bootout',target],check=True,capture_output=True,timeout=15)
            absent = subprocess.run(['launchctl','print',target],capture_output=True,timeout=10)
            assert absent.returncode != 0, 'Fixture launchd service remained registered'
report = {'status':'passed','cases':results,'cleanup':'temporary launchd service removed',
          'scope':'Ad-hoc signed fixture processes only; filter activation, enrollment and physical acceptance remain open.'}
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(report,indent=2)+'\n')
print('Live XPC cases passed:',len(results),'; fixture service removed; filter remains disabled.')
