"""One bounded, deterministic search stream for files, music and registered apps."""
import re
import sqlite3
from scripts.catalog_visibility import visible_catalog_path


def search_results(con, *, q, category, source, kind, readiness, sort, offset, limit,
                   enrich, registered, music, fields, select):
    con.row_factory = sqlite3.Row
    con.create_function('visible_catalog_path', 1, lambda path: int(visible_catalog_path(path)), deterministic=True)
    tokens = re.findall(r'[^\W_]+', q, re.UNICODE)[:12]
    match = ' OR '.join(f'"{token}"' for token in tokens)
    has_music = bool(con.execute("SELECT 1 FROM sqlite_master WHERE name='music_tracks'").fetchone())
    # FTS ranks from different indexes are not comparable. Use common title
    # relevance tiers, then a stable title/id order, across every result type.
    con.create_function('search_tier', 1, lambda title: (
        0 if q.strip() and (title or '').casefold() == q.strip().casefold() else
        1 if q.strip() and q.strip().casefold() in (title or '').casefold() else
        2 if tokens and any(t.casefold() in (title or '').casefold() for t in tokens) else 3))
    params = []
    file_match = '1'
    ctes = []
    if tokens:
        ctes.append("file_hits AS (SELECT rowid FROM files_fts WHERE files_fts MATCH ?)")
        params.append(match)
        file_match = 'files.id IN (SELECT rowid FROM file_hits)'
    elif q.strip():
        file_match = '0'
    clauses = [file_match, 'files.duplicate_of IS NULL', 'visible_catalog_path(files.path)=1', "files.path NOT LIKE 'maps/packages/%'", 'internal_map_glyph(files.path,files.kind)=0']
    if has_music:
        clauses.append('NOT EXISTS (SELECT 1 FROM music_tracks t WHERE t.relative_path=files.path)')
    for value, sql in [(category, 'in_category(files.path,files.kind,?)=1'), (source, "COALESCE(files.source_id,'local')=?"), (kind, 'files.kind=?')]:
        if value:
            clauses.append(sql)
            params.append(value)
    candidates = ["SELECT 'file' AS type,CAST(files.id AS TEXT) AS id,files.name AS title FROM files WHERE " + ' AND '.join(clauses)]
    if has_music and (not category or category == 'Music') and (not kind or kind == 'knowledge'):
        track_clauses = []
        if tokens:
            track_clauses.append('(t.track_id IN (SELECT track_id FROM music_fts WHERE music_fts MATCH ?) OR f.id IN (SELECT rowid FROM file_hits))')
            params.append(match)
        elif q.strip():
            track_clauses.append('0')
        if source:
            track_clauses.append("COALESCE(f.source_id,'local')=?")
            params.append(source)
        candidates.append("SELECT 'music',t.track_id,t.title FROM music_tracks t LEFT JOIN files f ON f.path=t.relative_path" + (' WHERE ' + ' AND '.join(track_clauses) if track_clauses else ''))
    apps = {}
    for record in registered:
        if category and category not in record['categories'] or kind or source and record['source_id'] != source:
            continue
        if q.strip() and not any(token.casefold() in (record['name'] + ' ' + (record.get('path') or '')).casefold() for token in tokens):
            continue
        apps[str(record['id'])] = record
        candidates.append("SELECT 'app',?,?")
        params.extend([str(record['id']), record['name']])
    ctes.append('candidates AS (' + ' UNION ALL '.join(candidates) + ')')
    ordering = ('search_tier(title),' if sort == 'relevance' and q.strip() else '') + 'title COLLATE NOCASE,type,id'
    rows = con.execute('WITH ' + ','.join(ctes) + ' SELECT * FROM candidates ORDER BY ' + ordering + ' LIMIT 101 OFFSET ?', [*params, offset]).fetchall()
    items, processed = [], 0
    for candidate in rows[:100]:
        processed += 1
        if candidate['type'] == 'app':
            record = dict(apps[candidate['id']])
        elif candidate['type'] == 'file':
            row = con.execute('SELECT ' + select + ' FROM files WHERE files.id=?', (candidate['id'],)).fetchone()
            record = enrich(dict(row))
            record['excerpt'] = ''
            if tokens and record['parse_status'] == 'indexed':
                hit = con.execute("SELECT snippet(files_fts,2,'','',' … ',24) FROM files_fts WHERE files_fts MATCH ? AND rowid=?", (match, candidate['id'])).fetchone()
                record['excerpt'] = hit[0][:500] if hit else ''
        else:
            track = music.public(music.lookup(candidate['id']))
            row = con.execute('SELECT ' + select + ' FROM files WHERE files.path=?', (track['relative_path'],)).fetchone()
            raw = dict(row) if row else {field: None for field in fields}
            raw.update(id='music:' + track['track_id'], path=track['relative_path'], name=track['title'], kind='knowledge', parse_status='metadata_only')
            record = enrich(raw)
            track['available'] = track['available'] and record['locate_available']
            record.update(track=track, categories=['Music'], duration_seconds=None if track['duration_ms'] is None else track['duration_ms']/1000)
            if not track['available']:
                record['readiness'] = 'Unavailable'
            elif track['playable']:
                record['readiness'] = 'Ready offline'
        if readiness and record['readiness'] != readiness:
            continue
        items.append(record)
        if len(items) == limit:
            break
    sources = [row[0] for row in con.execute("SELECT DISTINCT COALESCE(source_id,'local') FROM files WHERE duplicate_of IS NULL ORDER BY 1 LIMIT 1000")]
    if has_music:
        sources.append('local')
    return dict(items=items, registered_items=[], next_offset=offset + processed if processed < len(rows) else None,
                sources=sorted(set(sources) | {r['source_id'] for r in registered}))


