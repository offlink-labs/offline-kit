"""Shared native/JSON startup decisions on disposable workspace fixtures."""
import contextlib
import errno
import io
import json
from pathlib import Path
import runpy
import socket
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from offline_kit.workspace_setup import SetupError, WorkspaceSetup


class WorkspaceStartupTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.resources = self.base / 'resources'
        self.resources.mkdir()
        self.parent = self.base / 'ssd'
        self.parent.mkdir()
        self.engine = WorkspaceSetup(self.resources, require_mount=False,
            volume_inspector=lambda _: {'filesystem':'apfs', 'external':True,
                'volume_uuid':'FIXTURE', 'mount':str(self.parent)})
        plan = self.engine.dispatch({'action':'inspect', 'path':str(self.parent)})
        self.result = self.engine.dispatch({'action':'create', 'parent':plan['path'],
            'name':'Kit', 'expected_parent_identity':plan['parent_identity']})
        self.workspace = Path(self.result['workspace'])
        self.request = {'action':'start', 'path':str(self.workspace),
            'expected_workspace_identity':self.result['workspace_identity'],
            'expected_kit_id':self.result['kit_id'], 'expected_volume_uuid':'FIXTURE'}

    def snapshot(self):
        return {str(path.relative_to(self.parent)):path.read_bytes()
                for path in self.parent.rglob('*') if path.is_file()}

    def bridge(self, request):
        """Run the real JSON bridge with only packaged-interpreter guards mocked."""
        bundled_python = ROOT.parent / 'python'
        flags = SimpleNamespace(**{name:getattr(sys.flags, name) for name in dir(sys.flags)
            if not name.startswith('_')})
        flags.isolated = 1
        flags.dont_write_bytecode = 1
        output = io.StringIO()
        with mock.patch('offline_kit.workspace_setup.WorkspaceSetup', return_value=self.engine), \
             mock.patch.object(sys, 'flags', flags), \
             mock.patch.object(sys, 'dont_write_bytecode', True), \
             mock.patch.object(sys, 'prefix', str(bundled_python)), \
             mock.patch.object(sys, 'executable', str(bundled_python / 'bin/python3')), \
             mock.patch.object(sys, 'stdin', SimpleNamespace(buffer=io.BytesIO(json.dumps(request).encode()))), \
             mock.patch.object(sys, 'path', list(sys.path)), contextlib.redirect_stdout(output):
            try:
                runpy.run_path(str(ROOT / 'scripts/workspace_setup.py'), run_name='__main__')
            except SystemExit as error:
                self.assertEqual(error.code, 1)
        return json.loads(output.getvalue().splitlines()[-1])

    def assert_rejected(self, request, code):
        before = self.snapshot()
        with self.assertRaises(SetupError) as error:
            self.engine.dispatch(request)
        self.assertEqual(error.exception.code, code)
        reply = self.bridge(request)
        self.assertFalse(reply['ok'])
        self.assertEqual(reply['error'], {'code':code, 'message':str(error.exception)})
        self.assertEqual(self.snapshot(), before)

    def test_ready_start_is_read_only_and_needs_no_network(self):
        before = self.snapshot()
        with mock.patch.object(socket.socket, 'connect', side_effect=AssertionError('Network forbidden')):
            self.assertEqual(self.engine.dispatch(self.request), self.result)
            self.assertEqual(self.bridge(self.request), {'ok':True, 'result':self.result})
        self.assertEqual(self.snapshot(), before)

    def test_saved_identity_and_future_format_fail_identically(self):
        for key, code in [('expected_workspace_identity','drive_changed'),
                          ('expected_volume_uuid','drive_changed'), ('expected_kit_id','kit_changed')]:
            with self.subTest(key=key):
                self.assert_rejected({**self.request, key:'different'}, code)
        metadata = self.workspace / 'kit.json'
        data = json.loads(metadata.read_text())
        data['format_version'] = 99
        metadata.write_text(json.dumps(data))
        self.assert_rejected(self.request, 'incompatible_kit')

    def test_incomplete_start_explains_retry_and_resume_keeps_identity(self):
        metadata = self.workspace / 'kit.json'
        data = json.loads(metadata.read_text())
        data['state'] = 'incomplete'
        metadata.write_text(json.dumps(data))
        self.assert_rejected(self.request, 'setup_incomplete')
        resumed = self.engine.dispatch({**self.request, 'action':'resume'})
        self.assertEqual(resumed['kit_id'], self.result['kit_id'])
        self.assertEqual(self.engine.dispatch(self.request), resumed)

    def test_pending_catalog_work_requires_recovery_not_setup_resume(self):
        (self.workspace / 'index/catalog.sqlite-wal').write_bytes(b'pending fixture')
        self.assert_rejected(self.request, 'catalog_recovery_required')

    def test_runtime_failure_precedes_workspace_access(self):
        self.engine.require_mount = True
        with mock.patch('offline_kit.workspace_setup.verify_packaged_runtime',
                side_effect=SetupError('runtime_unavailable', 'Reinstall the application.')), \
             mock.patch.object(self.engine, '_inspect', side_effect=AssertionError('Workspace accessed')):
            self.assert_rejected(self.request, 'runtime_unavailable')

    def test_native_launcher_uses_preflight_and_keeps_runtime_retry_guidance(self):
        from offline_kit import launcher_server
        import os
        bundled_python = ROOT.parent / 'python'
        flags = SimpleNamespace(isolated=1)
        output = io.StringIO()
        arguments = ['launcher', '--resource-root', str(ROOT), '--workspace', str(self.workspace),
            '--host-state-root', str(self.base / 'host'), '--static-root', str(self.resources),
            '--launcher-mode', '--expected-workspace-identity', self.request['expected_workspace_identity'],
            '--expected-kit-id', self.request['expected_kit_id'], '--expected-volume-uuid', 'FIXTURE']
        before = self.snapshot()
        self.engine.require_mount = True
        with mock.patch.object(sys, 'argv', arguments), mock.patch.object(sys, 'flags', flags), \
             mock.patch.object(sys, 'dont_write_bytecode', True), \
             mock.patch.object(sys, 'prefix', str(bundled_python)), \
             mock.patch.object(sys, 'executable', str(bundled_python / 'bin/python3')), \
             mock.patch.object(launcher_server.os, 'getpgrp', return_value=os.getpid()), \
             mock.patch.object(launcher_server.logging, 'disable'), \
             mock.patch('offline_kit.workspace_setup.WorkspaceSetup', return_value=self.engine), \
             mock.patch('offline_kit.workspace_setup.verify_packaged_runtime',
                 side_effect=SetupError('runtime_unavailable', 'Reinstall the application.')), \
             mock.patch.object(launcher_server, 'RuntimeContext', side_effect=AssertionError('Host state accessed')), \
             contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as error:
            launcher_server.main()
        self.assertEqual(error.exception.code, 1)
        self.assertEqual(json.loads(output.getvalue()), {'event':'error', 'code':'runtime_unavailable',
            'message':'Reinstall the application.'})
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.base / 'host').exists())

    def test_inspection_failures_have_matching_retry_errors(self):
        for failure, code in [(PermissionError(), 'permission_denied'),
                (OSError(errno.EROFS, 'fixture'), 'read_only_drive'),
                (subprocess.TimeoutExpired('fixture', 15), 'volume_unavailable'),
                (SetupError('unsupported_filesystem', 'Choose an APFS volume.'), 'unsupported_filesystem')]:
            with self.subTest(code=code), mock.patch.object(self.engine, 'volume_inspector', side_effect=failure):
                self.assert_rejected(self.request, code)

    def test_missing_samples_precede_resume_writes(self):
        self.engine.require_mount = True
        with mock.patch('offline_kit.workspace_setup.verify_packaged_runtime'):
            self.assert_rejected({**self.request, 'action':'resume'}, 'sample_unavailable')

    def test_low_space_resume_preserves_interrupted_workspace(self):
        metadata = self.workspace / 'kit.json'
        data = json.loads(metadata.read_text())
        data['state'] = 'incomplete'
        metadata.write_text(json.dumps(data))
        with mock.patch('offline_kit.workspace_setup.os.fstatvfs', return_value=SimpleNamespace(f_bavail=0, f_frsize=1)):
            self.assert_rejected({**self.request, 'action':'resume'}, 'insufficient_space')


if __name__ == '__main__':
    unittest.main()
