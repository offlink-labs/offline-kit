"""Synthetic prior-state migration checks; no released archive is qualified."""
from contextlib import closing, redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from src.offline_kit import update_migrations as migration
from src.offline_kit.ui_memory import UIMemory
from src.offline_kit.music_personal import MusicPersonal
from src.offline_kit.music import MusicLibrary

ALPHA = 'v0.1.0-alpha.5'
BETA = 'v0.1.0-beta.1'
PATCH = 'v0.1.0-beta.2'


class UpdateMigrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / 'Kit'
        self.root.mkdir()
        self.stage = self.base / ('.Kit.beta-stage-' + uuid4().hex)
        for relative, data in {
            'knowledge/guide.txt': b'The synthetic recovery phrase is nebularcustard.',
            'models/fixture.gguf': b'synthetic inert model',
            'config/ai.json': b'{"default_model":"synthetic-model"}',
            'runtime/google-client.json': b'{"client_secret":"SYNTHETIC_CREDENTIAL"}',
            'runtime/ui/conversations/expired/copy.txt': b'synthetic owned attachment',
            'metadata/product/identities.json': b'{"schema_version":1,"libraries":[]}',
        }.items():
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        memory = UIMemory(self.root)
        with closing(memory._connect()) as con, con:
            con.execute('UPDATE settings SET display_name=?,retention_days=1', ('Synthetic preference',))
            for cid, expiry, deleted in (('expired', '2000-01-01T00:00:00+00:00', 0),
                                         ('active', '9999-01-01T00:00:00+00:00', 0),
                                         ('tombstone', '2000-01-01T00:00:00+00:00', 1)):
                con.execute('INSERT INTO conversations VALUES(?,?,?,?,?,?,?)',
                            (cid, cid, 'synthetic-model', '1999-01-01T00:00:00+00:00',
                             '1999-01-01T00:00:00+00:00', expiry, deleted))
                con.execute('INSERT INTO messages VALUES(?,?,?,?,?,?,?)',
                            (cid + '-message', cid, 'user', 'SYNTHETIC_PROMPT', '[]',
                             'synthetic-model', '1999-01-01T00:00:00+00:00'))
            con.execute('INSERT INTO conversations VALUES(?,?,?,?,?,?,?)',
                        ('previously-deleted', 'removed', 'synthetic-model', '1999-01-01T00:00:00+00:00',
                         '1999-01-01T00:00:00+00:00', '9999-01-01T00:00:00+00:00', 0))
            con.execute('DELETE FROM conversations WHERE id=?', ('previously-deleted',))
            con.execute('INSERT INTO pending_deletions VALUES(?)', ('tombstone',))
            con.execute('INSERT INTO runtime_preferences VALUES(?,?)', ('selected_model', 'synthetic-model'))
            con.execute('INSERT INTO recent_activity VALUES(?,?,?,?)',
                        ('old-recent', 1, 'open', '1999-01-01T00:00:00+00:00'))
        with MusicPersonal(memory, None).transaction() as con:
            con.execute('INSERT INTO music_playlists VALUES(?,?,?,?,?)', ('playlist', 'Saved playlist', 1, '[]', 0))
            con.execute('INSERT INTO music_favorites VALUES(?)', ('favorite',))
            con.execute('INSERT INTO music_history VALUES(?,?,?)', ('old-listen', 'favorite', '1999-01-01T00:00:00+00:00'))
        with closing(sqlite3.connect(memory.db)) as con, con:
            # An explicitly synthetic legacy shape: preserve old records and add
            # only missing, empty tables through the existing UI migration.
            con.execute('DROP TABLE saved_translations')
            con.execute('DROP TABLE message_evidence_records')
            con.execute('PRAGMA user_version=0')
        spec = importlib.util.spec_from_file_location('migration_fixture_index',
            Path(__file__).resolve().parents[1] / 'scripts/index.py')
        self.index = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.index)
        self.index.ROOT, self.index.DB = self.root, self.root / migration.CATALOG
        with redirect_stdout(io.StringIO()):
            self.assertFalse(self.index.scan())
        with closing(sqlite3.connect(self.index.DB)) as con, con:
            MusicLibrary.migrate(con)

    @staticmethod
    def files(root):
        return {path.relative_to(root).as_posix(): path.read_bytes()
                for path in root.rglob('*') if path.is_file()}

    def plan(self):
        return migration.inspect_workspace(self.root, ALPHA, BETA)

    def clone(self):
        shutil.copytree(self.root, self.stage)

    def test_inspection_is_readonly_and_additive_migration_preserves_expired_deleted_and_music(self):
        original = self.files(self.root)
        with patch('socket.socket', side_effect=AssertionError('No network')):
            plan = self.plan()
            self.assertEqual(self.files(self.root), original)
            self.clone()
            with patch.object(UIMemory, '_cleanup', side_effect=AssertionError('No retention during update')):
                report = migration.migrate_workspace(self.stage, plan)
            self.assertEqual(report['status'], 'verified')
            self.assertEqual(self.files(self.root), original)
            for relative, content in original.items():
                if relative != migration.UI:
                    self.assertEqual((self.stage / relative).read_bytes(), content, relative)
            with closing(sqlite3.connect(self.stage / migration.UI)) as con, con:
                self.assertEqual(con.execute('PRAGMA user_version').fetchone()[0], 1)
                self.assertEqual(con.execute('SELECT display_name FROM settings').fetchone()[0], 'Synthetic preference')
                self.assertEqual(con.execute('SELECT count(*) FROM conversations').fetchone()[0], 3)
                self.assertEqual(con.execute('SELECT count(*) FROM messages').fetchone()[0], 3)
                self.assertEqual(con.execute('SELECT expires_at,deleted FROM conversations WHERE id="tombstone"').fetchone(),
                                 ('2000-01-01T00:00:00+00:00', 1))
                self.assertEqual(con.execute('SELECT conversation_id FROM pending_deletions').fetchone()[0], 'tombstone')
                self.assertEqual(con.execute('SELECT count(*) FROM conversations WHERE id="previously-deleted"').fetchone()[0], 0)
                self.assertEqual(con.execute('SELECT count(*) FROM saved_translations').fetchone()[0], 0)
                self.assertEqual(con.execute('SELECT count(*) FROM music_history').fetchone()[0], 1)
                self.assertEqual(con.execute('SELECT name FROM music_playlists').fetchone()[0], 'Saved playlist')
                self.assertEqual(con.execute('SELECT track_id FROM music_favorites').fetchone()[0], 'favorite')
            self.index.ROOT, self.index.DB = self.stage, self.stage / migration.CATALOG
            result = io.StringIO()
            with redirect_stdout(result):
                self.assertEqual(self.index.search('nebularcustard', json_output=True), 0)
            self.assertEqual(json.loads(result.getvalue())[0]['path'], 'knowledge/guide.txt')
            for private in ('SYNTHETIC_PROMPT', 'SYNTHETIC_CREDENTIAL', 'Synthetic preference'):
                self.assertNotIn(private, json.dumps(report))

    def test_repeat_migration_does_not_rewrite_staged_database(self):
        plan = self.plan()
        self.clone()
        migration.migrate_workspace(self.stage, plan)
        migrated = self.files(self.stage)
        for _ in range(2):
            with patch.object(UIMemory, '_connect', side_effect=AssertionError('Repeat must not write')):
                report = migration.migrate_workspace(self.stage, plan)
            self.assertTrue(report['already_migrated'])
            self.assertEqual(self.files(self.stage), migrated)

    def test_beta_patch_preserves_all_workspace_bytes(self):
        plan = self.plan()
        self.clone()
        migration.migrate_workspace(self.stage, plan)
        patch_plan = migration.inspect_workspace(self.stage, BETA, PATCH)
        patch_stage = self.base / ('.' + self.stage.name + '.beta-stage-' + uuid4().hex)
        shutil.copytree(self.stage, patch_stage)
        before = self.files(patch_stage)
        with patch.object(UIMemory, '_connect', side_effect=AssertionError('No patch migration writes')):
            report = migration.migrate_workspace(patch_stage, patch_plan)
        self.assertEqual(report['status'], 'verified')
        self.assertEqual(self.files(patch_stage), before)

    def test_direct_alpha4_unknown_or_downgrade_transitions_reject_before_write(self):
        original = self.files(self.root)
        for before, after in (('v0.1.0-alpha.4', BETA), ('unknown', BETA), (BETA, ALPHA), (ALPHA, 'v9.0.0')):
            with self.subTest(before=before, after=after):
                with self.assertRaises(migration.MigrationError) as raised:
                    migration.inspect_workspace(self.root, before, after)
                self.assertEqual(raised.exception.code, 'unsupported_transition')
                self.assertEqual(self.files(self.root), original)

    def test_live_root_unrelated_stage_and_hardlinked_database_reject(self):
        plan = self.plan()
        with self.assertRaises(migration.MigrationError):
            migration.migrate_workspace(self.root, plan)
        unrelated = self.base / 'unrelated-live-copy'
        shutil.copytree(self.root, unrelated)
        with self.assertRaises(migration.MigrationError):
            migration.migrate_workspace(unrelated, plan)
        self.clone()
        (self.stage / migration.UI).unlink()
        os.link(self.root / migration.UI, self.stage / migration.UI)
        original = self.files(self.root)
        with self.assertRaises(migration.MigrationError) as raised:
            migration.migrate_workspace(self.stage, plan)
        self.assertEqual(raised.exception.code, 'linked_database')
        self.assertEqual(self.files(self.root), original)

    def test_tampered_plan_source_or_staged_data_reject_before_migration(self):
        plan = self.plan()
        self.clone()
        with patch.object(UIMemory, '_connect', side_effect=AssertionError('Must not migrate')):
            with self.assertRaises(migration.MigrationError):
                migration.migrate_workspace(self.stage, {**plan, 'to_version': PATCH})
            (self.stage / 'models/fixture.gguf').write_bytes(b'changed stage model')
            with self.assertRaises(migration.MigrationError) as raised:
                migration.migrate_workspace(self.stage, plan)
            self.assertEqual(raised.exception.code, 'preservation_failed')
            (self.root / 'config/ai.json').write_bytes(b'{"later":"edit"}')
            with self.assertRaises(migration.MigrationError) as raised:
                migration.migrate_workspace(self.stage, plan)
            self.assertEqual(raised.exception.code, 'workspace_changed')

    def test_future_database_versions_and_foreign_schema_fail_readonly(self):
        for relative, statement in ((migration.UI, 'PRAGMA user_version=2'),
                                    (migration.CATALOG, 'PRAGMA user_version=1'),
                                    (migration.UI, 'CREATE TABLE future_private(text TEXT)'),
                                    (migration.UI, 'ALTER TABLE settings ADD COLUMN future TEXT'),
                                    (migration.UI, 'UPDATE music_private SET schema_version=2'),
                                    (migration.CATALOG, 'INSERT INTO music_schema VALUES(4)'),
                                    (migration.CATALOG, "UPDATE library_meta SET value='3' WHERE key='schema_version'")):
            with self.subTest(statement=statement):
                database = self.root / relative
                original = database.read_bytes()
                with closing(sqlite3.connect(database)) as con, con:
                    con.execute(statement)
                altered = self.files(self.root)
                with self.assertRaises(migration.MigrationError):
                    self.plan()
                self.assertEqual(self.files(self.root), altered)
                database.write_bytes(original)

    def test_future_workspace_and_record_versions_fail_readonly(self):
        for relative, data in (
                ('kit.json', {'format_version': 2, 'min_reader_version': 1, 'min_writer_version': 1, 'state': 'ready'}),
                ('runtime/content/registry.json', {'schema_version': 2}),
                ('runtime/content/receipts/fixture/receipt.json', {'receipt_schema_version': 2}),
                ('runtime/content/plans/fixture.json', {'plan_schema_version': 2}),
                ('config/library-packs.json', {'schema_version': 4})):
            with self.subTest(relative=relative):
                path = self.root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data))
                original = self.files(self.root)
                with self.assertRaises(migration.MigrationError):
                    self.plan()
                self.assertEqual(self.files(self.root), original)
                path.unlink()

    def test_pending_journal_and_newer_layout_block_before_write(self):
        for relative in (migration.UI + '-wal', '.offline-kit-layout.json'):
            path = self.root / relative
            path.write_bytes(b'pending or unsupported state')
            before = self.files(self.root)
            with self.assertRaises(ValueError):
                self.plan()
            self.assertEqual(self.files(self.root), before)
            path.unlink()

    def test_sql_failure_rolls_back_additive_schema_and_never_changes_live_source(self):
        plan = self.plan()
        self.clone()
        source, stage = self.files(self.root), self.files(self.stage)
        connect = sqlite3.connect
        class FailingMigration(sqlite3.Connection):
            def execute(self, statement, *args, **kwargs):
                if 'CREATE TABLE IF NOT EXISTS recent_activity' in statement:
                    raise sqlite3.OperationalError('synthetic migration failure')
                return super().execute(statement, *args, **kwargs)
        def connection(path, *args, **kwargs):
            if str(path) == str(self.stage / migration.UI):
                kwargs['factory'] = FailingMigration
            return connect(path, *args, **kwargs)
        with patch('src.offline_kit.ui_memory.sqlite3.connect', side_effect=connection):
            with self.assertRaises(migration.MigrationError):
                migration.migrate_workspace(self.stage, plan)
        self.assertEqual(self.files(self.root), source)
        self.assertEqual(self.files(self.stage), stage)
        # Retrying the failed staging migration is safe; the original is still
        # the rollback source, including its unchanged legacy UI header.
        self.assertEqual(migration.migrate_workspace(self.stage, plan)['status'], 'verified')
        self.assertEqual(self.files(self.root), source)

    def test_active_pack_objects_receipts_and_frozen_plan_survive(self):
        from test_content_install import ContentInstallTests
        fixture = ContentInstallTests()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        with redirect_stdout(io.StringIO()):
            installed = fixture.install()
        source = fixture.root.resolve()
        stage = source.parent / ('.' + source.name + '.beta-stage-' + uuid4().hex)
        self.addCleanup(lambda: shutil.rmtree(stage) if stage.exists() else None)
        original = self.files(source)
        with patch('socket.socket', side_effect=AssertionError('No network')):
            plan = migration.inspect_workspace(source, ALPHA, BETA)
            shutil.copytree(source, stage)
            report = migration.migrate_workspace(stage, plan)
            from offline_kit.content_install import InstallStore
            from offline_kit.content_index import snapshot
            from scripts.storage import WorkspaceGuard
            store = InstallStore(stage, WorkspaceGuard(stage, require_mount=False))
            self.assertEqual(store.receipt(installed['receipt_id'])['complete'], True)
            self.assertIn('reference', snapshot(store)['packs'])
        self.assertEqual(report['status'], 'verified')
        self.assertEqual(self.files(source), original)
        self.assertEqual(self.files(stage), original)

    def test_migration_verification_rejects_changed_rows_and_keeps_original_for_rollback(self):
        plan = self.plan()
        self.clone()
        original = self.files(self.root)
        connect = UIMemory._connect
        def corrupt_after_migration(memory):
            connection = connect(memory)
            connection.execute('UPDATE messages SET text=?', ('synthetic migration regression',))
            connection.commit()
            return connection
        with patch.object(UIMemory, '_connect', corrupt_after_migration):
            with self.assertRaises(migration.MigrationError) as raised:
                migration.migrate_workspace(self.stage, plan)
        self.assertEqual(raised.exception.code, 'preservation_failed')
        self.assertEqual(self.files(self.root), original)

    def test_patch_refuses_legacy_ui_schema_before_writing(self):
        original = self.files(self.root)
        with self.assertRaises(migration.MigrationError) as raised:
            migration.inspect_workspace(self.root, BETA, PATCH)
        self.assertEqual(raised.exception.code, 'unsupported_schema')
        self.assertEqual(self.files(self.root), original)

    def test_absent_private_database_is_not_created_by_update(self):
        source = self.base / 'EmptyPrivateState'
        source.mkdir()
        (source / 'knowledge').mkdir()
        (source / 'knowledge/reference.txt').write_text('synthetic source')
        stage = self.base / ('.EmptyPrivateState.beta-stage-' + uuid4().hex)
        plan = migration.inspect_workspace(source, ALPHA, BETA)
        shutil.copytree(source, stage)
        with patch.object(UIMemory, '_connect', side_effect=AssertionError('No empty DB creation')):
            report = migration.migrate_workspace(stage, plan)
        self.assertEqual(report['status'], 'verified')
        self.assertFalse((stage / migration.UI).exists())
        self.assertFalse((source / migration.UI).exists())

    def test_unknown_indexes_trigger_bodies_constraints_and_fts_are_rejected_readonly(self):
        cases = (
            (migration.UI, "CREATE UNIQUE INDEX unexpected_model ON conversations(model) WHERE id NOT IN ('expired','tombstone')"),
            (migration.UI, 'DROP INDEX music_history_time'),
            (migration.UI, 'DROP INDEX music_history_time; CREATE INDEX music_history_time ON music_history(track_id)'),
            (migration.CATALOG, 'DROP TRIGGER file_add; CREATE TRIGGER file_add AFTER INSERT ON files BEGIN SELECT 1; END'),
            (migration.CATALOG, 'DROP TRIGGER file_add'),
            (migration.UI, "PRAGMA writable_schema=ON; UPDATE sqlite_master SET sql=replace(sql,'CHECK(id=1)','CHECK(id>=1)') WHERE name='settings'; PRAGMA writable_schema=OFF"),
            (migration.CATALOG, "PRAGMA writable_schema=ON; UPDATE sqlite_master SET sql=replace(sql,\"content='files'\",\"content='chunks'\") WHERE name='files_fts'; PRAGMA writable_schema=OFF"),
        )
        for relative, statement in cases:
            with self.subTest(statement=statement):
                path = self.root / relative
                backup = path.read_bytes()
                try:
                    with closing(sqlite3.connect(path)) as connection:
                        connection.executescript(statement)
                    before = self.files(self.root)
                    with self.assertRaises(migration.MigrationError) as raised:
                        self.plan()
                    self.assertEqual(raised.exception.code, 'unsupported_schema')
                    self.assertEqual(before, self.files(self.root))
                    self.assertFalse(self.stage.exists())
                finally:
                    path.write_bytes(backup)

    def test_sqlite_like_user_table_is_not_hidden_from_schema_checks(self):
        with closing(sqlite3.connect(self.root / migration.UI)) as connection:
            connection.executescript('CREATE TABLE sqliteXfuture(schema_version INTEGER); INSERT INTO sqliteXfuture VALUES(99)')
        before = self.files(self.root)
        with self.assertRaises(migration.MigrationError) as raised:
            self.plan()
        self.assertEqual(raised.exception.code, 'unsupported_schema')
        self.assertEqual(before, self.files(self.root))

    def test_schema_signatures_preserve_quoted_literals(self):
        self.assertEqual(migration._sql_signature('CREATE  TABLE x (v TEXT)'),
                         migration._sql_signature('create\nTABLE x(v text)'))
        self.assertNotEqual(migration._sql_signature("CHECK(v='a  b')"),
                            migration._sql_signature("CHECK(v='a b')"))
        self.assertNotEqual(migration._sql_signature("CHECK(v='A')"),
                            migration._sql_signature("CHECK(v='a')"))

    def test_current_music_upgrades_match_supported_schema(self):
        path = self.root / migration.CATALOG
        backup = path.read_bytes()
        for version in (1, 2):
            with self.subTest(version=version):
                path.write_bytes(backup)
                with closing(sqlite3.connect(path)) as connection, connection:
                    connection.execute('DELETE FROM music_schema')
                    connection.execute('INSERT INTO music_schema VALUES(?)', (version,))
                    if version == 1:
                        connection.execute('DROP INDEX music_album_order')
                        connection.execute('DROP INDEX music_track_title')
                        connection.execute('DROP TABLE music_artwork')
                        connection.execute('DROP TABLE music_artist_tracks')
                        for column in ('artists', 'album_artist', 'track_number', 'disc_number',
                                       'codec', 'artwork_id', 'embedded_artwork_id', 'added_at',
                                       'probe_revision', 'source_inode'):
                            connection.execute('ALTER TABLE music_tracks DROP COLUMN ' + column)
                    else:
                        connection.execute('ALTER TABLE music_tracks DROP COLUMN source_inode')
                with closing(sqlite3.connect(path)) as connection:
                    MusicLibrary.migrate(connection)
                plan = self.plan()
                self.assertIn('music_tracks', plan['data']['databases'][migration.CATALOG]['tables'])


if __name__ == '__main__':
    unittest.main()
