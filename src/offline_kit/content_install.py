"""Recoverable content installs: frozen plans, immutable bytes, receipts, activation.

All writes are serialized and use pinned, no-follow workspace directories. The
existing library downloader is injected so its TLS, resume and budget safeguards
remain the single transfer implementation.
"""
from contextlib import contextmanager
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import time

from scripts.storage import PinnedDirectory, StorageError, WorkspaceGuard
from .content_catalog import CatalogError
from .content_plans import digest, validate_plan
from .paths import PathError, writer_paths

BASE = 'runtime/content'
MAX_STATE = 32 * 1024 * 1024
HEX = re.compile(r'[0-9a-f]{64}')


def identifier(value):
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise CatalogError('Invalid plan, receipt, or object ID')
    return value


def object_path(sha):
    return f'{BASE}/objects/{identifier(sha)}/payload'


class InstallStore:
    def __init__(self, root, guard=None, expected_identity=None):
        self.root = Path(root)
        self.guard = guard or WorkspaceGuard(root)
        self.paths = writer_paths(self.root, self.guard)
        self.expected_identity = self.paths.workspace_identity
        if expected_identity is not None and self.expected_identity != expected_identity:
            raise PathError('selection_changed')
        self._lock = None
        self._lock_lost = False

    def check(self):
        self.paths.check()
        if self._lock_lost:
            raise StorageError('Installation lock changed')
        if self._lock is not None:
            directory, handle = self._lock
            try:
                directory.check()
                if not os.path.samestat(directory.stat('install.lock'), os.fstat(handle.fileno())):
                    raise StorageError('Installation lock changed')
            except (OSError, StorageError):
                self._lock_lost = True
                raise

    def pin_destination(self, relative, *, root=None):
        """Map existing portable filenames to authorized publication directories."""
        self.check()
        if root is not None and Path(root) != self.root:
            raise PathError('conflicting_roots')
        name = str(relative)
        if name.startswith(BASE + '/'):
            role, child = 'content', name[len(BASE) + 1:]
            section, _, tail = child.partition('/')
            if section in ('plans', 'operations', 'transfers', 'objects', 'receipts'):
                role, child = section, tail
        else:
            role, _, child = name.partition('/')
            if role not in ('knowledge', 'datasets', 'maps', 'installers') and name not in (
                    'index/library-state.json', 'runtime/onboarding/progress.json'):
                raise PathError('invalid_reference')
        # Validate the unnormalized leaf as well as the directory. The descriptor
        # remains the authority during open, replacement and cleanup.
        self.paths.resolve(role, child)
        return self.paths.pin(role, child.rpartition('/')[0] or None, create=True)

    @contextmanager
    def locked(self):
        self.check()
        # Keep the existing filesystem failure for a redirected install lock.
        if (self.root / BASE).is_symlink():
            raise OSError('Unsafe content directory')
        with self.paths.pin('content', create=True) as directory:
            with directory.open('install.lock', 'ab') as handle:
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    raise CatalogError('Another content operation is running') from exc
                self._lock = directory, handle
                try:
                    yield self
                    self.check()
                finally:
                    self._lock = None
                    fcntl.flock(handle, fcntl.LOCK_UN)

    def read(self, relative, default=None):
        self.check()
        try:
            with PinnedDirectory(self.root, Path(relative).parent, expected_identity=self.expected_identity) as directory:
                with directory.open(Path(relative).name, 'rb') as handle:
                    raw = handle.read(MAX_STATE + 1)
                directory.check(); self.check()
            if len(raw) > MAX_STATE:
                raise CatalogError('Install state exceeds size limit')
            value = json.loads(raw)
            if not isinstance(value, dict): raise CatalogError('Install state must be an object')
            return value
        except FileNotFoundError:
            return copy.deepcopy(default)
        except (ValueError, UnicodeError) as exc:
            raise CatalogError('Invalid content installation state') from exc

    def write(self, relative, value, immutable=False, text=False):
        data = value if text else json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + '\n'
        if len(data.encode()) > MAX_STATE:
            raise CatalogError('Installation record exceeds size limit')
        self.check()
        with self.pin_destination(relative) as directory:
            name = Path(relative).name
            if immutable and directory.exists(name):
                with directory.open(name, 'rb') as existing:
                    if existing.read(MAX_STATE + 1) != data.encode():
                        raise CatalogError('Immutable install record conflicts with existing data')
                return
            temporary = '.' + name + '.' + secrets.token_hex(8)
            try:
                with directory.open(temporary, 'w') as handle:
                    handle.write(data); handle.flush(); os.fsync(handle.fileno())
                self.check(); directory.replace(temporary, name)
                os.fsync(directory.fds[-1])
            finally:
                directory.unlink(temporary)

    def save_plan(self, plan):
        plan = validate_plan(plan)
        self.write(f'{BASE}/plans/{plan["id"]}.json', plan, immutable=True)
        return plan['id']

    def plan(self, plan_id):
        value = self.read(f'{BASE}/plans/{identifier(plan_id)}.json')
        if value is None: raise CatalogError('Saved download plan not found')
        plan = validate_plan(value)
        if plan['id'] != plan_id: raise CatalogError('Saved plan ID mismatch')
        return plan

    def registry(self):
        registry = self.read(f'{BASE}/registry.json', {'schema_version':1,'active':{},'history':[], 'assets':{}})
        if registry.get('schema_version') != 1 or any(not isinstance(registry.get(k), dict) for k in ('active','assets')) or not isinstance(registry.get('history'), list):
            raise CatalogError('Invalid installation registry')
        return registry

    def receipt(self, receipt_id):
        result = self.read(f'{BASE}/receipts/{identifier(receipt_id)}/receipt.json')
        if result is None or result.get('receipt_schema_version') != 1 or result.get('id') != receipt_id or digest({k:v for k,v in result.items() if k != 'id'}) != receipt_id:
            raise CatalogError('Installation receipt is missing or corrupt')
        plan = self.plan(result.get('plan_id'))
        expected = {entry['key']:entry for entry in plan['assets']}
        if (result.get('selections') != plan['selections'] or result.get('documents') != plan['documents'] or
                result.get('edition_fingerprints') != plan['edition_fingerprints'] or
                result.get('catalog_release') != plan['catalog']['release']['id'] or
                result.get('catalog_digest') != digest(plan['catalog']) or
                not isinstance(result.get('assets'), dict)):
            raise CatalogError('Receipt does not match its immutable plan')
        for key, installed in result['assets'].items():
            if not isinstance(installed, dict) or key not in expected or installed.get('entry') != expected[key]:
                raise CatalogError('Receipt contains an unplanned asset')
            record = installed.get('result', {})
            if not isinstance(record, dict) or record.get('local_path') != object_path(record.get('sha256')) or type(record.get('bytes')) is not int or record['bytes'] <= 0:
                raise CatalogError('Receipt has an invalid installed object')
            asset = expected[key]['asset']
            if (record.get('publisher_sha256_verified') != bool(asset['publisher_checksum'] and asset['publisher_checksum']['evidence']) or
                    record.get('catalog_sha256_matched') != (asset['sha256'] is not None)):
                raise CatalogError('Receipt overstates verification')
        return result

    def hash(self, relative):
        with PinnedDirectory(self.root, Path(relative).parent, expected_identity=self.expected_identity) as directory:
            with directory.open(Path(relative).name, 'rb') as handle:
                before = os.fstat(handle.fileno()); sha = hashlib.sha256(); size = 0
                for chunk in iter(lambda:handle.read(1024 * 1024), b''):
                    self.check();sha.update(chunk);size += len(chunk)
                after = os.fstat(handle.fileno())
            signature = lambda st:(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
            if signature(before) != signature(after) or signature(after) != signature(directory.stat(Path(relative).name)):
                raise CatalogError('Content changed during verification')
            self.check();directory.check()
            return sha.hexdigest(), size

    def copy(self, source, target, expected, size):
        """Publish a verified copy; source files and previous objects stay intact."""
        with PinnedDirectory(self.root, Path(source).parent, expected_identity=self.expected_identity) as src, \
             self.pin_destination(target) as dst:
            temporary = '.' + Path(target).name + '.' + secrets.token_hex(8)
            try:
                sha = hashlib.sha256(); count = 0
                with src.open(Path(source).name, 'rb') as incoming, dst.open(temporary, 'wb') as outgoing:
                    for chunk in iter(lambda:incoming.read(1024 * 1024), b''):
                        self.check(); count += len(chunk)
                        if count > size: raise CatalogError('Content grew during publication')
                        outgoing.write(chunk);sha.update(chunk)
                    outgoing.flush();os.fsync(outgoing.fileno())
                src.check();dst.check();self.check()
                if sha.hexdigest() != expected or count != size:
                    raise CatalogError('Content changed during publication')
                dst.replace(temporary, Path(target).name);os.fsync(dst.fds[-1])
            finally:
                dst.unlink(temporary)


def attribution(receipt):
    records = []
    for key, selected in receipt['documents'].items():
        document = selected['document']
        representations = [document['representations'][i] for i in selected['representations']]
        records.append({'document_id':document['id'], 'edition':document['edition'],
                        'ready':key in receipt['ready_documents'],
                        'title':document['title'], 'credits':document['credits'],
                        'source_page':document['source_page'], 'rights':document['rights'],
                        'notice':document['notice'], 'representations':representations})
    return {'receipt_id':receipt['id'], 'catalog_release':receipt['catalog_release'],
            'documents':records, 'files':receipt['assets']}


def attribution_markdown(value):
    # Plain text fields in a Markdown document; escape markup from source metadata.
    def clean(text):
        text = str(text if text is not None else 'Not recorded')
        return ''.join('\\' + c if c in '\\`*_{}[]<>#' else c for c in text)
    lines = ['# Installed content sources', '', 'Receipt: ' + value['receipt_id'], '']
    for document in value['documents']:
        lines += ['## ' + clean(document['title']), '', 'Edition: ' + clean(document['edition']),
                  'Availability: ' + ('installed' if document['ready'] else 'incomplete'),
                  'Source: ' + clean(document['source_page'])]
        lines += [clean(c['role']) + ': ' + clean(c['name']) for c in document['credits']]
        lines += [clean(k) + ': ' + clean(v) for k,v in document['rights'].items()]
        lines += ['Notice: ' + clean(document['notice']), '']
    return '\n'.join(lines) + '\n'


def _check_result(store, result, asset):
    actual, size = store.hash(object_path(result['sha256']))
    if actual != result['sha256'] or size != result['bytes'] or size > asset['max_bytes'] or size <= 0:
        raise CatalogError('Installed object failed verification')
    if asset['sha256'] and actual != asset['sha256']:
        raise CatalogError('Installed object differs from catalog digest')
    if asset['bytes'] is not None and size != asset['bytes']:
        raise CatalogError('Installed object differs from catalog size')
    checksum = asset['publisher_checksum']
    if checksum and actual != checksum['sha256']:
        raise CatalogError('Installed object differs from publisher checksum')
    return result


def _result(store, path, asset, record, adopted=False):
    sha, size = store.hash(path)
    result = {'sha256':sha,'bytes':size,'local_path':object_path(sha),
              'retrieved_at':record.get('retrieved_at'), 'checked_at':record.get('checked_at'),
              'verified_at':time.time(), 'etag':record.get('etag'), 'last_modified':record.get('last_modified'),
              'publisher_sha256_verified':bool(asset['publisher_checksum'] and asset['publisher_checksum']['evidence']),
              'catalog_sha256_matched':asset['sha256'] is not None,
              'legacy_adopted':adopted}
    # Validate bytes before publishing an immutable object.
    if size <= 0 or size > asset['max_bytes'] or (asset['bytes'] is not None and size != asset['bytes']):
        raise CatalogError('File size does not match download plan')
    expected = asset['sha256'] or (asset['publisher_checksum'] or {}).get('sha256')
    if expected and sha != expected: raise CatalogError('File hash does not match download plan')
    try:
        existing, existing_size = store.hash(result['local_path'])
        if existing != sha or existing_size != size: raise CatalogError('Immutable object is corrupt')
    except FileNotFoundError:
        store.copy(path, result['local_path'], sha, size)
    return result


def _project(store, receipt, library):
    """Rebuild old state/path views after activation. Safe to retry after a crash."""
    state = library.load_state()
    for key, installed in receipt['assets'].items():
        entry = installed['entry']; result = installed['result']; asset = entry['asset']
        _check_result(store, result, asset)
        source_id = asset.get('legacy', {}).get('source_id', key)
        destination = entry['destination']
        try:
            current_sha, current_size = store.hash(destination)
            if current_sha != result['sha256']:
                old = state['assets'].get(source_id, {})
                if current_sha != old.get('local_sha256') or old.get('local_path') != destination:
                    raise CatalogError('Compatibility destination contains changed or untracked content; preserved')
                store.copy(result['local_path'], destination, result['sha256'], result['bytes'])
        except FileNotFoundError:
            store.copy(result['local_path'], destination, result['sha256'], result['bytes'])
        state['assets'][source_id] = {'content_id':source_id,'source_id':entry['packs'][0],
            'local_path':destination,'download_status':'VERIFIED','bytes':result['bytes'],
            'local_sha256':result['sha256'], 'publisher_sha256_verified':result['publisher_sha256_verified'],
            'retrieved_at':result['retrieved_at'],'checked_at':result['checked_at'],
            'etag':result['etag'],'last_modified':result['last_modified'],
            'source_version':asset.get('legacy',{}).get('version',asset['version']),
            'license':'; '.join(dict.fromkeys(receipt['documents'][d]['document']['rights']['license'] or 'Not recorded' for d in entry['documents']))}
        library.save(state, store)


def install_plan(store, plan, library, *, max_bytes=None, enable_kiwix=False, cancel=None, progress=None, checkpoint=None):
    """Execute a saved plan under the caller's store lock; return durable outcome.

    checkpoint is an internal failure-injection hook for crash-recovery fixtures.
    No catalog is reread. Retry the same ID to resume interrupted staging files.
    """
    plan = validate_plan(plan)
    from .signed_downloads import check_install
    check_install(store, plan)
    budget = plan['max_bytes'] if max_bytes is None else max_bytes
    if type(budget) is not int or budget < plan['max_bytes']:
        raise CatalogError('Transfer budget must cover the frozen plan')
    if any(e['asset']['connector']=='kiwix_zim' for e in plan['assets']) and not enable_kiwix:
        raise CatalogError('Kiwix downloads require explicit confirmation')
    if not plan['assets']: raise CatalogError('Selected packs have no downloadable assets')
    store.save_plan(plan)
    registry = store.registry()
    existing = store.read(f'{BASE}/operations/{plan["id"]}.json')
    if existing and existing.get('state') == 'completed':
        receipt = store.receipt(existing.get('receipt_id'))
        if any(registry['active'].get(s['id'],{}).get('receipt_id') != receipt['id'] for s in receipt['selections']):
            raise CatalogError('A newer installation is active; use a newly reviewed plan')
        # A completed refresh cycle is immutable even after its freshness period
        # expires. A new explicit update creates a new cycle and plan ID.
        _project(store, receipt, library)
        return existing
    # Prevent an existing immutable edition from being silently redefined.
    for selection in plan['selections']:
        for receipt_id in registry['history']:
            prior = store.receipt(receipt_id)
            if prior['catalog_release'] == plan['catalog']['release']['id'] and prior['catalog_digest'] != digest(plan['catalog']):
                raise CatalogError('Catalog release identity was reused with different metadata')
            if selection in prior['selections'] and prior['edition_fingerprints'][selection['id']] != plan['edition_fingerprints'][selection['id']]:
                raise CatalogError('Immutable pack edition was redefined')
            for installed in prior['assets'].values():
                old_asset = installed['entry']['asset']
                for entry in plan['assets']:
                    asset = entry['asset']
                    if (old_asset['id'],old_asset['version']) == (asset['id'],asset['version']) and old_asset != asset:
                        raise CatalogError('Immutable asset version was redefined')
    transfer_path = f'{BASE}/transfers/{plan["id"]}.json'
    journal_path = f'{BASE}/operations/{plan["id"]}.json'
    transfer = store.read(transfer_path, {'state_schema_version':2,'assets':{}})
    journal = {'schema_version':1,'plan_id':plan['id'],'state':'running','assets':{},'errors':{},'receipt_id':None}
    store.write(journal_path, journal)
    budget = {'remaining':budget}
    def check():
        store.check()
        if cancel and cancel(): raise KeyboardInterrupt('Cancelled')
    def persist(state, guard=None):
        store.write(transfer_path, library._normalise_state(state))
    def point(name):
        if checkpoint: checkpoint(name)
    try:
        check()
        if shutil.disk_usage(store.root).free < plan['storage_bytes']:
            raise CatalogError('Insufficient free storage for staging, retained editions and local copies')
        for entry in plan['assets']:
            check(); asset = entry['asset']; key = entry['key']
            try:
                result = None
                previous = registry['assets'].get(key)
                if previous and plan['mode'] == 'download':
                    result = _check_result(store, previous, asset)
                if result is None and asset['sha256']:
                    try:
                        sha,size = store.hash(object_path(asset['sha256']))
                        result = _check_result(store, {'sha256':sha,'bytes':size, 'local_path':object_path(sha),
                            'retrieved_at':None,'checked_at':None,'verified_at':time.time(), 'etag':None,'last_modified':None,
                            'publisher_sha256_verified':bool(asset['publisher_checksum'] and asset['publisher_checksum']['evidence']),
                            'catalog_sha256_matched':True, 'legacy_adopted':False}, asset)
                    except FileNotFoundError:
                        pass
                staging = f'{BASE}/staging/{plan["id"]}/{key}/payload'
                if result is None:
                    legacy_state = library.load_state()['assets'].get(asset.get('legacy',{}).get('source_id'), {})
                    # Adoption never moves or deletes an existing legacy file. A verified
                    # immutable snapshot retains its bytes across subsequent updates.
                    if 'legacy' in asset and previous is None and not any(v.get('destination') == entry['destination'] for v in registry.get('aliases', {}).values()):
                        try:
                            sha,size = store.hash(entry['destination'])
                            if legacy_state.get('local_sha256') and legacy_state['local_sha256'] != sha:
                                raise CatalogError('Legacy file differs from recorded hash; preserved')
                            adopted = _result(store, entry['destination'], asset, legacy_state, adopted=True)
                            if plan['mode']=='download': result = adopted
                            else: previous = adopted
                        except FileNotFoundError:
                            pass
                    if result is None:
                        if previous and plan['mode']=='update' and key not in transfer['assets']:
                            _check_result(store, previous, asset)
                            store.copy(previous['local_path'], staging, previous['sha256'], previous['bytes'])
                            transfer['assets'][key] = {'content_id':key,'local_path':staging,'local_sha256':previous['sha256'],
                                'bytes':previous['bytes'],'checked_at':previous['checked_at'], 'retrieved_at':previous['retrieved_at'],
                                'etag':previous['etag'],'last_modified':previous['last_modified']}
                            persist(transfer)
                        docs = [plan['documents'][d]['document'] for d in entry['documents']]
                        publisher = asset['publisher_checksum']
                        downloader = {'id':key,'pack_id':entry['packs'][0], 'url':asset['download_url'],
                            'path':staging,'max_mb':asset['max_bytes']/1_000_000,'_managed_staging':True,
                            'max_bytes':asset['max_bytes'], 'expected_bytes':asset['bytes'],
                            'expected_sha256':asset['sha256'] or (publisher or {}).get('sha256'),
                            'mirror_urls':[mirror['url'] for mirror in asset['mirrors']],
                            'refresh_days':asset['refresh_days'], 'license':docs[0]['rights']['license'],
                            'version':asset['version']}
                        if publisher and publisher['evidence']: downloader['sha256'] = publisher['sha256']
                        class TransferGuard:
                            def check(self): check()
                            def pin_destination(self, relative, *, root):
                                return store.pin_destination(relative, root=root)
                        library.download(downloader, transfer, refresh=plan['mode']=='update', budget=budget,
                                         guard=TransferGuard(), persist=persist)
                        point('after_download')
                        result = _result(store, staging, asset, transfer['assets'][key])
                journal['assets'][key] = {'entry':entry,'result':result}
                point('after_object')
            except (OSError, ValueError, RuntimeError) as exc:
                journal['errors'][key] = library._safe_error(exc)
            store.write(journal_path, journal)
            if progress: progress(len(journal['assets']))
        check()
        if any(e['required'] and e['key'] not in journal['assets'] for e in plan['assets']) or not journal['assets']:
            journal['state'] = 'failed'; store.write(journal_path, journal); return journal
        # A document enters a receipt only if every selected representation exists.
        available = set(journal['assets'])
        documents = {d:v for d,v in plan['documents'].items() if all(e['key'] in available for e in plan['assets'] if d in e['documents'])}
        receipt = {'receipt_schema_version':1,'plan_id':plan['id'], 'catalog_release':plan['catalog']['release']['id'],
                   'catalog_digest':digest(plan['catalog']), 'selections':plan['selections'],
                   'edition_fingerprints':plan['edition_fingerprints'],
                   'created_at':time.time(),'documents':documents, 'assets':journal['assets'],
                   'optional_errors':journal['errors'], 'complete':not journal['errors']}
        # Include attribution for every stored file, including a partially available
        # optional document, without claiming that document is fully installed.
        receipt['documents'] = plan['documents']
        receipt['ready_documents'] = list(documents)
        receipt['id'] = digest(receipt)
        store.write(f'{BASE}/receipts/{receipt["id"]}/receipt.json', receipt, immutable=True)
        credits = attribution(receipt)
        store.write(f'{BASE}/receipts/{receipt["id"]}/SOURCES.json', credits, immutable=True)
        store.write(f'{BASE}/receipts/{receipt["id"]}/SOURCES.md', attribution_markdown(credits), immutable=True, text=True)
        point('before_activation');check()
        check_install(store, plan)
        for selection in plan['selections']:
            registry['active'][selection['id']] = {'edition':selection['edition'],'receipt_id':receipt['id'], 'index_pending':True}
        registry['history'].append(receipt['id'])
        for key, installed in journal['assets'].items(): registry['assets'][key] = installed['result']
        registry.setdefault('aliases', {}).update({key:{'destination':item['entry']['destination']} for key,item in journal['assets'].items()})
        store.write(f'{BASE}/registry.json',registry)
        journal['receipt_id'] = receipt['id'];journal['state'] = 'projection_pending'
        store.write(journal_path,journal);point('after_activation')
        _project(store, receipt, library)
        journal['state'] = 'completed' if not journal['errors'] else 'partial'
        store.write(journal_path,journal)
        return journal
    except KeyboardInterrupt:
        journal['state'] = 'projection_pending' if journal['receipt_id'] else 'cancelled'
        store.write(journal_path,journal);return journal
    except BaseException:
        # If activation committed, leave the receipt as authority and retry its
        # compatibility projection on recovery; never roll back verified objects.
        journal['state'] = 'projection_pending' if journal['receipt_id'] else 'interrupted'
        store.write(journal_path,journal)
        raise


def recover_projection(store, plan_id, library):
    journal = store.read(f'{BASE}/operations/{identifier(plan_id)}.json')
    registry = store.registry()
    # The registry is the commit point. Recover a crash immediately after its
    # atomic replacement, even if the operation journal was not yet updated.
    if journal and not journal.get('receipt_id'):
        candidates = {v['receipt_id'] for v in registry['active'].values()}
        for receipt_id in candidates:
            receipt = store.receipt(receipt_id)
            if receipt['plan_id'] == plan_id and all(registry['active'].get(s['id'],{}).get('receipt_id') == receipt_id for s in receipt['selections']):
                journal.update(state='projection_pending', receipt_id=receipt_id)
                break
    if journal and journal['state'] == 'projection_pending' and journal.get('receipt_id'):
        receipt = store.receipt(journal['receipt_id'])
        if any(registry['active'].get(s['id'],{}).get('receipt_id') != receipt['id'] for s in receipt['selections']):
            raise CatalogError('A newer installation is active; refusing obsolete recovery')
        _project(store, receipt, library)
        journal['state'] = 'completed' if receipt['complete'] else 'partial'
        store.write(f'{BASE}/operations/{plan_id}.json', journal)
        return journal
    return None
