#!/usr/bin/env python3
"""Verify a prepared MAP-02 bundle and capture target-M1 evidence, offline only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from run_map01_m1_acceptance import hardware_record, network_snapshot, optional_command

ROOT=Path(__file__).resolve().parents[1]
# Official MAP-02 M1 workload gate, in whole bytes.
CHROME_RSS_LIMIT_BYTES = 13 * 1024**3 // 10


def verify_bundle():
    manifest=json.loads((ROOT/'bundle-manifest.json').read_text())
    for relative,expected in manifest['files'].items():
        path=ROOT/relative
        if Path(relative).is_absolute() or '..' in Path(relative).parts or path.is_symlink() or not path.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError('Unsafe manifest path')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError(f'Bundle checksum mismatch: {relative}')
    subprocess.run([sys.executable,'-c','import fastapi,uvicorn,httpx'],check=True)
    subprocess.run([str(ROOT/'tools/node'),'--version'],check=True)
    subprocess.run([str(ROOT/'tools/node'),'--input-type=module','-e',
                    "await import('./tools/node_modules/playwright/index.mjs')"],cwd=ROOT,check=True)
    chrome=Path(os.environ.get('CHROME_PATH','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'))
    if not chrome.is_file():raise ValueError('Google Chrome missing; stage it before disconnecting')
    return str(chrome)


def offline(snapshot):
    return (not snapshot['activeNonLoopbackInterfaces'] and
            snapshot['defaultRouteInterface'] is None and snapshot['wifiPower'] and
            all('off' in item['power'].lower() for item in snapshot['wifiPower']))


def sample():
    rows=optional_command(['ps','-axo','rss=,comm='])
    rss=sum(int(line.strip().split(None,1)[0]) for line in rows.splitlines()
            if 'Google Chrome' in line and line.strip().split(None,1)[0].isdigit())
    swap=optional_command(['sysctl','-n','vm.swapusage'])
    match=re.search(r'used\s*=\s*([\d.]+)([KMG])',swap)
    pressure=optional_command(['sysctl','-n','kern.memorystatus_vm_pressure_level'])
    return {'at':time.time(),'chrome_rss_bytes':rss*1024,'swap_raw':swap,
            'swap_used_bytes':float(match[1])*{'K':1024,'M':1024**2,'G':1024**3}[match[2]] if match else None,
            'pressure_level':int(pressure) if pressure.isdigit() else None,
            'pressure_raw':optional_command(['memory_pressure','-Q'])}


def main():
    global ROOT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preflight',action='store_true')
    parser.add_argument('--confirm-disconnected',action='store_true')
    parser.add_argument('--bundle-root',type=Path,default=ROOT,
                        help='Prepared MAP-02 bundle to verify and run')
    args=parser.parse_args()
    ROOT=args.bundle_root.resolve()
    chrome=verify_bundle()
    if args.preflight:
        print('Bundle and runtime preflight passed. No acceptance run performed.')
        return
    hardware=hardware_record()
    before=network_snapshot()
    if not args.confirm_disconnected or not offline(before):
        raise ValueError('Disconnect all networks manually, verify Wi-Fi off, then use --confirm-disconnected')
    if 'Google Chrome' in optional_command(['ps','-axo','comm=']):
        raise ValueError('Quit existing Chrome processes before resource measurement')
    output=ROOT/'evidence'/time.strftime('%Y%m%dT%H%M%SZ',time.gmtime())
    output.mkdir(parents=True,exist_ok=False)
    report={'hardware':hardware,'network_before':before,'samples':[],
            'chrome_rss_limit_bytes':CHROME_RSS_LIMIT_BYTES,
            'acceptance_passed':False,'manual_review_required':True}
    server=None
    browser=None
    try:
        import socket
        probe=socket.socket()
        probe.bind(('127.0.0.1',8778));probe.close()
        with (output/'server.log').open('w') as log:
            server=subprocess.Popen([sys.executable,str(ROOT/'scripts/map02_acceptance_server.py')],stdout=log,stderr=log)
            import urllib.request
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for _ in range(30):
                if server.poll() is not None:raise RuntimeError('Server exited; inspect server.log')
                try:
                    with opener.open('http://127.0.0.1:8778/api/maps/status',timeout=1) as response:
                        if json.load(response)['ready']:break
                except Exception:time.sleep(.5)
            else:raise RuntimeError('Local map assets not ready')
            env=dict(os.environ,CHROME_PATH=chrome,PLAYWRIGHT_MODULE=str(ROOT/'tools/node_modules/playwright/index.mjs'),
                     MAP02_OUTPUT=str(output/'browser'),MAP02_PERFORMANCE='1',MAP02_FIXED_VIEWS='1')
            with (output/'browser.log').open('w') as browser_log:
                report['samples'].append(sample())
                browser=subprocess.Popen([str(ROOT/'tools/node'),str(ROOT/'scripts/validate_map02_isolation.mjs')],env=env,stdout=browser_log,stderr=browser_log)
                deadline=time.monotonic()+1800
                while browser.poll() is None:
                    if time.monotonic()>deadline:raise RuntimeError('Browser run exceeded 30 minutes')
                    time.sleep(1);report['samples'].append(sample())
                report['browser_exit_code']=browser.returncode
        report['network_after']=network_snapshot()
        result=json.loads((output/'browser/report.json').read_text())
        samples=report['samples']
        valid=all(x['swap_used_bytes'] is not None and x['pressure_level'] is not None for x in samples)
        peak=max(x['chrome_rss_bytes'] for x in samples)
        swap=max(x['swap_used_bytes'] for x in samples)-samples[0]['swap_used_bytes'] if valid else None
        report.update(peak_chrome_rss_bytes=peak,peak_swap_growth_bytes=swap)
        report['automated_passed']=bool(browser.returncode==0 and result['passed'] and valid and
            0<peak<=CHROME_RSS_LIMIT_BYTES and swap<=512*1024**2 and all(x['pressure_level']==1 for x in samples) and
            offline(report['network_after']) and len(result['cases'])==3 and
            all(x['readyMs']<=5000 and len(x.get('warmZoomSettleMs',[]))==3 and
                all(0<t<=1000 for t in x['warmZoomSettleMs']) for x in result['cases']))
    except Exception as exc:
        report['error']=str(exc);report['automated_passed']=False
    finally:
        for process in (browser,server):
            if process and process.poll() is None:
                process.terminate()
                try:process.wait(timeout=15)
                except subprocess.TimeoutExpired:process.kill();process.wait()
        (output/'m1-report.json').write_text(json.dumps(report,indent=2)+'\n')
        print(f'Evidence: {output}; automated passed: {report.get("automated_passed",False)}; manual review still required')
    if not report.get('automated_passed'):raise SystemExit(1)


if __name__=='__main__':main()
