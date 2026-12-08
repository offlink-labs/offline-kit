"""Verified local samples using the existing content receipts and SQLite catalog."""
from contextlib import redirect_stdout
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import time

from scripts.storage import PinnedDirectory, WorkspaceGuard, path_identity
from .content_catalog import validate_catalog
from .content_install import InstallStore, install_plan, recover_projection, BASE
from .content_plans import build_plan, digest
from . import content_index
from .sqlite_snapshot import readonly_snapshot

PACK_ID = 'offline-kit-samples'
PREFIX = 'knowledge/docs/offline-kit-sample/'
QUERY = 'blue travel pouch'
VERSION = '1'


class SampleError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def load_bundle(root):
    root = Path(root)
    if any(p.is_symlink() and str(p) not in ('/tmp','/var') for p in (root,*root.parents)) or not root.is_dir():
        raise SampleError('sample_unavailable', 'The bundled examples are unavailable. Reinstall the application.')
    for path in (root / 'manifest.json', root / 'LICENSE.txt'):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
            raise SampleError('sample_invalid', 'The bundled example metadata could not be verified.')
    def require(condition):
        if not condition:
            raise ValueError('Invalid sample manifest')
    try:
        manifest = json.loads((root / 'manifest.json').read_text())
        require(type(manifest['schema_version']) is int and manifest['schema_version'] == 1 and manifest['id'] == PACK_ID and manifest['version'] == VERSION)
        require(manifest['source_type'] == 'bundled' and manifest['license'] == 'AGPL-3.0-only' and manifest['query'] == QUERY)
        records = manifest['documents']
        require(len(records) == 3 and {d['id'] for d in records} == {'welcome','packing-list','how-it-works'})
        require(len({d['file'] for d in records}) == 3)
        for document in records:
            name = document['file']
            require(name == document['id'] + '.md')
            require(document['path'] == PREFIX + name)
            require(document['source_reference'] == f'bundled://{PACK_ID}/{VERSION}/{name}')
            path = root / name
            require(not path.is_symlink() and path.is_file() and 0 < path.stat().st_size <= 32768)
            raw = path.read_bytes()
            require(type(document['bytes']) is int and len(raw) == document['bytes'])
            require(hashlib.sha256(raw).hexdigest() == document['sha256'])
            raw.decode('utf-8')
        require({p.name for p in root.iterdir()} == {'manifest.json','LICENSE.txt',*(d['file'] for d in records)})
    except (KeyError, ValueError, TypeError, OSError, UnicodeError):
        raise SampleError('sample_invalid', 'The bundled examples failed their size or integrity check.') from None
    return manifest


def bundle_path(resource_root):
    resource_root = Path(resource_root)
    candidate = resource_root.parent / 'samples'
    return candidate if candidate.exists() or candidate.is_symlink() else resource_root / 'resources/sample-library'


def _catalog(manifest):
    catalog = {'schema_version':3,'release':{'id':'offline-kit-samples-1','status':'draft',
               'published_at':None,'min_reader_version':1},'packs':[], 'documents':[], 'assets':[]}
    for record in manifest['documents']:
        id = 'offline-kit-sample-' + record['id']
        catalog['documents'].append({'id':id,'edition':VERSION,'kind':'document','title':record['title'],
            'title_origin':'publisher','credits':[{'name':'Offline Kit project','role':'author'}],
            'language':'en','source_page':record['source_reference'],'published_at':None,'verified_at':None,
            'summary':None,'summary_origin':'unknown','topics':['offline-kit-example'],
            'rights':{'license':manifest['license'],'license_url':None,'attribution':'Offline Kit project',
                'copyright':None,'modifications':None,'review_status':'reviewed',
                'review_evidence':'Original project text; resources/sample-library/LICENSE.txt and project LICENSE.',
                'redistribution':'permitted'},
            'notice':'Bundled original example. A matching bundled hash is not independent publisher verification.',
            'representations':[{'asset_id':id,'version':VERSION,'format':'md','role':'primary'}]})
        catalog['assets'].append({'id':id,'version':VERSION,'source_url':record['source_reference'],
            'download_url':record['source_reference'],'connector':'bundled','format':'md','bytes':record['bytes'],
            'max_bytes':record['bytes'],'sha256':record['sha256'],'publisher_checksum':None,
            'refresh_days':36500,'mirrors':[],'bundled_destination':record['path']})
    catalog['packs'].append({'id':PACK_ID,'edition':VERSION,'title':'Offline Kit sample library',
        'description':'Three original local examples for reading, search and source inspection.',
        'language':'en','topics':['offline-kit-example'],'audience':'First-time users',
        'documents':[{'document_id':d['id'],'edition':VERSION,'required':True} for d in catalog['documents']]})
    return validate_catalog(catalog)


