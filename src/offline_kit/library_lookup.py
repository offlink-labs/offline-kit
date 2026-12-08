"""Local inventory and verbatim book lookups shared by the three library surfaces."""
import json
from pathlib import Path
import re

RULES = json.loads((Path(__file__).resolve().parents[2] / 'packages/contracts/library-lookups.json').read_text())


def classify(question):
    text = ' '.join(question.split()).rstrip('?.!')
    for key, pattern in RULES.items():
        match = re.fullmatch(pattern, text, re.I)
        if match:
            return key, (match.group(1).strip(' “”—"') if match.lastindex else '')
    return None


def heading_excerpt(body):
    """Locate a prose paragraph, preferring the first identifiable chapter."""
    heading = re.search(r'^[ \t]*(?:chapter\s+(?:[ivxlcdm]+|\d+)\b[^\n]{0,80}|#{1,4} [^\n]+)[ \t]*$', body, re.I | re.M)
    start = heading.end() if heading else 0
    for para in re.finditer(r'[^\n]+(?:\n(?!\s*\n)[^\n]+)*', body[start:]):
        text = para.group().strip()
        if len(text) >= 45 and not text.startswith(('[', '***')):
            pos = start + para.start() + para.group().index(text)
            end = min(len(text), 600)
            if end < len(text):
                boundary = text.rfind(' ', 0, end)
                if boundary > 0:
                    end = boundary
            return text[:end], pos, (heading.group().strip().rstrip('.]') if heading else '')
    return None


def indexed_books(con, evidence):
    """Read declared fields from existing indexes, including pre-release SSDs."""
    has_tags = con.execute("SELECT 1 FROM sqlite_master WHERE name='book_tags'").fetchone()
    fields = 't.title,t.authors' if has_tags else 'NULL,NULL'
    join = ('LEFT JOIN book_tags t ON t.path=f.path AND t.size=f.size AND t.modified_ns=f.modified_ns'
            if has_tags else '')
    rows = con.execute(f"""SELECT f.id,f.path,f.name,substr(f.body,1,12000),f.parse_status,
                                  f.size,f.modified_ns,{fields} FROM files f {join}
                           WHERE f.duplicate_of IS NULL AND
                           (f.path LIKE 'knowledge/books/%' OR f.path LIKE 'knowledge/read/%'
                           OR (f.kind='knowledge' AND (f.name LIKE '%.epub' OR f.name LIKE '%.pdf')))
                           ORDER BY f.path""")
    for fid, path, filename, header, status, size, mtime, title, credits in rows:
        if not evidence.unmanaged(path):
            continue
        title = title or Path(filename).stem
        authors = json.loads(credits) if credits else []
        header = (header or '').split('*** START OF', 1)[0]
        author = re.search(r'^Author:[ \t]*(\S[^\r\n]*)', header, re.M | re.I)
        label = re.search(r'^Title:[ \t]*(\S[^\r\n]*)', header, re.M | re.I)
        if label and author and not authors:
            title, authors = label[1].strip(), [author[1].strip()]
        yield dict(id=fid, path=path, title=title, authors=authors, indexed=status=='indexed',
                   size=size, mtime=mtime)

    if evidence.current:
        # Multiple installed packs can share one document in the receipt projection.
        sql = """SELECT d.id,d.metadata,f.id,f.path,f.size,f.modified_ns,r.status
                 FROM library_documents d JOIN library_representations r ON d.id=r.document_id
                 JOIN files f ON f.id=r.file_id WHERE r.status IN ('indexed','metadata_only','unsupported')
                 ORDER BY d.id,(r.status='indexed') DESC,r.ordinal"""
        seen = set()
        for doc_id, metadata, fid, path, size, mtime, status in con.execute(sql):
            if doc_id in seen:
                continue
            seen.add(doc_id)
            doc = json.loads(metadata)
            yield dict(id=fid, path=path, title=doc['title'], size=size, mtime=mtime,
                       authors=[c['name'] for c in doc['credits'] if c['role'].casefold() in ('author','creator')],
                       indexed=status=='indexed', document_hash=doc_id)


def file_reference(book, label):
    return {'kind': 'local_file', 'item_id': book['id'], 'path': book['path'], 'label': label}


def lookup(intent, con, music, evidence, is_current):
    key, term = intent
    lines, citations = [], []
    if key in ('artists', 'albums'):
        page = music.collections(key, '', 0, 100)
        field = 'artist' if key == 'artists' else 'album'
        for row in page['items']:
            count = row['track_count']
            lines.append(f"{row[field]} — {count} track{'s' if count != 1 else ''}")
            citations.append({'kind': 'library_navigation', 'label': row[field],
                              'category': 'Music', 'query': row[field]})
        if page['next_offset'] is not None:
            lines.append('Showing the first 100. Browse Music for the full list.')
        return {'answer': '\n'.join(lines) or f'No {key} are cataloged.', 'citations': citations, 'category': 'Music'}

    books = []
    for book in indexed_books(con, evidence):
        matches = (any(term.casefold() in author.casefold() for author in book['authors'])
                   if key == 'author' else term.casefold() == book['title'].casefold())
        if matches and is_current(book):
            books.append(book)
    if key == 'author':
        for book in books[:100]:
            lines.append(f"{book['title']} — {', '.join(book['authors'])} · "
                         + ('Text indexed' if book['indexed'] else 'Metadata only'))
            citations.append(file_reference(book, book['path']))
        if len(books) > 100:
            lines.append(f'Showing 100 of {len(books)} books.')
        return {'answer': '\n'.join(lines) or f'No local books with a recorded author matching “{term}”.',
                'citations': citations}
    if len(books) != 1:
        return {'answer': ('Multiple editions match. Choose one in Library.' if books else
                           f'No indexed book title matches “{term}”.'), 'citations': []}
    book = books[0]
    if book['indexed']:
        if 'document_hash' in book:
            for row in evidence.rows(document_hash=book['document_hash']):
                excerpt = heading_excerpt(row[1])
                if excerpt:
                    return {'answer': excerpt[0], 'citations': [row[-1]['receipt_citation']]}
            return {'answer': 'No verified passage is available for this edition.', 'citations': []}
        body = con.execute('SELECT body FROM files WHERE id=?', (book['id'],)).fetchone()[0]
        body = body.replace('\r\n', '\n') if body else ''
        excerpt = heading_excerpt(body)
        if excerpt:
            text, pos, heading = excerpt
            line = body.count('\n', 0, pos) + 1
            location = f'{heading}, line {line}' if heading else f'line {line}'
            page_markers = re.findall(r'^\[page (\d+)\]$', body[:pos], re.M)
            if page_markers and book['path'].lower().endswith('.pdf'):
                location = f'page {page_markers[-1]}, indexed line {line}'
            label = f"{book['title']} · {book['path']} · {location}"
            return {'answer': text, 'citations': [file_reference(book, label)]}
    return {'answer': f"{book['title']} has no indexed passage available to quote.", 'citations': []}