def content_discovery(root, query, *, catalog=None, limit=30):
    """Search catalog/receipt metadata explicitly; these records are never RAG text."""
    from contextlib import closing, nullcontext
    from pathlib import Path
    from .content_catalog import load_catalog
    from .content_evidence import Evidence
    from .content_plans import digest
    root = Path(root)
    if catalog is None:
        path = root / 'config/library-packs.json'
        catalog = load_catalog(path) if path.exists() else None
    terms = re.findall(r'[^\W_]+', query.casefold(), re.UNICODE)[:12]
    records = {}
    if catalog:
        for doc in catalog['documents']:
            packs = [{'id': p['id'], 'edition':p['edition'], 'title':p['title']} for p in catalog['packs']
                     if any(m['document_id']==doc['id'] and m['edition']==doc['edition'] for m in p['documents'])]
            records[(doc['id'], doc['edition'])] = {'document':doc, 'packs':packs, 'kind':'catalog_metadata',
                'catalog_release':catalog['release']['id'], 'catalog_digest':digest(catalog),
                'installed':False, 'indexed_text':False, 'receipt_ids':[], 'evidence':False}
    db = root / 'index/catalog.sqlite'
    # No writable SQLite connection and no index creation during discovery.
    from urllib.parse import quote
    with (closing(sqlite3.connect(f'file:{quote(str(db))}?mode=ro', uri=True)) if db.exists() else nullcontext(None)) as con:
        evidence = Evidence(root, con)
        for pid, active in evidence.state['packs'].items():
            receipt = evidence.state['receipts'][active['receipt_id']]
            for membership in active['pack']['documents']:
                chosen = receipt['documents'].get(membership['document_id']+'@'+membership['edition'])
                if chosen is None: continue
                doc = chosen['document']; key = (doc['id'],doc['edition'])
                current = records.get(key)
                if not current or not current['installed']:
                    records[key] = {'document':doc, 'packs':[], 'kind':'receipt_metadata',
                        'catalog_release':receipt['catalog_release'], 'catalog_digest':receipt['catalog_digest'],
                        'installed':True, 'indexed_text':False, 'receipt_ids':[], 'evidence':False}
                record = records[key]
                record['packs'].append({'id':pid,'edition':active['pack']['edition'],'title':active['pack']['title']})
                if receipt['id'] not in record['receipt_ids']: record['receipt_ids'].append(receipt['id'])
                if evidence.current:
                    record['indexed_text'] |= bool(con.execute("SELECT 1 FROM library_representations WHERE document_id=? AND receipt_id=? AND status='indexed' AND body<>''", (digest(doc),receipt['id'])).fetchone())
    import json
    results = [r for r in records.values() if all(t in json.dumps([r['document'],r['packs']],ensure_ascii=False).casefold() for t in terms)]
    results.sort(key=lambda r:(not r['installed'],r['document']['title'].casefold(),r['document']['id'],r['document']['edition']))
    return {'items':results[:max(1,min(limit,100))], 'total':len(results), 'evidence':False,
            'notice':'Catalog and receipt metadata only; not evidence for content answers.'}