class _SampleStore(InstallStore):
    def copy(self, source, target, expected, size):
        if not target.startswith(PREFIX):
            return super().copy(source, target, expected, size)
        # Unlike refreshable aliases, bundled samples never replace an existing file.
        try:
            if self.hash(target) != (expected, size):
                raise SampleError('sample_conflict', 'An example file was changed. It has been preserved; choose another kit to try the original examples.')
            return
        except FileNotFoundError:
            pass
        with PinnedDirectory(self.root, Path(source).parent, expected_identity=self.expected_identity) as src, \
             PinnedDirectory(self.root, Path(target).parent, create=True, expected_identity=self.expected_identity) as dst:
            with src.open(Path(source).name, 'rb') as incoming:
                raw = incoming.read(size + 1)
            if len(raw) != size or hashlib.sha256(raw).hexdigest() != expected:
                raise SampleError('sample_invalid', 'The staged example failed verification.')
            temporary = '.sample-' + os.urandom(12).hex()
            try:
                with dst.open(temporary,'wb') as outgoing:
                    outgoing.write(raw);outgoing.flush();os.fsync(outgoing.fileno())
                self.guard.check();src.check();dst.check()
                try:
                    os.link(temporary,Path(target).name,src_dir_fd=dst.fds[-1],dst_dir_fd=dst.fds[-1],follow_symlinks=False)
                except FileExistsError:
                    raise SampleError('sample_conflict', 'An example destination appeared during setup. Its contents were preserved.') from None
                os.fsync(dst.fds[-1])
            finally:
                dst.unlink(temporary)


class _LocalLibrary:
    """Adapter passed to the existing installer; it has no network implementation."""
    def __init__(self, store, bundle, manifest):
        self.store,self.bundle = store,bundle
        self.records = {d['source_reference']:d for d in manifest['documents']}
    def load_state(self):
        value = self.store.read('index/library-state.json', {'state_schema_version':2,'assets':{}})
        if not isinstance(value.get('assets'),dict):
            raise SampleError('sample_invalid', 'The content state is unavailable.')
        return value
    def save(self, value, guard=None): self.store.write('index/library-state.json',value)
    @staticmethod
    def _normalise_state(value): return value
    @staticmethod
    def _safe_error(error): return 'The bundled example could not be safely installed.'
    def download(self, asset, state, *, refresh, budget, guard, persist):
        record = self.records.get(asset['url'])
        if record is None or refresh:
            raise SampleError('sample_invalid', 'The bundled example request is invalid.')
        guard.check();raw = (self.bundle / record['file']).read_bytes()
        if len(raw) != record['bytes'] or hashlib.sha256(raw).hexdigest() != record['sha256']:
            raise SampleError('sample_invalid', 'The bundled example changed during installation.')
        self.store.write(asset['path'],raw.decode('utf-8'),text=True)
        now = time.time()
        state['assets'][asset['id']] = {'local_sha256':record['sha256'],'bytes':record['bytes'],
            'retrieved_at':now,'checked_at':now,'etag':None,'last_modified':None}
        persist(state,guard)


