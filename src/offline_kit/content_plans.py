"""Pure, content-addressed download plans and legacy API projections."""
import copy
import hashlib
import json
import re

from .content_catalog import CatalogError, migrate_catalog, validate_catalog

MAX_PLAN_BYTES = 16 * 1024 * 1024

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False).encode()).hexdigest()


def asset_key(asset):
    return digest(asset)


def destination(asset):
    if asset['connector'] == 'bundled':
        return asset['bundled_destination']
    if 'legacy' in asset:
        return asset['legacy']['destination']
    # Only local policy chooses a path. Never interpret a URL path as a filename.
    extension = asset['format'] if re.fullmatch(r'[a-z0-9.]{1,20}', asset['format']) else 'bin'
    return f"knowledge/packs/{asset_key(asset)}/content.{extension}"


def build_plan(catalog, selections, *, mode='download', cycle='', include_optional=True, choices=None):
    """Freeze exact pack editions and representations. Does not read local state.

    selections is [{id, edition?}]. choices maps document_id@edition to the
    selected representation indexes. Default: primary representation plus parts.
    Update callers supply a fresh cycle token; retries reuse the saved plan.
    """
    catalog = migrate_catalog(catalog)
    if mode not in ('download', 'update') or type(include_optional) is not bool:
        raise CatalogError('Invalid plan mode or optional selection')
    if not isinstance(cycle, str) or len(cycle) > 128 or (mode == 'update' and not cycle):
        raise CatalogError('Updates require an explicit refresh cycle')
    if not isinstance(selections, list) or not selections:
        raise CatalogError('Select at least one pack')
    choices = copy.deepcopy(choices or {})
    if not isinstance(choices, dict):
        raise CatalogError('Representation choices must be an object')
    docs = {(d['id'], d['edition']): d for d in catalog['documents']}
    assets = {(a['id'], a['version']): a for a in catalog['assets']}
    selected, selected_docs, files, used_choices = [], {}, {}, set()
    edition_fingerprints = {}
    seen_packs, seen_docs = set(), {}
    for selection in selections:
        if not isinstance(selection, dict) or set(selection) - {'id', 'edition'}:
            raise CatalogError('Invalid pack selection')
        candidates = [p for p in catalog['packs'] if p['id'] == selection.get('id') and
                      ('edition' not in selection or p['edition'] == selection['edition'])]
        if len(candidates) != 1:
            raise CatalogError('Unknown or ambiguous pack; select an exact edition')
        pack = candidates[0]
        if pack['id'] in seen_packs:
            raise CatalogError('Select each pack only once')
        seen_packs.add(pack['id']); selected.append({'id': pack['id'], 'edition': pack['edition']})
        edition_docs = [docs[(m['document_id'], m['edition'])] for m in pack['documents']]
        edition_assets = {(r['asset_id'], r['version']) for d in edition_docs for r in d['representations']}
        edition_fingerprints[pack['id']] = digest({'pack':pack, 'documents':edition_docs,
            'assets':[assets[k] for k in sorted(edition_assets)]})
        for member in pack['documents']:
            if not member['required'] and not include_optional:
                continue
            doc = docs[(member['document_id'], member['edition'])]
            if doc['id'] in seen_docs and seen_docs[doc['id']] != doc['edition']:
                raise CatalogError('Selected packs require conflicting document editions')
            seen_docs[doc['id']] = doc['edition']
            doc_key = doc['id'] + '@' + doc['edition']
            indexes = choices.get(doc_key)
            if indexes is None:
                indexes = [i for i, r in enumerate(doc['representations']) if r['role'] in ('primary', 'part')]
                if not indexes:
                    raise CatalogError('Choose an explicit representation for ' + doc_key)
            else:
                used_choices.add(doc_key)
            if (not isinstance(indexes, list) or not indexes or
                    any(type(i) is not int or not 0 <= i < len(doc['representations']) for i in indexes) or
                    len(set(indexes)) != len(indexes)):
                raise CatalogError('Invalid representation indexes')
            parts = {i for i,r in enumerate(doc['representations']) if r['role'] == 'part'}
            if not parts.issubset(indexes):
                raise CatalogError('All document parts must be selected')
            if sum(doc['representations'][i]['role'] != 'part' for i in indexes) > 1:
                raise CatalogError('Choose one primary or alternate representation')
            selected_docs[doc_key] = {'document': doc, 'representations': indexes}
            for i in indexes:
                rep = doc['representations'][i]
                asset = assets[(rep['asset_id'], rep['version'])]
                if 'legacy' not in asset and (asset['sha256'] is None or asset['bytes'] is None):
                    raise CatalogError('New catalog assets require pinned bytes and SHA-256 before download planning')
                key = asset_key(asset)
                entry = files.setdefault(key, {'key': key, 'asset': asset, 'destination': destination(asset),
                                               'required': False, 'documents': [], 'packs': []})
                entry['required'] |= member['required']
                if doc_key not in entry['documents']: entry['documents'].append(doc_key)
                if pack['id'] not in entry['packs']: entry['packs'].append(pack['id'])
    if choices.keys() - used_choices:
        raise CatalogError('Representation choice does not belong to selected documents')
    destinations = [e['destination'] for e in files.values()]
    if len(set(destinations)) != len(destinations):
        raise CatalogError('Selected assets have conflicting destinations')
    entries = list(files.values())
    # Same pinned bytes need only one transfer, though representations/credits stay distinct.
    unique = {}
    for e in entries:
        token = e['asset']['sha256'] or e['key']
        unique[token] = max(unique.get(token, 0), e['asset']['max_bytes'])
    plan = {'plan_schema_version': 1, 'catalog': catalog, 'selections': selected,
            'mode': mode, 'cycle': cycle, 'include_optional': include_optional, 'choices': choices,
            'documents': selected_docs, 'assets': entries, 'max_bytes': sum(unique.values()),
            'edition_fingerprints':edition_fingerprints,
            # Staging, immutable storage, and compatibility copies can coexist.
            'storage_bytes': sum(a['asset']['max_bytes'] for a in entries) * 3 + (100_000_000 if entries else 0)}
    plan['id'] = digest(plan)
    if len(json.dumps(plan, ensure_ascii=False).encode()) > MAX_PLAN_BYTES:
        raise CatalogError('Resolved plan exceeds 16 MiB; select fewer packs')
    return copy.deepcopy(plan)


