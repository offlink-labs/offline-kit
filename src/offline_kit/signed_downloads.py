"""OK18. Verify the private cache on every display, plan and activation."""
import base64
import datetime as dt
from http.client import HTTPException as TransportError
import json
import platform
import re
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .content_catalog import CatalogError, migrate_catalog
from .content_plans import build_plan, digest
from .download_trust import KEYS, ORIGIN, RFC_PINS

READERS = {'txt':'Text reader', 'md':'Markdown reader', 'pdf':'PDF reader', 'epub':'EPUB reader', 'html':'Browser'}
CACHE = 'runtime/content/signed-downloads.json'
PREFIX = 'verified-'
LIMIT = 2_100_000


def require(ok):
    if not ok:
        raise CatalogError('Download selection unavailable. Refresh and review the current edition.')


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs))
    return data


def verified(envelope, *, fresh=True):
    require(isinstance(envelope, dict) and set(envelope) == {'payload', 'signature'})
    raw = envelope['payload'].encode('utf-8')
    require(len(raw) <= 1_000_000 and len(envelope['signature']) == 512)
    signature = base64.b64decode(envelope['signature'], validate=True)
    doc = json.loads(raw, object_pairs_hook=unique)
    require(set(doc) == {'schema','version','key','issued','expires','packs'})
    require(doc['schema'] == 'offlink.downloads/1' and re.fullmatch('[1-9][0-9]{0,19}', doc['version']))
    generation = int(doc['version'])
    pin = next((p for p in KEYS if p['id'] == doc['key'] and int(p['from']) <= generation
                and (not p['until'] or generation < int(p['until']))), None)
    require(pin and len(signature) == 384)
    # Only public key material and the detached signature touch temporary storage.
    with tempfile.TemporaryDirectory() as tmp:
        key, sig = Path(tmp)/'public.pem', Path(tmp)/'signature'
        pem = base64.encodebytes(base64.b64decode(pin['spki'])).decode()
        key.write_text('-----BEGIN PUBLIC KEY-----\n'+pem+'-----END PUBLIC KEY-----\n')
        sig.write_bytes(signature)
        result = subprocess.run(['/usr/bin/openssl','dgst','-sha256','-verify',str(key),'-signature',str(sig)],
                                input=raw, capture_output=True, timeout=5, env={'PATH':'/usr/bin:/bin'})
        require(result.returncode == 0)
    require(type(doc['issued']) is int and type(doc['expires']) is int and
            0 < doc['expires'] - doc['issued'] <= 72*3600000)
    if fresh:
        require(doc['issued'] <= time.time()*1000 < doc['expires'])
    require(isinstance(doc['packs'], list) and len(doc['packs']) <= 100)
    require(len({p['id'] for p in doc['packs']}) == len(doc['packs']))
    return doc


def compatible(pack, native):
    target = {'Darwin':'macOS','Linux':'Linux','Windows':'Windows'}.get(platform.system())
    require(target and target in pack['platforms'])
    files = pack['files']
    if pack['id'].startswith('custom-'):
        # Cross-library membership is signed, but origin, format and digests
        # must still agree with the independently trusted local inventory.
        require(len(pack['id']) <= 72 and re.fullmatch(r'custom-[a-z0-9]+(-[a-z0-9]+)*',pack['id']))
        require(pack['fingerprint'] == digest([pack['id'], *(f['sha256'] for f in files)]))
        local = {a['id']:a for a in native['assets'] if a.get('legacy')}
    else:
        base = build_plan(native, [{'id':pack['id']}])
        require(base['assets'] and base['edition_fingerprints'][pack['id']] == pack['fingerprint'])
        local = {e['asset']['id']:e['asset'] for e in base['assets']}
    require(files and len({f['sha256'] for f in files}) == len(files))
    require(len({f['source'] for f in files}) == len(files))
    require(0 < sum(f['bytes'] for f in files) == pack['bytes'] <= pack['limit'] and pack['bytes'] <= 2_000_000_000)
    for f in files:
        require(f['route'] in ('user-download','redistribution') and f['format'] in READERS and
                f['requirements'] in (None,READERS[f['format']]))
        require(all(isinstance(f[k],str) and f[k].strip() for k in ('version','title','attribution','territory','terms')))
        require(urlsplit(f['terms']).scheme == 'https' and urlsplit(f['terms']).hostname)
        require(type(f['bytes']) is int and f['bytes'] > 0 and re.fullmatch('[0-9a-f]{64}', f['sha256']))
        require(f['installed_bytes'] is None or 0 < f['installed_bytes'] <= f['bytes'])
        if f['source'] in local:
            a = local[f['source']]
            require(a['connector'] == 'direct_https' and a['format'] == f['format'] and
                    a['download_url'] == f['url'] and a['sha256'] == f['sha256'] and f['bytes'] <= a['max_bytes'])
        else:
            require(f['format'] == 'txt' and RFC_PINS.get(f['source']) == (f['url'],f['bytes'],f['sha256']))


