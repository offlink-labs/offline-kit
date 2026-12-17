"""Signed updater transactions on disposable directories and ephemeral TUF keys.

Native exchange is exercised locally. These are synthetic schema/release fixtures,
not released-archive, physical-disconnect or independent-reader acceptance.
"""
from contextlib import closing
from datetime import timedelta
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from scripts import package_inventory
from src.offline_kit import beta_update as engine
from src.offline_kit.ui_memory import UIMemory
from src.offline_kit.update_trust import TrustError
from update_fixtures import UpdateFixture, NOW

ALPHA='v0.1.0-alpha.5'
BETA='v0.1.0-beta.1'
PATCH='v0.1.0-beta.2'


class InjectedFailure(RuntimeError):
    pass


@unittest.skipUnless(sys.platform == 'darwin' or sys.platform.startswith('linux'), 'Native exchange platform')
class BetaUpdateTests(unittest.TestCase):
    def setUp(self):
        self.case=self.make_fixture()

    def make_fixture(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base=Path(temporary.name).resolve()
        parent=base/'installation'
        root=parent/'kit'
        root.mkdir(parents=True)
        (root/'README.md').write_bytes(b'alpha application')
        (root/'.setup.lock').touch()
        for name,raw in {'knowledge/note.txt':b'synthetic source ambercompass',
                         'models/synthetic.bin':b'inert synthetic model',
                         'projects/keep.txt':b'synthetic project',
                         'config/ai.json':b'{"fixture":true}'}.items():
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
        memory=UIMemory(root,now=lambda:NOW)
        with closing(memory._connect()) as con,con:
            con.execute('UPDATE settings SET display_name=?,retention_days=30',('Fixture',))
            con.execute('INSERT INTO conversations VALUES(?,?,?,?,?,?,?)',
                        ('saved','Synthetic saved chat','fixture','2020-01-01','2020-01-01','9999-01-01',0))
            con.execute('INSERT INTO messages VALUES(?,?,?,?,?,?,?)',
                        ('message','saved','user','synthetic private prompt','[]','fixture','2020-01-01'))
            con.execute('DROP TABLE saved_translations')
            con.execute('PRAGMA user_version=0')
        inventory=package_inventory.build(files={'README.md':{'bytes':17,
            'sha256':hashlib.sha256(b'alpha application').hexdigest()}},
            archive={'name':'alpha-fixture.tar.gz','bytes':1,'sha256':hashlib.sha256(b'x').hexdigest()},
            source_commit='a'*40,package_version=ALPHA)
        fixture=UpdateFixture(base/'bundle')
        fixture.publish(files={'README.md':b'beta application'},from_inventory_sha256=engine.inventory_digest(inventory))
        updater=engine.initialize_fixture(parent,trusted_root=fixture.trusted_root,version=ALPHA,inventory=inventory)
        return SimpleNamespace(base=base,parent=parent,root=root,fixture=fixture,updater=updater,
            original=engine.snapshot(root),initial_state=updater.state(),inventory=inventory)

    def assert_private_state(self, case, version=1):
        with closing(sqlite3.connect(case.root/'runtime/ui/state.sqlite')) as con:
            self.assertEqual(con.execute('PRAGMA user_version').fetchone()[0],version)
            self.assertEqual(con.execute('SELECT display_name,retention_days FROM settings').fetchall(),[('Fixture',30)])
            self.assertEqual(con.execute('SELECT text FROM messages').fetchall(),[('synthetic private prompt',)])
        for name in ('knowledge/note.txt','models/synthetic.bin','projects/keep.txt','config/ai.json'):
            self.assertEqual(engine.snapshot(case.root)['files'][name],case.original['files'][name])

    def apply(self, case=None):
        case=case or self.case
        return case.updater.apply(case.fixture.directory,now=NOW)

    def test_two_supported_transitions_and_idempotent_reopen(self):
        case=self.case
        self.assertEqual(self.apply()['status'],'updated')
        self.assertEqual(case.updater.state()['active']['version'],BETA)
        self.assert_private_state(case)
        original_copy=case.parent/case.updater.state()['previous']['path']
        self.assertEqual(engine.snapshot(original_copy),case.original)
        self.assertEqual(self.apply()['status'],'already-current')
        first=case.updater.state()['active']['inventory']
        case.fixture.publish(version=PATCH,sequence=2,metadata_version=2,from_version=BETA,
            from_inventory_sha256=engine.inventory_digest(first),files={'README.md':b'beta patch application','scripts/new.py':b'# inert fixture\n'})
        self.assertEqual(self.apply()['version'],PATCH)
        self.assert_private_state(case)
        self.assertEqual((case.root/'README.md').read_bytes(),b'beta patch application')
        self.assertTrue(original_copy.is_dir())
        self.assertEqual(engine.BetaUpdater(case.parent).apply(case.fixture.directory,now=NOW)['status'],'already-current')

    def test_rollback_with_later_edits_preserves_copy_and_trust_highwater(self):
        case=self.case;self.apply()
        protected={key:case.updater.state()[key] for key in ('sequence','trusted_root','metadata','last_seen_time','reserved_archive_sha256')}
        (case.root/'projects/later.txt').write_bytes(b'later synthetic work')
        edited=engine.snapshot(case.root)
        with self.assertRaisesRegex(engine.UpdateError,'Later edits'):
            case.updater.rollback()
        self.assertEqual(engine.snapshot(case.root),edited)
        result=case.updater.rollback(retain_later_edits=True)
        self.assertEqual(result['version'],ALPHA)
        self.assertEqual(engine.snapshot(case.root),case.original)
        self.assertEqual(engine.snapshot(case.parent/result['retained_copy']),edited)
        self.assertEqual({key:case.updater.state()[key] for key in protected},protected)
        # An older clock cannot reset trust after application rollback.
        with self.assertRaisesRegex(engine.UpdateError,'Clock moved backwards'):
            case.updater.apply(case.fixture.directory,now=NOW-timedelta(seconds=1))
        self.assertEqual(self.apply()['version'],BETA)
        self.assert_private_state(case)

    def test_all_durable_fault_points_preserve_a_coherent_copy_and_retry(self):
        points=('before_trust','after_trust','after_reserved','before_copy','after_copied',
                'before_migration','after_migrated','after_ready','before_exchange','after_exchange',
                'after_switched','before_complete','after_complete')
        resumable={'after_ready','before_exchange','after_exchange','after_switched','before_complete','after_complete'}
        for point in points:
            with self.subTest(point=point):
                case=self.make_fixture()
                def fault(actual):
                    if actual==point:raise InjectedFailure(point)
                interrupted=engine.BetaUpdater(case.parent,fault=fault)
                with self.assertRaises(InjectedFailure):
                    interrupted.apply(case.fixture.directory,now=NOW)
                case.updater=engine.BetaUpdater(case.parent)
                if point=='before_trust':
                    self.assertEqual(case.updater.state(),case.initial_state)
                else:
                    self.assertEqual(case.updater.state()['sequence'],1)
                if point in resumable:
                    case.updater.resume()
                elif case.updater.transaction():
                    self.assertEqual(engine.snapshot(case.root),case.original)
                    with self.assertRaisesRegex(engine.UpdateError,'Partial stage'):
                        case.updater.resume()
                    case.updater.abandon()
                    self.apply(case)
                else:
                    self.assertEqual(engine.snapshot(case.root),case.original)
                    self.apply(case)
                self.assertEqual(case.updater.state()['active']['version'],BETA)
                self.assertIsNone(case.updater.transaction())
                self.assert_private_state(case)
                self.assertEqual(self.apply(case)['status'],'already-current')

    def test_tampered_target_and_wrong_baseline_reject_before_trust_or_copy(self):
        case=self.case
        before=engine.snapshot(case.parent)
        target=case.fixture.target_path(case.fixture.descriptor['archive'])
        raw=target.read_bytes();target.write_bytes(raw+b'tampered')
        with self.assertRaises(TrustError):self.apply()
        self.assertEqual(engine.snapshot(case.parent),before)
        target.write_bytes(raw)
        case.fixture.publish(files={'README.md':b'beta application'},from_inventory_sha256='d'*64)
        with self.assertRaisesRegex(engine.UpdateError,'exact installed baseline'):self.apply()
        self.assertEqual(engine.snapshot(case.parent),before)

    def test_parent_state_and_application_locks_block_before_modification(self):
        case=self.case
        before=engine.snapshot(case.parent)
        for path in (case.parent,case.updater.state_dir,case.root/'.setup.lock'):
            with self.subTest(path=path.name):
                fd=os.open(path,os.O_RDONLY)
                try:
                    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    with self.assertRaises(engine.UpdateError):self.apply()
                finally:os.close(fd)
                self.assertEqual(engine.snapshot(case.parent),before)

    def test_insufficient_space_does_not_reserve_release(self):
        case=self.case;before=engine.snapshot(case.parent)
        with mock.patch.object(engine.shutil,'disk_usage',return_value=shutil._ntuple_diskusage(1,1,0)):
            with self.assertRaisesRegex(engine.UpdateError,'Insufficient space'):self.apply()
        self.assertEqual(engine.snapshot(case.parent),before)

    def test_enospc_partial_copy_is_retained_abandoned_and_retryable(self):
        case=self.case
        def partial(source,destination,*args,**kwargs):
            destination.mkdir()
            (destination/'partial').write_bytes(b'synthetic partial copy')
            raise OSError(errno.ENOSPC,'synthetic disk full')
        with mock.patch.object(engine,'copy_installation',side_effect=partial):
            with self.assertRaises(OSError) as error:self.apply()
        self.assertEqual(error.exception.errno,errno.ENOSPC)
        self.assertEqual(engine.snapshot(case.root),case.original)
        self.assertEqual(case.updater.state()['sequence'],1)
        result=case.updater.abandon()
        self.assertEqual((case.parent/result['retained_stage']/'partial').read_bytes(),b'synthetic partial copy')
        self.assertEqual(self.apply()['version'],BETA)
        self.assert_private_state(case)

    def test_source_directory_replaced_by_external_link_is_never_read_or_copied(self):
        case=self.case
        external=case.parent.parent/'external'
        external.mkdir()
        sentinel=external/'external-sentinel.txt'
        sentinel.write_bytes(b'outside data must remain unread')
        sentinel_identity=(sentinel.stat().st_dev,sentinel.stat().st_ino)
        original_read=os.read
        reads=[]
        def watch_read(fd,size):
            info=os.fstat(fd)
            if (info.st_dev,info.st_ino)==sentinel_identity:
                reads.append(fd)
            return original_read(fd,size)
        def replace(point):
            if point=='before_copy':
                (case.root/'knowledge').rename(case.parent.parent/'retained-knowledge')
                (case.root/'knowledge').symlink_to(external,target_is_directory=True)
        updater=engine.BetaUpdater(case.parent,fault=replace)
        with mock.patch.object(engine.os,'read',side_effect=watch_read):
            with self.assertRaisesRegex(engine.UpdateError,'Linked or special'):
                updater.apply(case.fixture.directory,now=NOW)
        self.assertEqual(reads,[])
        stage=case.parent/updater.transaction()['stage']
        self.assertFalse((stage/'knowledge').exists())
        self.assertFalse(any(path.name==sentinel.name for path in stage.rglob('*')))
        self.assertEqual(updater.state()['active']['version'],ALPHA)
        self.assertEqual((case.root/'README.md').read_bytes(),b'alpha application')

    def test_rollback_faults_resume_without_lowering_trust(self):
        for point in ('after_ready','before_exchange','after_exchange','after_switched','before_complete','after_complete'):
            with self.subTest(point=point):
                case=self.make_fixture();self.apply(case)
                protected={key:case.updater.state()[key] for key in ('sequence','trusted_root','metadata','last_seen_time')}
                def fault(actual):
                    if actual==point:raise InjectedFailure(point)
                interrupted=engine.BetaUpdater(case.parent,fault=fault)
                with self.assertRaises(InjectedFailure):interrupted.rollback()
                case.updater=engine.BetaUpdater(case.parent)
                self.assertEqual(case.updater.resume()['version'],ALPHA)
                self.assertEqual(engine.snapshot(case.root),case.original)
                self.assertEqual({key:case.updater.state()[key] for key in protected},protected)
                self.assertIsNone(case.updater.transaction())

    def test_same_bytes_replacement_identity_is_rejected_at_each_commit_boundary(self):
        for point in ('before_exchange','after_exchange','before_complete'):
            for selected in ('kit','stage'):
                with self.subTest(point=point,selected=selected):
                    case=self.make_fixture()
                    moved=case.parent/'moved-during-update'
                    observed={}
                    def replace(actual):
                        if actual==point:
                            path=case.root if selected=='kit' else case.parent/case.updater.transaction()['stage']
                            observed['path']=path
                            observed['snapshot']=engine.snapshot(path)
                            path.rename(moved)
                            shutil.copytree(moved,path)
                    updater=engine.BetaUpdater(case.parent,fault=replace)
                    with mock.patch.object(engine,'exchange',wraps=engine.exchange) as exchange:
                        with self.assertRaisesRegex(engine.UpdateError,'identity|changed'):
                            updater.apply(case.fixture.directory,now=NOW)
                        self.assertEqual(exchange.call_count,0 if point=='before_exchange' else 1)
                    self.assertEqual(engine.snapshot(moved),observed['snapshot'])
                    self.assertEqual(engine.snapshot(observed['path']),observed['snapshot'])
                    self.assertEqual(case.updater.state()['active']['version'],ALPHA)
                    self.assertIsNotNone(case.updater.transaction())

    def test_signed_release_cannot_claim_workspace_data(self):
        case=self.case;before=engine.snapshot(case.parent)
        case.fixture.publish(files={'knowledge/note.txt':b'publisher cannot replace user source'},
            from_inventory_sha256=engine.inventory_digest(case.inventory))
        with self.assertRaisesRegex(engine.UpdateError,'workspace-owned'):self.apply()
        self.assertEqual(engine.snapshot(case.parent),before)

    def test_conflicting_release_sequence_is_rejected_after_application_rollback(self):
        case=self.case;self.apply();case.updater.rollback()
        protected=case.updater.state()
        case.fixture.publish(files={'README.md':b'different authorized candidate'},metadata_version=2,sequence=1,
            from_inventory_sha256=engine.inventory_digest(case.inventory))
        with self.assertRaisesRegex(engine.UpdateError,'sequence rollback or conflicting'):self.apply()
        self.assertEqual(case.updater.state(),protected)
        self.assertEqual(engine.snapshot(case.root),case.original)

    def test_same_sequence_changed_descriptor_rejects_but_exact_release_can_retry(self):
        from tuf.api.metadata import TargetFile
        case=self.case
        self.apply();case.updater.rollback()
        before=engine.snapshot(case.parent)
        original_descriptor=case.fixture.target_bytes['release.json']
        original_archive=case.fixture.target_bytes[case.fixture.descriptor['archive']]
        changed=json.loads(original_descriptor)
        changed['acceptance_review_id']='d'*64
        raw=json.dumps(changed,sort_keys=True).encode()
        case.fixture.target_bytes['release.json']=raw
        targets=case.fixture.metadata['targets'].signed
        targets.targets['release.json']=TargetFile.from_data('release.json',raw)
        targets.version=2
        case.fixture.republish(metadata_version=2)
        self.assertEqual(case.fixture.target_bytes[case.fixture.descriptor['archive']],original_archive)
        with self.assertRaisesRegex(engine.UpdateError,'sequence rollback or conflicting'):
            self.apply()
        self.assertEqual(engine.snapshot(case.parent),before)
        case.fixture.target_bytes['release.json']=original_descriptor
        targets.targets['release.json']=TargetFile.from_data('release.json',original_descriptor)
        targets.version=3
        case.fixture.republish(metadata_version=3)
        self.assertEqual(self.apply()['version'],BETA)
        self.assert_private_state(case)

    def test_exchange_completed_then_oserror_resumes_without_second_exchange(self):
        case=self.case
        original_exchange=engine.exchange
        def completed(left,right):
            original_exchange(left,right)
            raise OSError(errno.EIO,'synthetic response lost after exchange')
        with mock.patch.object(engine,'exchange',side_effect=completed):
            with self.assertRaises(OSError):self.apply()
        self.assertEqual((case.root/'README.md').read_bytes(),b'beta application')
        with mock.patch.object(engine,'exchange',side_effect=AssertionError('Must not exchange twice')):
            self.assertEqual(case.updater.resume()['version'],BETA)
        self.assert_private_state(case)

    def test_future_private_schema_rejects_before_trust_state_changes(self):
        case=self.case
        with closing(sqlite3.connect(case.root/'runtime/ui/state.sqlite')) as con,con:
            con.execute('PRAGMA user_version=99')
        before=engine.snapshot(case.parent)
        with self.assertRaisesRegex(ValueError,'unsupported version'):self.apply()
        self.assertEqual(engine.snapshot(case.parent),before)

    def test_new_application_file_does_not_overwrite_unlisted_user_file(self):
        case=self.case
        user=case.root/'scripts/local.py';user.parent.mkdir();user.write_bytes(b'synthetic user script')
        original=engine.snapshot(case.root)
        case.fixture.publish(files={'README.md':b'beta application','scripts/local.py':b'candidate script'},
            from_inventory_sha256=engine.inventory_digest(case.inventory))
        with self.assertRaisesRegex(engine.UpdateError,'conflicts with retained user data'):self.apply()
        self.assertEqual(engine.snapshot(case.root),original)
        self.assertEqual(user.read_bytes(),b'synthetic user script')
        self.assertEqual(case.updater.state()['active']['version'],ALPHA)

    def test_signed_archive_inventory_file_mismatch_cannot_reach_exchange(self):
        from tuf.api.metadata import TargetFile
        case=self.case
        archive,_=case.fixture.archive({'README.md':b'contents not described by inventory'})
        archive_path=case.fixture.descriptor['archive']
        inventory_path=case.fixture.descriptor['inventory']
        inventory=json.loads(case.fixture.target_bytes[inventory_path])
        inventory['archive'].update(bytes=len(archive),sha256=hashlib.sha256(archive).hexdigest())
        replacements={archive_path:archive,inventory_path:json.dumps(inventory).encode()}
        case.fixture.target_bytes.update(replacements)
        for path,raw in replacements.items():
            case.fixture.metadata['targets'].signed.targets[path]=TargetFile.from_data(path,raw)
        case.fixture.republish()
        with mock.patch.object(engine,'exchange',side_effect=AssertionError('Unsafe exchange')):
            with self.assertRaisesRegex(engine.UpdateError,'Archive entry'):self.apply()
        self.assertEqual(engine.snapshot(case.root),case.original)
        self.assertEqual(case.updater.state()['active']['version'],ALPHA)

    def test_retained_application_lock_blocks_rollback_and_allows_later_resume(self):
        case=self.case;self.apply()
        previous=case.parent/case.updater.state()['previous']['path']
        current_bytes,previous_bytes=engine.snapshot(case.root),engine.snapshot(previous)
        fd=os.open(previous/'.setup.lock',os.O_RDONLY)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with self.assertRaisesRegex(engine.UpdateError,'retained app'):
                case.updater.rollback()
        finally:os.close(fd)
        self.assertEqual(engine.snapshot(case.root),current_bytes)
        self.assertEqual(engine.snapshot(previous),previous_bytes)
        self.assertEqual(case.updater.resume()['version'],ALPHA)
        self.assertEqual(engine.snapshot(case.root),case.original)

    def test_enospc_atomic_trust_publication_keeps_prior_state_and_no_stages(self):
        case=self.case
        before=engine.snapshot(case.parent)
        replace=engine.os.replace
        def full_state(source,destination,*args,**kwargs):
            if Path(destination)==case.updater.state_dir/'state.json':
                raise OSError(errno.ENOSPC,'synthetic state disk full')
            return replace(source,destination,*args,**kwargs)
        with mock.patch.object(engine.os,'replace',side_effect=full_state):
            with self.assertRaises(OSError) as error:self.apply()
        self.assertEqual(error.exception.errno,errno.ENOSPC)
        self.assertEqual(engine.snapshot(case.parent),before)
        self.assertEqual(case.updater.state(),case.initial_state)
        self.assertIsNone(case.updater.transaction())
        self.assertEqual(self.apply()['version'],BETA)

    def test_missing_or_changed_retained_copy_blocks_rollback_without_changes(self):
        case=self.case;self.apply()
        previous=case.parent/case.updater.state()['previous']['path']
        (previous/'README.md').write_bytes(b'corrupt old fixture')
        before=engine.snapshot(case.parent)
        with self.assertRaisesRegex(engine.UpdateError,'missing or corrupt'):
            case.updater.rollback()
        self.assertEqual(engine.snapshot(case.parent),before)


class AtomicStateTests(unittest.TestCase):
    def test_oversized_state_preserves_existing_bytes_and_creates_no_new_or_temporary_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent=Path(temporary)
            existing=parent/'state.json'
            original=b'{"prior":true}'
            existing.write_bytes(original)
            with mock.patch.object(engine,'MAX_STATE',64):
                for destination in (existing,parent/'absent.json'):
                    with self.subTest(destination=destination.name), self.assertRaises(engine.UpdateError):
                        engine.atomic_json(destination,{'payload':'x'*128})
                    self.assertEqual(existing.read_bytes(),original)
                    self.assertEqual(list(parent.iterdir()),[existing])


if __name__=='__main__':unittest.main()
