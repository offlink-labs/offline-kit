"""Validate a portable selection against the local Alpha.4 signed cache. No transfers or writes."""

import json

import re


def check(value, message):
    if not value:
        raise ValueError(message)

def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), 'Duplicate JSON key')
    return obj

def parse(data):
    check(len(data) <= 65536, 'Selection exceeds 64 KiB')
    obj = json.loads(data.decode('utf-8'), object_pairs_hook=unique)
    check(type(obj) is dict and set(obj) == {'schema','platform','name','packs'}, 'Unexpected fields')
    check(obj['schema'] == 'offlinekit.library/1' and obj['platform'] == 'macOS', 'Unsupported schema or platform')
    name = obj['name']
    check(isinstance(name,str) and name.strip() and len(name)<=80 and name.isprintable(), 'Invalid name')
    check(type(obj['packs']) is list and 1 <= len(obj['packs']) <= 100, 'Invalid pack count')
    ids = set()
    for item in obj['packs']:
        check(type(item) is dict and set(item)=={'id','revision','fingerprint'}, 'Unexpected pack fields')
        key = item['id']
        check(type(key) is str and re.fullmatch('[a-z0-9][a-z0-9._-]{0,159}',key) and key not in ids, 'Invalid or duplicate pack ID')
        ids.add(key)
        check(type(item['revision']) is int and 1<=item['revision']<=9007199254740991,'Invalid revision')
        check(type(item['fingerprint']) is str and re.fullmatch('[a-f0-9]{64}',item['fingerprint']), 'Invalid fingerprint')
    return obj

def resolve(obj, doc, plans, us):
    inventory = {p['id']:p for p in doc['packs']}
    output = []
    for item in obj['packs']:
        pid = item['id']
        pack = inventory.get(pid)
        check(pack and 'verified-'+pid in plans, pid+' is unavailable or incompatible')
        check(all(pack[k]==v for k,v in item.items()), pid+' has changed. Review the new release.')
        territories = {f['territory'] for f in pack['files']}
        check(territories <= {'Worldwide','United States only'},'Unrecognized territorial scope')
        check(us or 'United States only' not in territories,'United States only. Confirm U.S. use separately or remove this pack.')
        output.append(dict(id='verified-'+pid, plan_id=plans['verified-'+pid]['id'], name=pack['name'], files=len(pack['files']), bytes=pack['bytes'],
                           territory=sorted(territories), storage_bytes=plans['verified-'+pid]['storage_bytes']))
    return dict(name=obj['name'], packs=output, transfer_bytes=sum(p['bytes'] for p in output))
