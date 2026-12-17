"""Bounded, staged-only migrations; release qualification is recorded separately."""
from contextlib import closing
from functools import wraps
import hashlib
import json
import os
import re
from pathlib import Path
import sqlite3
import uuid

from scripts import recovery
from scripts.storage import identity_token, path_identity
from .sqlite_snapshot import readonly_snapshot
from .ui_memory import UIMemory

MATRIX = Path(__file__).resolve().parents[2] / 'config/update-migrations.json'
UI = 'runtime/ui/state.sqlite'
CATALOG = 'index/catalog.sqlite'


class MigrationError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def _safe_boundary(function):
    @wraps(function)
    def call(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except MigrationError:
            raise
        except (OSError, ValueError, RuntimeError, sqlite3.Error, KeyError, TypeError):
            raise MigrationError('inspection_or_migration_failed',
                                 'Workspace inspection or staged migration stopped safely. Keep the original installation and resolve pending or unsupported state before retrying.') from None
    return call


def _require(condition, code, message):
    if not condition:
        raise MigrationError(code, message)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def _matrix():
    value = json.loads(MATRIX.read_text())
    _require(value.get('schema_version') == 1, 'matrix_version', 'Unsupported migration matrix.')
    return value


def _transition(matrix, before, after):
    if before in matrix['unsupported_routes']:
        raise MigrationError('unsupported_transition', matrix['unsupported_routes'][before])
    match = next((row for row in matrix['transitions'] if row['from'] == before and row['to'] == after), None)
    _require(match is not None, 'unsupported_transition', 'This application transition is not supported. Keep the original installation.')
    return match


def _root(path):
    path = Path(os.path.abspath(path))
    _require(path.resolve() == path and path.is_dir(), 'unsafe_workspace', 'Choose a real, stopped workspace directory.')
    return path


def _identity(root):
    return identity_token(path_identity(root))


def _json(fd, relative, limit=16 * 1024 * 1024):
    with recovery._open_file(fd, relative) as source:
        before = os.fstat(source)
        _require(before.st_size <= limit, 'record_limit', 'A workspace record exceeds the migration inspection limit.')
        with os.fdopen(os.dup(source), 'r') as stream:
            value = json.load(stream)
        _require(recovery._fingerprint(before) == recovery._fingerprint(os.fstat(source)),
                 'workspace_changed', 'Workspace data changed during inspection.')
        return value


def _version(value, field, allowed):
    _require(isinstance(value, dict) and type(value.get(field)) is int and value[field] in allowed,
             'unsupported_schema', 'A workspace record uses an unsupported schema. Keep the original installation.')


def _hash_files(root, fd):
    selected = sorted(recovery.selected_files(root, scope='workspace'))
    entries, fingerprints = {}, {}
    for relative in selected:
        with recovery._open_file(fd, relative) as source:
            before = os.fstat(source)
            _require(str(relative) != UI or before.st_nlink == 1,
                     'linked_database', 'UI state must not share an inode with another file.')
            with os.fdopen(os.dup(source), 'rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            _require(recovery._fingerprint(before) == recovery._fingerprint(os.fstat(source)),
                     'workspace_changed', 'Workspace data changed during inspection.')
            entries[relative.as_posix()] = {'size': before.st_size, 'sha256': digest}
            fingerprints[relative] = recovery._fingerprint(before)
    return entries, fingerprints


def _quote(name):
    return '"' + name.replace('"', '""') + '"'


def _sql_signature(sql):
    """Ignore formatting outside quoted tokens, retaining constraints and literals."""
    if sql is None:
        return None
    tokens = re.findall(r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`(?:``|[^`])*`|\[[^\]]*\]|[A-Za-z_][A-Za-z_0-9]*|[^\s]", sql)
    return ' '.join(token if token[0] in "'\"`[" else token.lower() for token in tokens)


def _schema_objects(connection):
    return {name: {'type': kind, 'table': table, 'sql': _sql_signature(sql)}
            for kind, name, table, sql in connection.execute(
                "SELECT type,name,tbl_name,sql FROM sqlite_master WHERE type IN ('index','trigger')")}


def _logical_table(connection, name):
    columns = [row[1] for row in connection.execute('PRAGMA table_info(' + _quote(name) + ')')]
    order = ','.join(_quote(column) for column in columns)
    digest, count = hashlib.sha256(), 0
    for row in connection.execute('SELECT * FROM ' + _quote(name) + ' ORDER BY ' + order):
        encoded = [({'blob_hex': value.hex()} if isinstance(value, bytes) else value) for value in row]
        digest.update(json.dumps(encoded, ensure_ascii=True, separators=(',', ':'), allow_nan=False).encode())
        digest.update(b'\n')
        count += 1
    return {'rows': count, 'sha256': digest.hexdigest()}


def _database(fd, relative, matrix, transition):
    ui = relative == UI
    with recovery._open_file(fd, relative) as source:
        info = os.fstat(source)
        _require(0 < info.st_size <= matrix['database_read_limit_bytes'], 'database_limit',
                 'Migration inspection supports closed databases up to 64 MiB; keep this installation unchanged.')
        with readonly_snapshot(source) as connection:
            _require(connection.execute('PRAGMA quick_check').fetchall() == [('ok',)],
                     'invalid_database', 'A workspace database failed its integrity check.')
            version = connection.execute('PRAGMA user_version').fetchone()[0]
            allowed = transition['ui_versions'] if ui else matrix['catalog_user_versions']
            _require(version in allowed, 'unsupported_schema', 'A workspace database uses an unsupported version.')
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND substr(name,1,7) != 'sqlite_'")}
            definitions = matrix['ui_tables' if ui else 'catalog_tables']
            required = set(matrix['ui_required_tables']) if ui else {'files', 'files_fts', 'chunks'}
            _require(required <= tables and tables <= definitions.keys(), 'unsupported_schema',
                     'Workspace database tables do not match a supported schema.')
            _require(not connection.execute("SELECT 1 FROM sqlite_master WHERE type='view'").fetchone(),
                     'unsupported_schema', 'Workspace database views are not supported by this migration.')
            expected_objects = {name: value for name, value in matrix['ui_schema_objects' if ui else 'catalog_schema_objects'].items()
                                if value['table'] in tables}
            _require(_schema_objects(connection) == expected_objects, 'unsupported_schema',
                     'Workspace database indexes or triggers do not match a supported schema.')
            for name in sorted(tables):
                actual = {'columns': [list(row[1:]) for row in connection.execute('PRAGMA table_info(' + _quote(name) + ')')],
                          'foreign_keys': [list(row) for row in connection.execute('PRAGMA foreign_key_list(' + _quote(name) + ')')],
                          'sql': _sql_signature(connection.execute('SELECT sql FROM sqlite_master WHERE type=\'table\' AND name=?', (name,)).fetchone()[0])}
                _require(actual == definitions[name], 'unsupported_schema',
                         'Workspace database columns or references do not match a supported schema.')
            if ui:
                _require(connection.execute('SELECT count(*) FROM settings WHERE id=1').fetchone()[0] == 1,
                         'invalid_settings', 'Saved settings are incomplete; keep the original database.')
                if version == 1:
                    _require(set(matrix['ui_target_core_tables']) <= tables, 'unsupported_schema', 'Versioned UI state is incomplete.')
                music = {name for name in tables if name.startswith('music_')}
                _require(not music or music == {'music_private', 'music_playlists', 'music_favorites', 'music_history'},
                         'unsupported_schema', 'Private Music state is incomplete.')
                if music:
                    rows = connection.execute('SELECT schema_version FROM music_private WHERE id=1').fetchall()
                    _require(rows == [(1,)], 'unsupported_schema', 'Private Music state needs a different application version.')
            else:
                if 'library_meta' in tables:
                    rows = dict(connection.execute('SELECT key,value FROM library_meta'))
                    _require(rows.get('schema_version') in matrix['library_projection_versions']
                             and rows.get('receipt_evidence_version', '1') == '1',
                             'unsupported_schema', 'The installed-pack index needs a different application version.')
                if 'music_schema' in tables:
                    version_rows = connection.execute('SELECT MAX(version) FROM music_schema').fetchone()
                    _require(version_rows[0] in matrix['music_catalog_versions'], 'unsupported_schema',
                             'The Music catalog needs a different application version.')
            logical = {name: _logical_table(connection, name) for name in sorted(tables)}
            return {'user_version': version, 'tables': logical}


def _inspect_data(root, matrix, transition):
    identity = _identity(root)
    fd = recovery._open_directory(root)
    try:
        files, fingerprints = _hash_files(root, fd)
        if 'kit.json' in files:
            kit = _json(fd, 'kit.json')
            for field in ('format_version', 'min_reader_version', 'min_writer_version'):
                _version(kit, field, [1])
            _require(kit.get('state') == 'ready', 'workspace_incomplete', 'Complete workspace setup before updating.')
        if 'setup-state.json' in files:
            _version(_json(fd, 'setup-state.json'), 'version', [1])
        if 'config/library-packs.json' in files:
            from .content_catalog import migrate_catalog
            catalog = _json(fd, 'config/library-packs.json', 8 * 1024 * 1024)
            _version(catalog, 'schema_version', [1, 2, 3])
            migrate_catalog(catalog)  # Pure validation/conversion in memory only.
        for relative in files:
            field = None
            if relative == 'runtime/content/registry.json':
                field = 'schema_version'
            elif relative.startswith('runtime/content/receipts/') and relative.endswith('/receipt.json'):
                field = 'receipt_schema_version'
            elif relative.startswith('runtime/content/plans/') and relative.endswith('.json'):
                field = 'plan_schema_version'
            elif relative in ('metadata/product/identities.json', 'metadata/product/identities.previous.json'):
                field = 'schema_version'
            if field:
                _version(_json(fd, relative), field, [1])
        databases = {relative: _database(fd, relative, matrix, transition)
                     for relative in (UI, CATALOG) if relative in files}
        # Selection and fingerprints are checked after all schema reads. Nothing
        # may change between byte capture and the logical-preservation plan.
        _require(set(recovery.selected_files(root, scope='workspace')) == set(fingerprints)
                 and all(recovery._fingerprint((root / path).lstat()) == before for path, before in fingerprints.items())
                 and _identity(root) == identity,
                 'workspace_changed', 'Workspace data changed during inspection.')
        return {'files': files, 'databases': databases}
    finally:
        os.close(fd)


@_safe_boundary
def inspect_workspace(root, from_version, to_version):
    """Read-only plan. The caller authenticates the application's stated version."""
    matrix = _matrix()
    transition = _transition(matrix, from_version, to_version)
    root = _root(root)
    data = _inspect_data(root, matrix, transition)
    plan = {'schema_version': 1, 'from_version': from_version, 'to_version': to_version,
            'layout_version': 1, 'qualification': matrix['qualification'],
            'source_root': str(root), 'source_identity': _identity(root),
            'source_parent_identity': _identity(root.parent), 'matrix_sha256': _digest(matrix),
            'data': data}
    plan['plan_id'] = _digest(plan)
    return plan


def _verify_preserved(before, after, matrix, *, migrated):
    _require(before['files'].keys() == after['files'].keys(), 'preservation_failed', 'Workspace file selection changed during migration.')
    for path, entry in before['files'].items():
        if path != UI or not migrated:
            _require(entry == after['files'][path], 'preservation_failed', 'Workspace bytes changed outside the approved UI migration.')
    _require(before['databases'].keys() == after['databases'].keys(), 'preservation_failed', 'Workspace database selection changed.')
    for path, database in before['databases'].items():
        current = after['databases'][path]
        for name, table in database['tables'].items():
            _require(current['tables'].get(name) == table, 'preservation_failed',
                     'Existing database rows changed during migration; keep the original installation.')
        added = current['tables'].keys() - database['tables'].keys()
        _require(not added or (path == UI and migrated and added <= set(matrix['ui_target_core_tables'])
                              and all(current['tables'][name]['rows'] == 0 for name in added)),
                 'preservation_failed', 'The migration introduced unexpected data.')


@_safe_boundary
def migrate_workspace(staged_root, plan):
    """Only migrate a sibling stage; never open the source database for writing."""
    matrix = _matrix()
    _require(isinstance(plan, dict) and plan.get('schema_version') == 1
             and plan.get('plan_id') == _digest({k: v for k, v in plan.items() if k != 'plan_id'})
             and plan.get('matrix_sha256') == _digest(matrix),
             'invalid_plan', 'The migration plan changed; inspect the original workspace again.')
    transition = _transition(matrix, plan['from_version'], plan['to_version'])
    source, stage = _root(plan['source_root']), _root(staged_root)
    prefix = '.' + source.name + '.beta-stage-'
    _require(stage.parent == source.parent and stage.name.startswith(prefix)
             and _identity(source) == plan['source_identity']
             and _identity(source.parent) == plan['source_parent_identity']
             and _identity(stage) != plan['source_identity'],
             'not_staging', 'Migration requires the updater-owned sibling staging folder.')
    try:
        uuid.UUID(stage.name[len(prefix):])
    except ValueError:
        raise MigrationError('not_staging', 'Migration requires the updater-owned sibling staging folder.') from None
    _require(_inspect_data(source, matrix, transition) == plan['data'],
             'workspace_changed', 'The original workspace changed after inspection; create a new plan.')
    before = _inspect_data(stage, matrix, transition)
    old_ui = plan['data']['databases'].get(UI)
    migrate = old_ui is not None and old_ui['user_version'] == 0
    already_migrated = migrate and before['databases'].get(UI, {}).get('user_version') == 1
    _verify_preserved(plan['data'], before, matrix, migrated=already_migrated)
    if migrate and not already_migrated:
        # _connect performs only the existing transactionally additive schema
        # change. Do not invoke settings/history APIs: those can run retention.
        with closing(UIMemory(stage)._connect()):
            pass
    after = _inspect_data(stage, matrix, transition)
    if old_ui is not None:
        _require(after['databases'][UI]['user_version'] == transition['target_ui_version'],
                 'migration_failed', 'The staged UI migration did not reach its expected version.')
    _verify_preserved(plan['data'], after, matrix, migrated=migrate)
    _require(_inspect_data(source, matrix, transition) == plan['data'],
             'workspace_changed', 'The original workspace changed during staging; keep both copies.')
    preserved = {path: value for path, value in after['files'].items() if path != UI or not migrate}
    return {'schema_version': 1, 'plan_id': plan['plan_id'], 'status': 'verified',
            'from_version': plan['from_version'], 'to_version': plan['to_version'],
            'qualification': matrix['qualification'], 'source_unchanged': True,
            'file_count': len(after['files']), 'preserved_files_digest': _digest(preserved),
            'logical_databases': after['databases'], 'already_migrated': already_migrated}
