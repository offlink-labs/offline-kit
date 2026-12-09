"""Receipt-backed, rebuildable Library projection. Never reads the live catalog."""
import json
import datetime as dt
import time
import sqlite3
from pathlib import Path
from scripts.storage import PinnedDirectory

from .content_install import BASE
from .content_plans import digest

SCHEMA = '''
CREATE TABLE IF NOT EXISTS library_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT OR REPLACE INTO library_meta VALUES('schema_version', '2');
CREATE VIRTUAL TABLE IF NOT EXISTS library_passages_fts USING fts5(
    document_id UNINDEXED, receipt_id UNINDEXED, representation UNINDEXED,
    ordinal UNINDEXED, body);
CREATE TABLE IF NOT EXISTS library_documents (
    id TEXT PRIMARY KEY, document_key TEXT NOT NULL, metadata TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS library_packs (
    id TEXT PRIMARY KEY, edition TEXT NOT NULL, receipt_id TEXT NOT NULL, metadata TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS library_memberships (
    pack_id TEXT NOT NULL, document_id TEXT NOT NULL, required INTEGER NOT NULL,
    PRIMARY KEY(pack_id, document_id));
CREATE TABLE IF NOT EXISTS library_document_chunks (
    document_id TEXT NOT NULL, receipt_id TEXT NOT NULL, representation INTEGER NOT NULL,
    ordinal INTEGER NOT NULL, start_offset INTEGER NOT NULL, end_offset INTEGER NOT NULL,
    locator TEXT, PRIMARY KEY(document_id, receipt_id, representation, ordinal));
CREATE TABLE IF NOT EXISTS library_representations (
    document_id TEXT NOT NULL, receipt_id TEXT NOT NULL, ordinal INTEGER NOT NULL,
    file_id INTEGER, path TEXT, member TEXT, format TEXT NOT NULL, sha256 TEXT,
    status TEXT NOT NULL, body TEXT NOT NULL, error TEXT,
    PRIMARY KEY(document_id, receipt_id, ordinal));
'''


def snapshot(store):
    registry = store.registry()
    receipts, plans, packs = {}, {}, {}
    for pack_id, active in sorted(registry['active'].items()):
        receipt_id = active['receipt_id']
        if receipt_id not in receipts:
            receipts[receipt_id] = store.receipt(receipt_id)
            plans[receipt_id] = store.plan(receipts[receipt_id]['plan_id'])
        matches = [p for p in plans[receipt_id]['catalog']['packs']
                   if p['id'] == pack_id and p['edition'] == active['edition']]
        if (len(matches) != 1 or {'id': pack_id, 'edition': active['edition']} not in receipts[receipt_id]['selections']):
            raise ValueError('Active pack is absent from its receipt')
        packs[pack_id] = {'pack': matches[0], 'receipt_id': receipt_id}
    fingerprint = digest({k: {'edition': v['edition'], 'receipt_id': v['receipt_id']}
                          for k, v in registry['active'].items()})
    return {'packs': packs, 'receipts': receipts, 'plans': plans, 'fingerprint': fingerprint}


def provenance(state, store=None):
    """Transport-level provenance only; document credits live in separate rows."""
    paths = {}
    for receipt in state['receipts'].values():
        for installed in receipt['assets'].values():
            entry = installed['entry']; asset = entry['asset']
            legacy = asset.get('legacy', {})
            docs = [v['document'] for k, v in receipt['documents'].items() if k in entry['documents']]
            single = docs[0] if len(docs) == 1 else None
            paths[entry['destination']] = {
                'content_id': legacy.get('source_id', entry['key']), 'source_id': legacy.get('pack_id', 'installed-content'),
                'source_url': asset['source_url'],
                'source_version': (legacy.get('version') or legacy.get('edition')) if legacy else asset['version'],
                'license': single['rights']['license'] if single else 'See installed document credits',
                'source_published_at': single.get('published_at') if single else None,
                'source_verified_at': dt.datetime.fromisoformat(single['verified_at'].replace('Z', '+00:00')).timestamp() if single and single.get('verified_at') else None,
                'index_policy': asset.get('index_policy'),
            }
            if store is not None:
                result = installed['result']
                try:
                    valid = store.hash(entry['destination']) == (result['sha256'], result['bytes'])
                except FileNotFoundError:
                    valid = False
                if not valid:
                    # Changed aliases are not evidence of the installed document.
                    paths[entry['destination']] = {'index_policy': 'metadata_only'}
    return paths


