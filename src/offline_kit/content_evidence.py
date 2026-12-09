"""Receipt-derived evidence. Catalog descriptions are discovery data, never passages."""
import datetime as dt
import hashlib
import json
import sqlite3
from pathlib import Path

from scripts.storage import WorkspaceGuard
from .content_install import InstallStore
from .content_index import snapshot, provenance
from .content_plans import digest


def stamp(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp() if value else None


def label(ref):
    bits = [ref['path'], ref['title'], 'version ' + ref['document_edition']]
    if ref.get('locator'): bits.append(ref['locator'])
    bits.extend(['document ' + ref['document_id'], 'receipt ' + ref['receipt_id'][:12], 'SHA-256 ' + ref['sha256'][:12]])
    if ref.get('source_url'): bits.append(ref['source_url'])
    return '; '.join(bits)


class Evidence:
    def __init__(self, root, con):
        self.store = InstallStore(root, WorkspaceGuard(root, require_mount=False))
        self.state = snapshot(self.store)
        self.excluded = set(provenance(self.state))
        # Old managed editions must never re-enter RAG as unattributed local files.
        for rid in self.store.registry()['history']:
            receipt = self.store.receipt(rid)
            self.excluded.update(v['entry']['destination'] for v in receipt['assets'].values())
        self.current = False
        if con is not None and con.execute("SELECT 1 FROM sqlite_master WHERE name='library_passages_fts'").fetchone():
            row = con.execute("SELECT value FROM library_meta WHERE key='receipt_snapshot'").fetchone()
            version = con.execute("SELECT value FROM library_meta WHERE key='receipt_evidence_version'").fetchone()
            self.current = bool(row and row[0] == self.state['fingerprint'] and version and version[0] == '1')
        self.editions = {}
        for active in self.state['packs'].values():
            for membership in active['pack']['documents']:
                receipt = self.state['receipts'][active['receipt_id']]
                if membership['document_id']+'@'+membership['edition'] in receipt['documents']:
                    self.editions.setdefault(membership['document_id'],set()).add(membership['edition'])
        self.checked = {}
        self.con = con

    def unmanaged(self, path):
        return path not in self.excluded and not path.startswith('knowledge/packs/')

    def rows(self, match=None, *, cutoff=None, currentness=False, versions=(), limit=128, document_hash=None, file_paths=None):
        if not self.current: return []
        sql = '''SELECT p.document_id,p.receipt_id,p.representation,p.ordinal,p.body,
                        r.path,r.member,r.format,r.sha256,c.locator,f.indexed_at
                 FROM library_passages_fts p
                 JOIN library_documents d ON d.id=p.document_id
                 JOIN library_representations r ON r.document_id=p.document_id
                   AND r.receipt_id=p.receipt_id AND r.ordinal=p.representation
                 JOIN library_document_chunks c ON c.document_id=p.document_id
                   AND c.receipt_id=p.receipt_id AND c.representation=p.representation AND c.ordinal=p.ordinal
                 JOIN files f ON f.id=r.file_id WHERE r.status='indexed' '''
        params = []
        if file_paths is not None:
            if not file_paths: return []
            sql += ' AND r.path IN (' + ','.join('?' for _ in file_paths) + ')'
            params.extend(file_paths)
        if document_hash:
            sql += ' AND p.document_id=?'; params.append(document_hash)
        if match:
            sql += ' AND library_passages_fts MATCH ?'; params.append(match)
        if versions:
            sql += ' AND (' + ' OR '.join("(json_extract(d.metadata,'$.edition')=? OR json_extract(d.metadata,'$.edition') LIKE ?)" for _ in versions) + ')'
            for version in versions: params.extend((version, version + '.%'))
        sql += (' ORDER BY bm25(library_passages_fts),' if match else ' ORDER BY ') + 'p.document_id,p.receipt_id,p.representation,p.ordinal LIMIT ?'; params.append(limit)
        seen = set()
        for doc_hash, rid, ordinal, chunk, body, path, member, fmt, sha, locator, indexed in self.con.execute(sql, params):
            receipt = self.state['receipts'].get(rid)
            if receipt is None: continue
            chosen = next((v for v in receipt['documents'].values() if digest(v['document']) == doc_hash), None)
            if chosen is None or int(ordinal) not in chosen['representations']: continue
            doc = chosen['document']; representation = doc['representations'][int(ordinal)]
            packs = [{'id': k, 'edition': v['pack']['edition']} for k, v in self.state['packs'].items()
                     if v['receipt_id'] == rid and any(m['document_id'] == doc['id'] and m['edition'] == doc['edition']
                                                      for m in v['pack']['documents'])]
            if not packs: continue
            packs = [{'id':k, 'edition':v['pack']['edition']} for k,v in self.state['packs'].items()
                     if any(m['document_id']==doc['id'] and m['edition']==doc['edition'] for m in v['pack']['documents'])]
            installed = next((v for v in receipt['assets'].values()
                              if v['entry']['asset']['id'] == representation['asset_id']
                              and v['entry']['asset']['version'] == representation['version']), None)
            if (not installed or installed['entry']['destination'] != path or
                    installed['result']['sha256'] != sha or representation.get('member') != member): continue
            verified = stamp(doc.get('verified_at'))
            if cutoff is not None and (not indexed or indexed < cutoff or verified is not None and verified < cutoff): continue
            if currentness and verified is None: continue
            if versions and not any(doc['edition'] == v or doc['edition'].startswith(v + '.') for v in versions): continue
            key = (path, sha)
            if key not in self.checked:
                try:
                    self.checked[key] = self.store.hash(path) == (sha, installed['result']['bytes'])
                except (OSError, RuntimeError):
                    self.checked[key] = False
            if not self.checked[key]: continue
            identity = (doc_hash, sha, member, int(chunk))
            if identity in seen: continue
            seen.add(identity)
            # Archive/page locators originate from parser mappings, not document text.
            ref = {'kind':'installed_passage', 'document_id':doc['id'], 'document_edition':doc['edition'],
                   'title':doc['title'], 'credits':doc['credits'], 'rights':doc['rights'], 'notice':doc.get('notice'),
                   'receipt_id':rid, 'catalog_release':receipt['catalog_release'], 'packs':packs,
                   'asset_id':representation['asset_id'], 'asset_version':representation['version'],
                   'sha256':sha, 'path':path, 'member':member, 'locator':(('page ' + locator) if fmt == 'pdf' and locator else ('archive:' + locator) if fmt == 'zip' and locator else locator) or f'chunk {int(chunk)+1}',
                   'source_url':doc['source_page'], 'published_at':doc.get('published_at'),
                   'source_verified_at':doc.get('verified_at'), 'indexed_at':indexed, 'publisher_sha256_verified':installed['result']['publisher_sha256_verified']}
            ref['label'] = label(ref)
            # Preserve filename-based passage selectors while using a receipt-specific member path.
            display_path = path + '::' + member if member else path
            yield (display_path,body,doc['source_page'],doc['edition'],doc['rights']['license'],indexed,
                         'indexed',verified,doc.get('published_at'),{'receipt_citation':ref})

    def fingerprint(self):
        values = []
        paths = {row[0] for row in self.con.execute("SELECT DISTINCT path FROM library_representations WHERE status='indexed'")} if self.current else set()
        for path in sorted(paths):
            try: value = self.store.hash(path)
            except (OSError, RuntimeError): value = None
            values.append((path, value))
        projection = []
        if self.current:
            for row in self.con.execute('SELECT document_id,receipt_id,representation,ordinal,body FROM library_passages_fts ORDER BY document_id,receipt_id,representation,ordinal'):
                projection.append((*row[:4], hashlib.sha256(row[4].encode()).hexdigest()))
        return digest({'active':self.state['fingerprint'], 'current':self.current, 'files':values, 'projection':projection})