class SampleLibrary:
    def __init__(self, resource_root, workspace_root, *, guard=None, expected_identity=None):
        self.resources = Path(resource_root)
        self.root = Path(workspace_root)
        self.bundle = bundle_path(self.resources)
        self.manifest = load_bundle(self.bundle)
        self.guard = guard or WorkspaceGuard(self.root,require_mount=False)
        self.identity = expected_identity or path_identity(self.root)
        self.store = _SampleStore(self.root,self.guard,self.identity)
        self.plan = build_plan(_catalog(self.manifest),[{'id':PACK_ID,'edition':VERSION}])

    def _check(self):
        self.guard.check()
        if path_identity(self.root) != self.identity:
            raise SampleError('workspace_changed','The selected workspace changed. Reconnect and select it again.')

    def status(self):
        self._check()
        result = {'version':VERSION,'installed':False,'files_verified':False,'reading_available':False,
                  'search_checked':False,'receipt_id':None,'welcome_id':None,'packing_id':None,
                  'documents':[],'query':QUERY}
        verified = []
        for record in self.manifest['documents']:
            document = {**record,'item_id':None,'license':self.manifest['license'],'version':VERSION}
            result['documents'].append(document)
            try: verified.append(self.store.hash(record['path']) == (record['sha256'],record['bytes']))
            except FileNotFoundError: verified.append(False)
        result['files_verified'] = all(verified)
        registry = self.store.registry()
        active = registry['active'].get(PACK_ID)
        if active and active.get('edition') == VERSION:
            receipt = self.store.receipt(active['receipt_id'])
            if receipt['plan_id'] != self.plan['id']:
                raise SampleError('sample_invalid','Installed sample metadata does not match this application.')
            result['receipt_id'] = receipt['id']
            result['installed'] = result['files_verified'] and receipt['complete']
        try:
            with PinnedDirectory(self.root,'index',expected_identity=self.identity) as directory:
                with directory.open('catalog.sqlite','rb') as handle:
                    with readonly_snapshot(handle.fileno()) as con:
                        parsed=[]
                        for d in result['documents']:
                            row=con.execute('SELECT id,sha256,body,parse_status,source_url,license FROM files WHERE path=?',(d['path'],)).fetchone()
                            okay=bool(row and row[1]==d['sha256'] and row[3]=='indexed' and row[4]==d['source_reference'] and row[5]==d['license'])
                            parsed.append(okay)
                            if okay:d['item_id']=row[0]
                            if d['id']=='welcome':result['welcome_id']=d['item_id']
                            if d['id']=='packing-list':result['packing_id']=d['item_id']
                        result['reading_available']=result['installed'] and not active.get('index_pending', False) and all(parsed)
                        if result['reading_available']:
                            row=con.execute("SELECT rowid FROM files_fts WHERE files_fts MATCH ? AND rowid=?",('"blue travel pouch"',result['packing_id'])).fetchone()
                            result['search_checked']=row is not None
                directory.check()
        except (FileNotFoundError,sqlite3.Error):
            pass
        self._check()
        return result

    def install(self, progress=None, checkpoint=None):
        progress = progress or (lambda phase,message:None)
        self._check();load_bundle(self.bundle)
        # Fail before staging or receipt activation if any destination is foreign/edited.
        for record in self.manifest['documents']:
            try:
                if self.store.hash(record['path']) != (record['sha256'],record['bytes']):
                    raise SampleError('sample_conflict','An example file was changed. It was preserved; choose another kit to try the original examples.')
            except FileNotFoundError:pass
        with self.store.locked():
            library = _LocalLibrary(self.store,self.bundle,self.manifest)
            progress('samples','Copying the included examples')
            recover_projection(self.store,self.plan['id'],library)
            operation = install_plan(self.store,self.plan,library,checkpoint=checkpoint)
            if operation['state'] != 'completed':
                raise SampleError('sample_install_failed','The included examples could not be prepared. Retry to continue safely.')
            self._check();progress('index','Building search for the examples')
            receipt=self.store.receipt(operation['receipt_id'])
            registry=self.store.registry()
            selected={'pack':self.plan['catalog']['packs'][0],'receipt_id':receipt['id']}
            state={'packs':{PACK_ID:selected},'receipts':{receipt['id']:receipt},'plans':{receipt['id']:self.plan},
                   'fingerprint':digest({k:{'edition':v['edition'],'receipt_id':v['receipt_id']} for k,v in registry['active'].items()})}
            from scripts import index
            con=index.db_connect(self.root)
            try:
                if checkpoint:checkpoint('before_index')
                with redirect_stdout(io.StringIO()):
                    failed=index._scan(con,self.guard,self.root,store=self.store,receipt_state=state,
                        resource_root=self.resources,selected_paths=[d['path'] for d in self.manifest['documents']])
                if failed:raise SampleError('sample_index_failed','The example search index is incomplete. Retry to finish setup.')
                if checkpoint:checkpoint('after_index')
                # Preserve unrelated pending states; only claim the complete projection when all others were already current.
                if all(not v.get('index_pending',False) for k,v in registry['active'].items() if k!=PACK_ID):
                    con.execute('INSERT OR REPLACE INTO library_meta VALUES(?,?)',('receipt_snapshot',state['fingerprint']))
                    con.commit()
                registry['active'][PACK_ID]['index_pending']=False
                self.store.write(f'{BASE}/registry.json',registry)
                if all(not v.get('index_pending',False) for v in registry['active'].values()):
                    self.store.write(f'{BASE}/index.json',{'state':'completed','fingerprint':state['fingerprint'],'updated_at':time.time()})
            finally:con.close()
        self._check();progress('verify','Checking sample files, reading and search')
        status=self.status()
        if not all(status[k] for k in ('files_verified','reading_available','search_checked')):
            raise SampleError('sample_index_failed','The included examples did not pass the reading and search checks. Retry setup.')
        return status
