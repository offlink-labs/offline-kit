#!/usr/bin/env python3
"""Read-only macOS RSS checkpoints. Stores totals, never process arguments."""
import argparse, json, re, subprocess, time
from pathlib import Path

def snapshot(label, renderer_pid=None):
    lines=subprocess.check_output(['ps','-axo','pid=,rss=,comm='],text=True).splitlines()
    chrome=[]
    for line in lines:
        parts=line.strip().split(None,2)
        if len(parts)==3 and '/Google Chrome.app/' in parts[2]:
            chrome.append(int(parts[1]))
    listeners=subprocess.check_output(['lsof','-tiTCP:8000','-sTCP:LISTEN'],text=True).split()
    service=sum(int(subprocess.check_output(['ps','-o','rss=','-p',pid],text=True).strip() or 0) for pid in set(listeners))
    footprints=[];peaks=[]
    for pid in set(listeners):
        try:
            report=subprocess.run(['vmmap','-summary',pid],capture_output=True,text=True,timeout=15)
            for values,pattern in [(footprints,r'Physical footprint:\s+([\d.]+)([KMG])'),(peaks,r'Physical footprint \(peak\):\s+([\d.]+)([KMG])')]:
                match=re.search(pattern,report.stdout)
                if match:values.append(float(match[1])*{'K':1/1024,'M':1,'G':1024}[match[2]])
        except (OSError,subprocess.TimeoutExpired):pass
    renderer = {}
    if renderer_pid is not None:
        renderer['renderer_rss_mib'] = round(int(subprocess.check_output(['ps','-o','rss=','-p',str(renderer_pid)],text=True).strip())/1024,2)
        report = subprocess.check_output(['vmmap','-summary',str(renderer_pid)],text=True,timeout=15)
        for key,pattern in [('renderer_footprint_mib',r'Physical footprint:\s+([\d.]+)([KMG])'),('renderer_peak_footprint_mib',r'Physical footprint \(peak\):\s+([\d.]+)([KMG])')]:
            match=re.search(pattern,report)
            renderer[key]=round(float(match[1])*{'K':1/1024,'M':1,'G':1024}[match[2]],2) if match else None
    return {**renderer, 'service_footprint_mib':round(sum(footprints),2) if len(footprints)==len(set(listeners)) else None,
            'service_peak_footprint_mib':round(sum(peaks),2) if len(peaks)==len(set(listeners)) else None,'label':label,'epoch':time.time(),'service_rss_mib':round(service/1024,2),'all_chrome_rss_mib':round(sum(chrome)/1024,2),'chrome_process_count':len(chrome)}
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('label');parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--renderer-pid',type=int)
    args=parser.parse_args();sample=snapshot(args.label,args.renderer_pid)
    with args.output.open('a') as stream:stream.write(json.dumps(sample)+'\n')
    print(json.dumps(sample))
