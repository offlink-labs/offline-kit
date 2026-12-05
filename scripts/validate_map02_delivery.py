#!/usr/bin/env python3
"""Explicit post-publication HTTP checks. Never uploads or edits the catalog.

Use only after publication is approved. Tests can inject an offline transport.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse
import httpx

ORIGIN='https://offlinklabs.com'
REQUIRED_EXPOSED={'accept-ranges','content-length','content-range','etag','last-modified'}


def validate(client, url, archive, expected_bytes, expected_sha256):
    report={'url':url,'checks':{},'errors':[],'passed':False}
    checks=report['checks']
    def check(name, condition):
        checks[name]=bool(condition)
        if not condition:report['errors'].append(name)
    def cors(response):
        allowed=response.headers.get('access-control-allow-origin')
        exposed={x.strip().lower() for x in response.headers.get('access-control-expose-headers','').split(',')}
        return allowed in ('*',ORIGIN) and (allowed=='*' or 'origin' in response.headers.get('vary','').lower()) and REQUIRED_EXPOSED<=exposed
    try:
        archive=Path(archive)
        digest=hashlib.sha256()
        with archive.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
        check('local_identity', archive.stat().st_size==expected_bytes and digest.hexdigest()==expected_sha256)
        if not checks['local_identity']:return report
        head=client.head(url,headers={'Origin':ORIGIN,'Accept-Encoding':'identity'})
        check('head_status',head.status_code==200)
        check('head_size',head.headers.get('content-length')==str(expected_bytes))
        check('head_ranges',head.headers.get('accept-ranges','').lower()=='bytes')
        check('head_cors',cors(head))
        check('head_identity_encoding',head.headers.get('content-encoding','identity')=='identity')
        check('etag_present',bool(head.headers.get('etag')))
        ranges=[(0,min(126,expected_bytes-1)),(expected_bytes//2,min(expected_bytes//2+16383,expected_bytes-1)),(max(0,expected_bytes-1024),expected_bytes-1)]
        with archive.open('rb') as stream:
            for index,(start,end) in enumerate(ranges):
                # Stream so a host ignoring Range cannot force an unbounded body read.
                with client.stream('GET',url,headers={'Range':f'bytes={start}-{end}','Origin':ORIGIN,'Accept-Encoding':'identity'}) as response:
                    prefix=f'range_{index}'
                    check(prefix+'_status',response.status_code==206)
                    check(prefix+'_header',response.headers.get('content-range')==f'bytes {start}-{end}/{expected_bytes}')
                    check(prefix+'_length',response.headers.get('content-length')==str(end-start+1))
                    check(prefix+'_cors',cors(response))
                    check(prefix+'_etag',response.headers.get('etag')==head.headers.get('etag'))
                    check(prefix+'_encoding',response.headers.get('content-encoding','identity')=='identity')
                    if not all(checks[k] for k in checks if k.startswith(prefix)):continue
                    body=bytearray()
                    for block in response.iter_raw(chunk_size=16384):
                        body.extend(block)
                        if len(body)>end-start+1:break
                    stream.seek(start)
                    check(prefix+'_bytes',bytes(body)==stream.read(end-start+1))
        digest=hashlib.sha256();total=0
        with client.stream('GET',url,headers={'Origin':ORIGIN,'Accept-Encoding':'identity'}) as response:
            check('get_status',response.status_code==200)
            check('get_size_header',response.headers.get('content-length')==str(expected_bytes))
            check('get_cors',cors(response))
            check('get_encoding',response.headers.get('content-encoding','identity')=='identity')
            check('get_etag',response.headers.get('etag')==head.headers.get('etag'))
            if all(checks[k] for k in checks if k.startswith('get_')):
                for block in response.iter_raw(chunk_size=65536):
                    total+=len(block)
                    if total>expected_bytes:break
                    digest.update(block)
                check('download_size',total==expected_bytes)
                check('download_sha256',digest.hexdigest()==expected_sha256)
        report['passed']=bool(checks) and all(checks.values())
    except (OSError,ValueError,httpx.HTTPError) as exc:
        report['errors'].append(str(exc))
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--archive',action='append',required=True,metavar='ID=PATH')
    parser.add_argument('--confirm-approved-publication',action='store_true')
    args=parser.parse_args()
    if not args.confirm_approved_publication:parser.error('This command contacts public URLs; publication approval must already be recorded')
    plan=json.loads(args.plan.read_text())
    gates=plan.get('required_release_gates',{})
    from validate_map02_release import GATES
    if any(gates.get(name) is not True for name in GATES) or any(value is not True for value in gates.values()):parser.error('Release gates remain open; no network checks performed')
    mappings={}
    for value in args.archive:
        key,path=value.split('=',1)
        if key in mappings:parser.error('Duplicate archive mapping')
        mappings[key]=Path(path)
    entries=plan['candidates']
    if not entries or len({x['package_id'] for x in entries})!=len(entries) or set(mappings)!={x['package_id'] for x in entries}:parser.error('Archive mappings must match unique plan IDs')
    for item in entries:
        parsed=urlparse(item['planned_url'])
        if parsed.scheme!='https' or parsed.netloc!='maps.offlinklabs.com' or parsed.query or parsed.fragment or parsed.path!='/'+item['planned_object_key']:
            parser.error('Unexpected delivery URL')
        if type(item['bytes']) is not int or not 0<item['bytes']<=100_000_000 or not re.fullmatch('[0-9a-f]{64}',item['sha256']):parser.error('Invalid archive size/hash')
    with httpx.Client(follow_redirects=False,timeout=30,trust_env=False) as client:
        reports=[validate(client,item['planned_url'],mappings[item['package_id']],item['bytes'],item['sha256']) for item in entries]
    print(json.dumps({'scope':'HTTP delivery only; not legal/device acceptance','passed':all(x['passed'] for x in reports),'results':reports},indent=2))
    return 0 if all(x['passed'] for x in reports) else 1


if __name__=='__main__':raise SystemExit(main())
