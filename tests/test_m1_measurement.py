"""Synthetic-only measurement validation; no host processes/apps/models launched."""
import ctypes
import importlib.util
import json
import hashlib
import io
import contextlib
import os
import shlex
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import measure_m1 as capture
try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


def browser_result():
    return {'passed': True, 'safari': True, 'safari_version': '27.2', 'private_text': 'must not persist',
            'results': [{'phase': phase, 'seconds': .25, 'rendered_seconds': .35,
                         'status': 200, 'no_store': True, 'valid': True,
                         'answer': 'must not persist'}
                        for phase in ['search', 'chat_0', 'chat_1', 'chat_2', 'chat_3']]}


class MeasurementTests(unittest.TestCase):
    def test_launcher_accepts_runtime_without_test_only_httpx(self):
        with tempfile.TemporaryDirectory(prefix='m1-launcher-') as tmp:
            root = Path(tmp).resolve() / 'synthetic kit'
            (root / 'scripts').mkdir(parents=True)
            (root / 'scripts/measure_m1.sh').write_text((ROOT / 'scripts/measure_m1.sh').read_text())
            (root / 'scripts/measure_m1.py').write_text(
                'import fastapi, uvicorn, sys\nprint("MEASUREMENT_STARTED", sys.argv[1:])\n')
            packages = root / 'runtime-packages'; packages.mkdir()
            for name in ('fastapi', 'uvicorn'):
                (packages / (name + '.py')).write_text('# synthetic runtime dependency\n')
            python = root / 'runtime/m7-second-account.fixture/projects/offline-lab/.venv/bin/python'
            python.parent.mkdir(parents=True)
            python.write_text('#!/bin/sh\nexec ' + shlex.quote(sys.executable) + ' -S "$@"\n')
            python.chmod(0o700)
            env = {**os.environ, 'PYTHONPATH': str(packages), 'PYTHONDONTWRITEBYTECODE': '1'}
            absent = subprocess.run([str(python), '-c', 'import httpx'], env=env, capture_output=True)
            self.assertNotEqual(absent.returncode, 0)
            launched = subprocess.run(['/bin/bash', str(root / 'scripts/measure_m1.sh'),
                                       '--confirm-offline'], env=env, capture_output=True, text=True, timeout=10)
            self.assertEqual(launched.returncode, 0, launched.stderr)
            self.assertIn("MEASUREMENT_STARTED ['--confirm-offline']", launched.stdout)

    def test_report_allowlist_strips_payloads(self):
        result = capture.validate_browser(browser_result())
        self.assertTrue(result['passed'])
        self.assertNotIn('must not persist', json.dumps(result))
        self.assertNotIn('answer', result['results'][0])

    def test_missing_duplicate_and_failed_requests_cannot_pass(self):
        for mutate in (lambda d: d['results'].pop(),
                       lambda d: d['results'][1].update(phase='search'),
                       lambda d: d['results'][1].update(status=503),
                       lambda d: d['results'][1].update(valid=False),
                       lambda d: d['results'][1].update(no_store=False),
                       lambda d: d['results'][1].pop('rendered_seconds')):
            data = browser_result(); mutate(data)
            self.assertFalse(capture.validate_browser(data)['passed'])

    def test_nonfinite_negative_and_string_durations_rejected(self):
        for value in (float('nan'), float('inf'), -1, '2', True, 601):
            data = browser_result(); data['results'][0]['seconds'] = value
            with self.assertRaises(ValueError):
                capture.validate_browser(data)

    def test_swap_units_and_invalid_output(self):
        self.assertEqual(capture.parse_swap('total = 2.00G used = 1.50G free = .50G'), 1610612736)
        self.assertEqual(capture.parse_swap('total = 0.00M used = 0.00M free = 0.00M'), 0)
        with self.assertRaises(ValueError):
            capture.parse_swap('unavailable')

    def test_process_group_descendants_and_shared_browser_without_paths(self):
        rows = '\n'.join(['5 1 100 /private/UI Python', '6 5 200 /private/helper',
                          '8 7 300 /private/ollama runner', '7 1 400 /private/ollama',
                          '9 1 500 /Applications/Safari.app/Contents/MacOS/Safari',
                          '10 1 600 /System/Library/com.apple.WebKit.WebContent.xpc/process',
                          '11 1 900 /private/Personal Document Editor'])
        selected = capture.processes(rows, {5: 'ui_python', 7: 'ollama_with_runner'})
        self.assertEqual(len(selected), 6)
        self.assertIn((8, 'ollama_with_runner', 300 * 1024), selected)
        self.assertNotIn('/private', json.dumps(selected))

    def test_group_peak_uses_concurrent_sums_not_sum_of_per_process_maxima(self):
        sampler = capture.Sampler({})
        sampler.thread = mock.Mock()
        sampler.samples = [{'groups': {'ui_python': {'rss_bytes': 10, 'physical_footprint_bytes': 30}}},
                           {'groups': {'ui_python': {'rss_bytes': 20, 'physical_footprint_bytes': 25}}}]
        result = sampler.finish()
        self.assertEqual(result['group_sampled_peaks']['ui_python'], {'rss_bytes': 20, 'physical_footprint_bytes': 30})
        self.assertEqual(result['before'], sampler.samples[0])
        self.assertEqual(result['after'], sampler.samples[1])

    def test_missing_footprint_remains_unknown_not_zero(self):
        sampler = capture.Sampler({5: 'ui_python'})
        with mock.patch.object(capture, 'system_sample', return_value={'swap_used_bytes': 0, 'pressure_level': 1}), \
                mock.patch.object(capture, 'command', return_value='5 1 100 /private/python'), \
                mock.patch.object(capture, 'footprint', return_value=None):
            sampler.sample()
        sampler.thread = mock.Mock()
        result = sampler.finish()
        self.assertIsNone(result['group_sampled_peaks']['ui_python']['physical_footprint_bytes'])
        self.assertEqual(result['samples'][0]['groups']['ui_python']['footprint_unavailable'], 1)

    def test_non_target_hardware_and_busy_ports_refused_before_mutation(self):
        for chip, memory, busy in [('Apple M5', str(24*1024**3), False),
                                   ('Apple M1', str(8*1024**3), True)]:
            with mock.patch.object(capture.platform, 'system', return_value='Darwin'), \
                    mock.patch.object(capture, 'command', side_effect=[chip, memory, '27.2']), \
                    mock.patch.object(capture.socket, 'socket') as socket, \
                    mock.patch.object(capture.subprocess, 'run') as run, \
                    mock.patch.object(capture.tempfile, 'mkdtemp') as mkdir, \
                    contextlib.redirect_stderr(io.StringIO()):
                if busy:
                    socket.return_value.__enter__.return_value.bind.side_effect = OSError('occupied')
                with self.assertRaises(SystemExit):
                    capture.main(['--confirm-offline'])
                run.assert_not_called()
                mkdir.assert_not_called()

    def test_corrupt_or_symlinked_model_rejected_before_index_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / 'source'; root.mkdir()
            for folder in ('scripts', 'src/offline_kit', 'frontend/dist', 'config', 'models/ollama'):
                (root / folder).mkdir(parents=True, exist_ok=True)
            (root / 'scripts/index.py').write_text('raise AssertionError("must not execute")')
            (root / 'config/ai.json').write_text('{}')
            path = root / 'models/ollama/weights'
            path.write_bytes(b'corrupt')
            (root / 'config/provisioning-m1.json').write_text(json.dumps({'artifacts': [{
                'id': 'gemma3-1b-model', 'path': 'models/ollama/weights',
                'sha256_local': hashlib.sha256(b'expected').hexdigest(), 'components': []}]}))
            dest = Path(tmp).resolve() / 'dest'; dest.mkdir()
            with self.assertRaisesRegex(ValueError, 'checksum'):
                capture.prepare(root, dest)
            path.unlink(); path.symlink_to(root / 'config/ai.json')
            other = Path(tmp).resolve() / 'other'; other.mkdir()
            with self.assertRaisesRegex(ValueError, 'Symlinked'):
                capture.prepare(root, other)

    def test_darwin_rusage_layout(self):
        self.assertEqual(ctypes.sizeof(capture.RUsage), 96)
        self.assertEqual(capture.RUsage.footprint.offset, 72)

    def test_unsafe_source_paths_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / 'source').write_text('synthetic')
            (root / 'link').symlink_to(root / 'source')
            for name in ('../source', '/etc/passwd', 'link'):
                with self.assertRaises(ValueError):
                    capture.regular(root, name)

    def test_stop_only_owned_process_group(self):
        proc = mock.Mock(pid=123)
        proc.poll.return_value = None
        with mock.patch.object(capture.os, 'killpg') as kill:
            capture.stop_owned(proc)
            kill.assert_called_once_with(123, capture.signal.SIGTERM)
        proc.poll.return_value = 0
        with mock.patch.object(capture.os, 'killpg') as kill:
            capture.stop_owned(proc)
            kill.assert_not_called()