def project(con, store, state, extract, chunker, *, partial=False):
    """Called inside the file-index transaction; shared documents get one identity."""
    if partial:
        # Scoped installation changes only its selected pack and unshared documents.
        selected_ids = set()
        for pack_id in state['packs']:
            selected_ids.update(r[0] for r in con.execute('SELECT document_id FROM library_memberships WHERE pack_id=?', (pack_id,)))
            con.execute('DELETE FROM library_memberships WHERE pack_id=?', (pack_id,))
            con.execute('DELETE FROM library_packs WHERE id=?', (pack_id,))
        for document_id in selected_ids:
            if con.execute('SELECT 1 FROM library_memberships WHERE document_id=?', (document_id,)).fetchone():
                raise ValueError('Scoped projection cannot replace a document shared with another pack')
            for table in ('library_passages_fts', 'library_document_chunks', 'library_representations'):
                con.execute(f'DELETE FROM {table} WHERE document_id=?', (document_id,))
            con.execute('DELETE FROM library_documents WHERE id=?', (document_id,))
    else:
        for table in ('library_passages_fts', 'library_document_chunks', 'library_representations', 'library_memberships', 'library_documents', 'library_packs'):
            con.execute(f'DELETE FROM {table}')
    verified = {}; parsed = {}; inserted = set()
    for pack_id, selected in state['packs'].items():
        pack = selected['pack']; rid = selected['receipt_id']
        receipt = state['receipts'][rid]
        con.execute('INSERT INTO library_packs VALUES(?,?,?,?)',
                    (pack_id, pack['edition'], rid, json.dumps(pack)))
        for membership in pack['documents']:
            key = membership['document_id'] + '@' + membership['edition']
            selected_doc = receipt['documents'].get(key)
            if selected_doc is None:  # Optional document deliberately excluded from the plan.
                continue
            doc = selected_doc['document']; doc_id = digest(doc)
            con.execute('INSERT OR IGNORE INTO library_documents VALUES(?,?,?)',
                        (doc_id, key, json.dumps(doc)))
            con.execute('INSERT INTO library_memberships VALUES(?,?,?)',
                        (pack_id, doc_id, int(membership['required'])))
            for ordinal in selected_doc['representations']:
                identity = (doc_id, rid, ordinal)
                if identity in inserted: continue
                inserted.add(identity)
                rep = doc['representations'][ordinal]
                installed = next((v for v in receipt['assets'].values()
                                  if (v['entry']['asset']['id'], v['entry']['asset']['version']) ==
                                  (rep['asset_id'], rep['version'])), None)
                path = sha = file_id = None; body = ''; error = None; status = 'not_downloaded'; adapter = None
                if installed:
                    path = installed['entry']['destination']; result = installed['result']; sha = result['sha256']
                    cache_key = (path, sha, result['bytes'])
                    if cache_key not in verified:
                        try:
                            verified[cache_key] = store.hash(path) == (sha, result['bytes'])
                        except FileNotFoundError:
                            verified[cache_key] = 'missing'
                    valid = verified[cache_key]
                    if valid is not True:
                        status = 'missing' if valid == 'missing' else 'content_changed'
                    else:
                        row = con.execute('SELECT id FROM files WHERE path=?', (path,)).fetchone()
                        file_id = row[0] if row else None
                        parse_key = (*cache_key, rep.get('member'))
                        if parse_key not in parsed:
                            if installed['entry']['asset'].get('index_policy') in ('metadata_only', 'metadata-only', 'none'):
                                parsed[parse_key] = ('', 'metadata_only', None, None)
                            else:
                                with PinnedDirectory(store.root, Path(path).parent,
                                                     expected_identity=store.expected_identity) as directory:
                                    with directory.open(Path(path).name, 'rb') as handle:
                                        parsed[parse_key] = extract(store.root / path, result['bytes'], path,
                                            member=rep.get('member'), file_descriptor=handle.fileno())
                                    directory.check()
                            # Don't publish text if the projected file changed while parsing.
                            if store.hash(path) != (sha, result['bytes']):
                                raise OSError('Installed content changed while indexing')
                        body, status, adapter, error = parsed[parse_key]
                        if status == 'indexed' and not body.strip():
                            status = 'no_text'
                con.execute('INSERT OR IGNORE INTO library_representations VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                            (doc_id, rid, ordinal, file_id, path, rep.get('member'), rep['format'], sha,
                             status, body, error))
                chunks = [(0, len(body), 'archive:' + rep['member'])] if body and rep.get('member') else chunker(body, adapter)
                con.executemany('INSERT INTO library_document_chunks VALUES(?,?,?,?,?,?,?)',
                                [(doc_id, rid, ordinal, n, start, end, locator)
                                 for n, (start, end, locator) in enumerate(chunks)])
    con.execute('''INSERT INTO library_passages_fts(document_id,receipt_id,representation,ordinal,body)
        SELECT c.document_id,c.receipt_id,c.representation,c.ordinal,
               substr(r.body,c.start_offset+1,c.end_offset-c.start_offset)
        FROM library_document_chunks c JOIN library_representations r
          ON r.document_id=c.document_id AND r.receipt_id=c.receipt_id AND r.ordinal=c.representation
        WHERE r.status='indexed' AND (?=0 OR r.receipt_id IN (SELECT value FROM json_each(?))) ''',
        (int(partial), json.dumps(list(state['receipts']))))
    con.execute("INSERT OR REPLACE INTO library_meta VALUES('receipt_evidence_version','1')")
    if not partial:
        con.execute('INSERT OR REPLACE INTO library_meta VALUES(?,?)', ('receipt_snapshot', state['fingerprint']))


