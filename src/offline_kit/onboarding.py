"""Versioned first-use progress backed by real preview/search acknowledgements.

Readiness comes from sample files/catalog probes. A short-lived proof records a
successful API response; the client acknowledges it only after rendering that
response. This is observed UI progress, not proof that a person read the text.
"""
import hashlib
import secrets
import threading
import time
import uuid

from .content_install import InstallStore

VERSION = 1
STEPS = ('read', 'search', 'source')
STATE_PATH = 'runtime/onboarding/progress.json'


class OnboardingError(ValueError):
    pass


class Onboarding:
    def __init__(self, context, *, sample_factory=None, clock=time.monotonic):
        self.context = context
        self.clock = clock
        self.lock = threading.RLock()
        self.proofs = {}
        self.ask_lock = threading.Lock()
        self.store = InstallStore(context.workspace_root, guard=context._guard,
                                  expected_identity=context._identity)
        if sample_factory is None:
            from .sample_library import SampleLibrary
            sample_factory = SampleLibrary
        self.samples = sample_factory(context.resource_root, context.workspace_root,
                                      guard=context._guard, expected_identity=context._identity)

    def _kit_id(self):
        self.context.check_workspace()
        kit = self.store.read('kit.json')
        if not kit or kit.get('state') != 'ready' or type(kit.get('format_version')) is not int or kit.get('format_version') != 1:
            raise OnboardingError('Select a ready Offline Kit workspace and retry.')
        try:
            return str(uuid.UUID(kit['kit_id']))
        except (KeyError, ValueError, TypeError, AttributeError):
            raise OnboardingError('Workspace identity is unavailable. Select the kit again.') from None

    def _snapshot(self):
        kit_id = self._kit_id()
        sample = self.samples.status()
        binding = (kit_id, VERSION, sample['version'], sample.get('receipt_id'))
        progress = self.store.read(STATE_PATH, {})
        if (progress.get('kit_id'), progress.get('version'), progress.get('sample_version'),
                progress.get('receipt_id')) != binding:
            progress = dict(kit_id=kit_id, version=VERSION, sample_version=sample['version'],
                            receipt_id=sample.get('receipt_id'), completed=[], skipped=False, finished=False)
        if (type(progress.get('version')) is not int or
                not isinstance(progress.get('completed'), list) or
                progress['completed'] != list(STEPS[:len(progress['completed'])]) or
                type(progress.get('skipped')) is not bool or type(progress.get('finished')) is not bool or
                (progress.get('finished') and progress['completed'] != list(STEPS))):
            raise OnboardingError('Walkthrough progress is damaged. Keep your files and retry setup.')
        return sample, progress, binding

    @staticmethod
    def _public(sample, progress):
        ready = {key:bool(sample.get(key)) for key in ('files_verified','reading_available','search_checked')}
        return {'enabled':True, 'kit_id':progress['kit_id'], 'version':VERSION,
                'sample':{'status':'ready' if all(ready.values()) else 'incomplete' if sample.get('installed') else 'missing',
                          'version':sample['version'], 'readiness':ready, 'receipt_id':sample.get('receipt_id'),
                          'welcome_item_id':sample.get('welcome_id'), 'packing_item_id':sample.get('packing_id'),
                          'query':sample.get('query','blue travel pouch'), 'documents':sample.get('documents',[])},
                'completed':[step for step in STEPS if step in progress['completed']],
                'skipped':progress['skipped'], 'finished':progress['finished'],
                'can_ask':all(ready.values()) and progress['completed'] == list(STEPS),
                'ai':'Not configured — optional'}

    def status(self):
        with self.lock:
            sample, progress, _ = self._snapshot()
            return self._public(sample, progress)

    def ask(self):
        from .sample_answer import ask_packing_list
        if not self.ask_lock.acquire(blocking=False):
            raise OnboardingError('A local answer is already in progress.')
        try:
            with self.lock:
                sample, progress, binding = self._snapshot()
                if not self._public(sample, progress)['can_ask']:
                    raise OnboardingError('Complete the three verified examples before asking.')
                document = next(d for d in sample['documents'] if d['id'] == 'packing-list')
            answer = ask_packing_list(self.samples, document)
            with self.lock:
                sample, progress, current = self._snapshot()
                if current != binding or not self._public(sample, progress)['can_ask']:
                    raise OnboardingError('The sample workspace changed. Reopen the example and try again.')
            return answer
        finally:
            self.ask_lock.release()

    def install(self, cancelled=lambda:False):
        def checkpoint(_phase):
            self.context.check_workspace()
            if cancelled():
                raise OnboardingError("Sample setup stopped safely. Reopen the library to continue.")
        with self.lock:
            self._kit_id()
            checkpoint("start")
            self.samples.install(checkpoint=checkpoint)
            self.proofs.clear()
            return self.status()

    def _issue(self, action, binding):
        now = self.clock()
        self.proofs = {k:v for k,v in self.proofs.items() if v[2] > now}
        if len(self.proofs) >= 64:
            self.proofs.pop(next(iter(self.proofs)))
        token = secrets.token_urlsafe(32)
        self.proofs[hashlib.sha256(token.encode()).digest()] = (action, binding, now + 600)
        return token

    def preview_evidence(self, record, text):
        with self.lock:
            sample, _, binding = self._snapshot()
            if not sample.get('files_verified') or not sample.get('reading_available'):
                return {}
            doc = next((d for d in sample.get('documents',[]) if d.get('item_id') == record.get('id')), None)
            if not doc or doc.get('path') != record.get('path') or hashlib.sha256(text.encode()).hexdigest() != doc.get('sha256'):
                return {}
            if record['id'] == sample.get('welcome_id'):
                return {'read':self._issue('read', binding)}
            if (record['id'] == sample.get('packing_id') and record.get('source_url') == doc.get('source_reference')
                    and record.get('license') == doc.get('license') and record.get('source_version')):
                return {'source':self._issue('source', binding)}
            return {}

    def search_evidence(self, query, items):
        with self.lock:
            sample, _, binding = self._snapshot()
            if (query.strip().casefold() != sample.get('query','').casefold() or
                    not sample.get('files_verified') or not sample.get('search_checked') or
                    not any(item.get('id') == sample.get('packing_id') for item in items)):
                return {}
            return {'search':self._issue('search', binding)}

    def event(self, action, proof=None):
        if action not in (*STEPS, 'skip', 'replay', 'finish'):
            raise OnboardingError('Choose a supported walkthrough action.')
        with self.lock, self.store.locked():
            sample, progress, binding = self._snapshot()
            completed = progress['completed']
            consume_key = None
            if action in STEPS:
                if not all(sample.get(k) for k in ('files_verified','reading_available','search_checked')):
                    raise OnboardingError('Verify the sample library before continuing the walkthrough.')
                if action not in completed:
                    if any(step not in completed for step in STEPS[:STEPS.index(action)]):
                        raise OnboardingError('Complete the earlier walkthrough step first.')
                    if not isinstance(proof, str) or not 32 <= len(proof) <= 256:
                        raise OnboardingError('Open the example or search result again before continuing.')
                    consume_key = hashlib.sha256(proof.encode()).digest()
                    value = self.proofs.get(consume_key)
                    if value is None or value[:2] != (action, binding) or value[2] <= self.clock():
                        raise OnboardingError('This walkthrough result expired. Open the example or search again.')
                    completed.append(action)
                    progress['skipped'] = False
            elif action == 'skip':
                progress['skipped'] = True
            elif action == 'replay':
                progress.update(completed=[], skipped=False, finished=False)
                self.proofs.clear()
            elif action == 'finish':
                if any(step not in completed for step in STEPS) or not all(sample.get(k) for k in ('files_verified','reading_available','search_checked')):
                    raise OnboardingError('Complete the three verified steps before finishing.')
                progress.update(finished=True, skipped=False)
            self.store.write(STATE_PATH, progress)
            if consume_key is not None:
                self.proofs.pop(consume_key, None)
            return self._public(sample, progress)