def validate_plan(plan):
    if not isinstance(plan, dict): raise CatalogError('Plan must be an object')
    try:
        expected = build_plan(plan['catalog'], plan['selections'], mode=plan['mode'], cycle=plan['cycle'],
                              include_optional=plan['include_optional'], choices=plan['choices'])
    except (KeyError, TypeError) as exc:
        raise CatalogError('Malformed download plan') from exc
    if expected != plan:
        raise CatalogError('Download plan was modified or has an invalid ID')
    return expected


def legacy_view(catalog, selections=None):
    """Project the shared catalog into the established pack/source response shape.

    Multiple editions require explicit selection through the plan API/CLI; do not
    guess which edition is latest from a human-readable version string.
    """
    catalog = validate_catalog(catalog)
    packs, sources = [], []
    for selection in (selections if selections is not None else [{'id':p['id']} for p in catalog['packs']]):
        plan = build_plan(catalog, [selection])
        chosen = plan['selections'][0]
        pack = next(p for p in catalog['packs'] if p['id']==chosen['id'] and p['edition']==chosen['edition'])
        packs.append({'id':pack['id'], 'description':pack['description'],
                      **{k:pack[k] for k in ('manual_url','hide_when_content_at') if k in pack}})
        for entry in plan['assets']:
            asset = entry['asset']; legacy = asset.get('legacy', {})
            documents = [plan['documents'][key]['document'] for key in entry['documents']]
            first = documents[0]
            record = {'id':legacy.get('source_id', entry['key']), 'pack':pack['id'],
                'connector':asset['connector'], 'source_url':asset['download_url'],
                'destination':entry['destination'], 'format':asset['format'],
                'max_bytes':asset['max_bytes'], 'refresh_days':asset['refresh_days'],
                'license':'; '.join(dict.fromkeys(d['rights']['license'] or 'Not recorded' for d in documents)),
                **{k:asset[k] for k in ('estimated_bytes','enabled_by_default','index_policy') if k in asset},
                **{k:legacy[k] for k in ('version','edition') if k in legacy}}
            if not legacy: record['edition'] = asset['version']
            for key in ('source_page','published_at','verified_at','notice'):
                if first[key] is not None: record[key] = first[key]
            if asset['publisher_checksum']:
                record['publisher_sha256'] = asset['publisher_checksum']['sha256']
            if asset['sha256']:
                record['reviewed_sha256'] = asset['sha256']
            sources.append(record)
    return {'schema_version':2, 'packs':packs, 'sources':sources}
