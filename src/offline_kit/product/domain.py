"""Pure product behavior shared by the desktop and browser adapters."""
import bisect
import hashlib
import json
import re
import unicodedata

from .contracts import ROOT, bounded, fail, validate

UNICODE = json.loads((ROOT / 'schemas/product/unicode-13.json').read_text())
RANGES = UNICODE['assigned_ranges']
STARTS = [r[0] for r in RANGES]
WHITESPACE = re.compile('[\u0009-\u000d\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+')


def normalize(value):
    """Unicode 13 NFKC + default case fold; newer scalars are inert barriers.

    Normalization stability permits newer native engines for assigned scalars.
    The frozen assignment/folding tables prevent host Unicode upgrades changing
    either behavior for codepoints not assigned in the contract version.
    """
    result, run = [], []
    def flush():
        if run:
            result.append(unicodedata.normalize('NFKC', ''.join(run)))
            run.clear()
    for char in value:
        point = ord(char)
        index = bisect.bisect_right(STARTS, point) - 1
        if index >= 0 and point <= RANGES[index][1]:
            run.append(char)
        else:
            flush(); result.append(char)
    flush()
    return ''.join(UNICODE['casefold'].get(str(ord(c)), c) for c in ''.join(result))


def readiness(capability):
    c = validate('capability', capability)
    # A verified phone copy can survive lost SSD selection. SSD bytes still
    # require current read authority; "phone" without ready integrity cannot.
    local = ('phone' in c['locations'] and c['copy_state'] == 'ready') or (
        'ssd' in c['locations'] and c['access'] == 'readable')
    if c['copy_state'] == 'deleting' and not local:
        return {'ready_offline': False, 'reason': 'source_unavailable', 'recovery': 'retry'}
    if c['reader'] != 'supported':
        return {'ready_offline': False, 'reason': 'unsupported_capability',
                'recovery': {'app_needed': 'configure_reader', 'runtime_needed': 'configure_runtime',
                             'online_required': 'connect_online'}.get(c['reader'], 'choose_reader')}
    if local:
        return {'ready_offline': True, 'reason': None, 'recovery': None}
    if c['access'] == 'selection_required':
        return {'ready_offline': False, 'reason': 'permission_required', 'recovery': 'reselect'}
    return {'ready_offline': False, 'reason': 'source_unavailable', 'recovery': 'reconnect'}


def adapt_job(job):
    """Explicit old-job mapping; unknown states fail rather than claim success."""
    bounded(job)
    if not isinstance(job, dict) or not all(key in job for key in ('id', 'kind', 'state')):
        fail()
    states = {'queued': 'queued', 'running': 'running', 'verifying': 'verifying',
              'completed': 'completed', 'done': 'completed', 'succeeded': 'completed',
              'cancelled': 'cancelled', 'failed': 'failed', 'deleting': 'deleting'}
    if job.get('state') not in states:
        fail()
    state, kind = states[job['state']], job['kind']
    out = {'contract_version': 1, 'id': job['id'], 'kind': kind, 'state': state,
           'destination': job.get('destination', 'index' if kind == 'index' else 'ssd'),
           'can_cancel': state in ('queued', 'running', 'verifying')}
    # Existing index progress counts records, not bytes. Never relabel it.
    for key in ('target', 'done_bytes', 'total_bytes', 'verified', 'temporary'):
        if key in job:
            out[key] = job[key]
    if state == 'failed':
        out['error'] = job.get('error') if isinstance(job.get('error'), dict) else {'code': 'unknown', 'retryable': False, 'recovery': 'inspect'}
    if state == 'cancelled':
        out['error'] = {'code': 'cancelled', 'retryable': True, 'recovery': 'retry'}
    return validate('operation', out)


def metadata_search(catalogs, request, capabilities=None):
    validate('search', request)
    bounded(catalogs)
    if not isinstance(catalogs, list) or len(catalogs) > 100:
        fail()
    for c in catalogs:
        validate('catalog', c)
    if len({c['library_id'] for c in catalogs}) != len(catalogs):
        fail()
    capabilities = [] if capabilities is None else capabilities
    bounded(capabilities)
    if not isinstance(capabilities, list):
        fail()
    caps = {}
    for c in capabilities:
        validate('capability', c)
        key = (c['target']['library_id'], c['target']['item_id'], c['target']['revision'], c['action'])
        if key in caps:
            fail()
        caps[key] = readiness(c)['ready_offline']
    fingerprint = []
    rows = []
    for c in sorted(catalogs, key=lambda c: c['library_id']):
        item_prints = []
        for i in sorted(c['items'], key=lambda i: i['id']):
            ready = caps.get((c['library_id'], i['id'], i['revision'], 'read'), False)
            item_prints.append([i['id'], i['revision'], i['title'], i['path'], i['mime_type'],
                                i.get('source_id', ''), i.get('tags', []), i.get('categories', []), i['sha256'], ready])
            rows.append((c['library_id'], i, ready))
        fingerprint.append([c['library_id'], c['revision'], item_prints])
    token = 'v1:' + hashlib.sha256(json.dumps(fingerprint, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()
    if request.get('snapshot', token) != token or (request.get('offset', 0) and 'snapshot' not in request):
        fail('conflict')
    filters = request.get('filters', {})
    if any(x not in ('ready_offline', 'unavailable') for x in filters.get('availability', [])):
        fail()
    terms = [t for t in WHITESPACE.split(normalize(request['query'])) if t]
    matches = []
    for library, item, ready in rows:
        values = [normalize(item['title']), normalize(item['path'].split('/')[-1])]
        values += [normalize(t) for t in item.get('tags', [])]
        if not all(any(t in v for v in values) for t in terms):
            continue
        fields = {'library_ids': [library], 'source_ids': [item.get('source_id', '')],
                  'mime_types': [item['mime_type']], 'categories': item.get('categories', []),
                  'availability': ['ready_offline' if ready else 'unavailable']}
        if any(wanted and not set(wanted).intersection(fields[name]) for name, wanted in filters.items()):
            continue
        matches.append((library, item))
    matches.sort(key=lambda row: (normalize(row[1]['title']), row[0], row[1]['id']))
    offset, limit = request.get('offset', 0), request.get('limit', 50)
    page = matches[offset:offset + limit]
    return {'contract_version': 1, 'snapshot': token, 'total': len(matches),
            'refs': [{'library_id': library, 'item_id': i['id'], 'revision': i['revision']} for library, i in page],
            'next_offset': offset + limit if offset + limit < len(matches) else None}