@unittest.skipIf(TestClient is None, 'optional web dependencies unavailable')
class MeasurementHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root / 'frontend/dist').mkdir(parents=True)
        (self.root / 'frontend/dist/index.html').write_text('<html><head></head><body>synthetic</body></html>')
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts/measure_m1_browser.js').write_text('/* synthetic driver */')
        sys.path.insert(0, str(ROOT / 'src'))
        self.client = TestClient(capture.measurement_app(self.root, 'synthetic-token', login_password='fixture-only'), base_url=f'http://127.0.0.1:{capture.PORT}')
        self.client.auth = ('kit', 'fixture-only')
        self.addCleanup(self.client.close)
        self.headers = {'Origin': f'http://127.0.0.1:{capture.PORT}', 'X-Measurement-Token': 'synthetic-token'}

    def test_injection_is_temporary_and_same_origin_only(self):
        result = self.client.get('/')
        self.assertIn('/measurement/driver.js', result.text)
        self.assertEqual(result.headers['cache-control'], 'no-store')
        self.assertIn("connect-src 'self'", result.headers['content-security-policy'])
        self.assertNotIn('driver', (self.root / 'frontend/dist/index.html').read_text())
        self.assertEqual(self.client.get('/', headers={'Host': 'untrusted.example'}).status_code, 400)

    def test_result_requires_token_origin_and_bounded_body(self):
        for headers in ({}, {'Origin': 'https://example.invalid', 'X-Measurement-Token': 'synthetic-token'}):
            self.assertEqual(self.client.post('/measurement/result', json=browser_result(), headers=headers).status_code, 403)
        self.assertFalse((self.root / 'browser-result.json').exists())
        self.assertEqual(self.client.post('/measurement/result', content='x' * 8193, headers=self.headers).status_code, 413)

    def test_result_sanitized_and_not_overwritten(self):
        self.assertEqual(self.client.post('/measurement/result', json=browser_result(), headers=self.headers).status_code, 200)
        saved = (self.root / 'browser-result.json').read_text()
        self.assertNotIn('must not persist', saved)
        self.client.post('/measurement/result', json={'passed': False, 'results': []}, headers=self.headers)
        self.assertEqual((self.root / 'browser-result.json').read_text(), saved)

    def test_invalid_result_never_saved(self):
        for data in ({'results': 'bad'}, [], {'results': [{'phase': 'not approved'}]}):
            self.assertEqual(self.client.post('/measurement/result', json=data, headers=self.headers).status_code, 400)
        self.assertFalse((self.root / 'browser-result.json').exists())