def catalog(doc, pack, native):
    compatible(pack, native)
    pid = PREFIX + pack['id']
    edition = 'ok17-' + doc['version'] + '-' + str(pack['revision'])
    date = dt.datetime.fromtimestamp(doc['issued']/1000, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    members, documents, assets = [], [], []
    for f in pack['files']:
        source = PREFIX + f['source']
        version = 'verified-' + digest(f)[:32]
        members.append(dict(document_id=source, edition=version, required=True))
        rights = dict(license=f['terms'], license_url=f['terms'], attribution=f['attribution'],
                      copyright=None, modifications=None, review_status='reviewed', review_evidence=f['terms'],
                      redistribution='permitted' if f['route']=='redistribution' else 'prohibited')
        documents.append(dict(id=source, edition=version, kind='document', title=f['title'], title_origin='curator',
            credits=[], language=None, source_page=f['url'], published_at=None, verified_at=None,
            summary=None, summary_origin='unknown', topics=[], rights=rights,
            notice=' · '.join([f['version'],f['attribution'],f['territory'],f['route']]),
            representations=[dict(asset_id=source,version=version,format=f['format'],role='primary')]))
        assets.append(dict(id=source, version=version, source_url=f['url'], download_url=f['url'],
            format=f['format'], connector='direct_https', bytes=f['bytes'], max_bytes=f['bytes'],
            sha256=f['sha256'], publisher_checksum=None, refresh_days=1, mirrors=[]))
    return dict(schema_version=3,release=dict(id='ok17-'+digest([pid,edition])[:32],status='published',
        published_at=date,min_reader_version=1),documents=documents,assets=assets,
        packs=[dict(id=pid,edition=edition,title=pack['name'],description=pack['name']+' · Signed selection '+doc['version'],
                    language=None,topics=[],audience=None,documents=members)])


INVALID = (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError, OSError, TransportError, subprocess.SubprocessError)


def available(store, native):
    try:
        cached = store.read(CACHE)
        if not cached:
            return {}, None
        doc = verified(cached['envelope'])
    except INVALID:
        return {}, None
    result = {}
    for pack in doc['packs']:
        try:
            value = catalog(doc, pack, native)
            pid = value['packs'][0]['id']
            result[pid] = build_plan(value,[{'id':pid}])
        except INVALID:
            continue
    return result, doc


def check_install(store, plan):
    ids = [p['id'] for p in plan['selections']]
    if not any(pid.startswith(PREFIX) for pid in ids):
        return
    require(len(ids)==1)
    native = getattr(store, 'bundled_catalog', None)
    if native is None:
        native = migrate_catalog(store.read('config/library-packs.json'))
    current, _ = available(store, native)
    require(current.get(ids[0]) == plan)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(path):
    request = Request(ORIGIN+path, headers={'User-Agent':'OFFLINK-Offline-Kit/18.0','Accept':'application/json'})
    with build_opener(NoRedirect).open(request, timeout=15) as response:
        require(response.status == 200)
        raw = response.read(LIMIT+1)
        require(len(raw) <= LIMIT)
        return json.loads(raw, object_pairs_hook=unique)


def profiles(feed):
    require(feed['schema_version']==1 and isinstance(feed['libraries'],list) and len(feed['libraries'])<=10000)
    result = []
    for item in feed['libraries']:
        card = {k:item[k] for k in ('id','name','subject','finding','provider','source_url')}
        require(all(isinstance(v,str) and 0<len(v)<=4096 for v in card.values()))
        url = urlsplit(card['source_url'])
        require(url.scheme=='https' and url.hostname and not url.username and not url.password)
        result.append(card)
    return result


def update(store):
    envelope = fetch('/downloads/catalog.json')
    doc = verified(envelope)
    with store.locked():
        old = store.read(CACHE)
        if old:
            prior = verified(old['envelope'], fresh=False)
            require(int(doc['version']) > int(prior['version']) or envelope == old['envelope'])
        verified(envelope)
        store.write(CACHE, {'envelope':envelope})
    # A Discover outage must never prevent a signed withdrawal.
    try:
        feed = fetch('/channels/discover.json')
        profiles(feed)
        with store.locked():
            store.write('runtime/content/discover.json',feed)
        return True
    except INVALID:
        return False


def discover(store, native):
    from .discover_seed import PROFILES
    try:
        feed = store.read('runtime/content/discover.json')
        cards = profiles(feed) if feed else PROFILES
    except INVALID:
        cards = PROFILES
    plans, doc = available(store, native)
    return dict(libraries=cards, version=doc['version'] if doc else None,
                expires=doc['expires'] if doc else None, compatible=len(plans),
                unavailable=len(doc['packs'])-len(plans) if doc else 0)