def acknowledge(store, state):
    registry = store.registry()
    for pack_id, selected in state['packs'].items():
        active = registry['active'].get(pack_id)
        if active and active['receipt_id'] == selected['receipt_id']:
            active['index_pending'] = False
    store.write(f'{BASE}/registry.json', registry)
    store.write(f'{BASE}/index.json', {'state': 'completed', 'fingerprint': state['fingerprint'], 'updated_at': time.time()})


def read_library(con, state, *, pack=None, query=''):
    """Only expose rows matching the current active receipt snapshot."""
    packs = []
    current = False
    if con is not None:
        try:
            row = con.execute("SELECT value FROM library_meta WHERE key='receipt_snapshot'").fetchone()
            current = bool(row and row[0] == state['fingerprint'])
        except sqlite3.OperationalError:
            current = False
    documents = {}
    terms = query.casefold().split()[:12]
    for pack_id, selected in state['packs'].items():
        p = selected['pack']; rid = selected['receipt_id']; receipt = state['receipts'][rid]
        keys = []
        for m in p['documents']:
            key = m['document_id'] + '@' + m['edition']
            chosen = receipt['documents'].get(key)
            if chosen is None: continue
            doc = chosen['document']; doc_id = digest(doc); keys.append(doc_id)
            if pack and pack_id != pack: continue
            if doc_id not in documents:
                documents[doc_id] = {'id': doc_id, 'document': doc, 'packs': [], 'representations': [],
                                     '_matches': [t in json.dumps(doc, ensure_ascii=False).casefold() for t in terms]}
            item = documents[doc_id]; item['packs'].append(pack_id)
            if current:
                rows = con.execute('SELECT file_id,path,member,format,sha256,status,body,error FROM library_representations WHERE document_id=? AND receipt_id=? ORDER BY ordinal', (doc_id, rid))
                for row in rows:
                    rep = dict(zip(('file_id','path','member','format','sha256','status','body','error'), row))
                    item['_matches'] = [m or t in rep['body'].casefold() for m, t in zip(item['_matches'], terms)]
                    rep['body'] = rep['body'][:12000]
                    rep['receipt_id'] = rid
                    if rep not in item['representations']: item['representations'].append(rep)
        packs.append({'id': pack_id, 'edition': p['edition'], 'title': p['title'],
                      'receipt_id': rid, 'document_count': len(keys), 'complete': receipt['complete']})
    items = list(documents.values())
    items = [i for i in items if all(i.pop('_matches'))]
    for item in items:
        for rep in item['representations']:
            rep['preview'] = rep.pop('body')[:12000]
        statuses = [r['status'] for r in item['representations']]
        item['status'] = ('index_pending' if not current else 'searchable' if statuses and all(s == 'indexed' for s in statuses)
                          else 'partial' if 'indexed' in statuses else statuses[0] if statuses else 'not_downloaded')
    return {'packs': packs, 'documents': items, 'index_current': current or not packs}
