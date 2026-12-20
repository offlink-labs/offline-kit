"""Disposable inherited backend/model OS restriction; no browser qualification."""
import argparse
import errno
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from offline_kit.offline_policy import OfflinePolicy

parser=argparse.ArgumentParser()
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
if sys.platform!='darwin':raise SystemExit('macOS sandbox-exec required')
probe='''import errno,json,socket,sys
results=[]
for family,host in [(socket.AF_INET,'192.0.2.1'),(socket.AF_INET6,'2001:db8::1')]:
    for kind in (socket.SOCK_STREAM,socket.SOCK_DGRAM):
        with socket.socket(family,kind) as sock:
            sock.settimeout(.5)
            result=sock.connect_ex((host,443))
            assert result in (errno.EPERM,errno.EACCES),result
            results.append({'family':family,'kind':kind,'denied':True})
with socket.create_connection(('127.0.0.1',int(sys.argv[1])),timeout=2) as sock:
    sock.sendall(b'fixture')
print(json.dumps({'denied':results,'local_control':'passed'}))
'''
received=[]
with socket.socket() as listener:
    listener.bind(('127.0.0.1',0));listener.listen();listener.settimeout(10)
    def consume():
        for _ in range(2):
            connection,_=listener.accept()
            with connection:
                connection.settimeout(2);received.append(connection.recv(16))
    thread=threading.Thread(target=consume,daemon=True);thread.start()
    command=['/usr/bin/sandbox-exec','-p',OfflinePolicy().sandbox_profile(),sys.executable,'-IB','-c']
    port=str(listener.getsockname()[1])
    direct=subprocess.run([*command,probe,port],capture_output=True,text=True,check=True,timeout=15)
    child_code='import subprocess,sys;subprocess.run([sys.executable,"-IB","-c",'+repr(probe)+',sys.argv[1]],check=True)'
    child=subprocess.run([*command,child_code,port],capture_output=True,text=True,check=True,timeout=15)
    thread.join(5)
    assert not thread.is_alive() and received==[b'fixture',b'fixture'],received
report={'status':'passed','direct':json.loads(direct.stdout),'inherited_child':json.loads(child.stdout),
        'external_tcp_udp_denials':8,'local_positive_controls':2,
        'scope':'Backend/model inherited profile only; native browser filter remains inactive.'}
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(report,indent=2)+'\n')
print('Eight external TCP/UDP attempts denied; two local controls passed. Browser enforcement remains gated.')
