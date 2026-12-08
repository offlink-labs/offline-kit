import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch, Mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_map03_m1_acceptance.py"
SPEC = importlib.util.spec_from_file_location("run_map03_m1_acceptance", SCRIPT)
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class Map03AcceptanceRunnerTests(unittest.TestCase):
    def test_mutation_attaches_current_loopback_origin_and_session_token(self):
        def stream(payload):
            result = io.BytesIO(json.dumps(payload).encode())
            result.status = 200
            return result

        with patch.object(runner, '_login_password', 'fixture-password'), \
                patch.object(runner.LOOPBACK_HTTP, 'open', side_effect=[
                    stream({'csrf_token': 'fixture-token'}), stream({'imports': []})
                ]) as request:
            self.assertEqual(runner.http_json('POST', '/api/maps/imports/scan'),
                             (200, {'imports': []}))
        session, scan = (call.args[0] for call in request.call_args_list)
        self.assertEqual(session.get_method(), 'GET')
        self.assertTrue(session.full_url.endswith('/api/session'))
        self.assertEqual(scan.get_method(), 'POST')
        self.assertEqual(scan.get_header('Origin'), f'http://{runner.ORIGIN_HOST}:{runner.PORT}')
        self.assertEqual(scan.get_header('X-csrf-token'), 'fixture-token')

    def test_authenticated_server_restart_and_range_requests(self):
        import subprocess
        import sys
        import socket
        import urllib.error
        from urllib.request import Request
        real_popen = subprocess.Popen
        fixture = """
import os
from fastapi import FastAPI, Request
from fastapi.responses import Response
login_fd = int(os.environ.pop('OFFLINE_KIT_LOGIN_OUTPUT_FD'))
from offline_kit.web import protect_browser
import uvicorn
app = FastAPI()
protect_browser(app, login_output_fd=login_fd)
@app.get('/api/maps/status')
def status():
    return {'ready': True}
@app.get('/api/maps/regions/fixture/region.pmtiles')
def region(request: Request):
    start, end = map(int, request.headers['range'][6:].split('-'))
    return Response(b'x' * (end-start+1), status_code=206,
                    headers={'Content-Range': f'bytes {start}-{end}/100000'})
uvicorn.run(app, host='127.0.0.1', port=PORT, access_log=False)
"""
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        def launch(args, **kwargs):
            # The host test interpreter may use user-site packages; the
            # production launcher still disables them for its managed runtime.
            kwargs['env'] = {key: value for key, value in kwargs['env'].items()
                             if key != 'PYTHONNOUSERSITE'}
            return real_popen([sys.executable, '-B', '-c', fixture.replace('port=PORT', f'port={port}')], **kwargs)
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner, 'PORT', port), \
                patch.object(runner.subprocess, 'Popen', side_effect=launch):
            output = Path(tmp)
            process = None
            try:
                process = runner.start_server(Path(sys.executable), output)
                old = runner.login_headers()
                self.assertEqual(runner.measure_ranges('fixture', 100000)['statuses'], [206])
                with self.assertRaises(urllib.error.HTTPError) as denied:
                    runner.LOOPBACK_HTTP.open(f'http://127.0.0.1:{port}/api/maps/status')
                self.assertEqual(denied.exception.code, 401)
                password = runner._login_password
                self.assertNotIn(password, (output / 'server.log').read_text())
                runner.stop_server(process)
                process = runner.start_server(Path(sys.executable), output)
                self.assertNotEqual(old, runner.login_headers())
                with self.assertRaises(urllib.error.HTTPError) as stale:
                    runner.LOOPBACK_HTTP.open(Request(f'http://127.0.0.1:{port}/api/maps/status', headers=old))
                self.assertEqual(stale.exception.code, 401)
                self.assertTrue(runner.http_json('GET', '/api/maps/status')[1]['ready'])
            finally:
                runner.stop_server(process)
            self.assertIsNone(runner._login_password)

    def test_browser_receives_password_only_on_stdin(self):
        password = 'a' * 32
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner, '_login_password', password):
            output = Path(tmp)
            (output / 'browser.json').write_text('{}')
            with patch.object(runner.subprocess, 'run', return_value=SimpleNamespace(
                    returncode=0, stdout='', stderr='')) as run:
                runner.run_browser(Path('python'), 'node', Path('chrome'), 'playwright',
                                   output, 'fixture', 'Fixture', 0)
            self.assertEqual(run.call_args.kwargs['input'], password)
            self.assertNotIn(password, str(run.call_args.args))
            self.assertNotIn(password, str(run.call_args.kwargs['env']))

    def test_resume_retry_preserves_failed_evaluation_and_requires_first_phase_pass(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp)
            report_dir = root / 'docs/evidence/maps/map03/m1/trial'
            report_dir.mkdir(parents=True)
            path = report_dir / 'evaluation.json'
            original = {'technical_passed': True, 'phase_status': 'incomplete',
                        'volume': {'volume_uuid': 'same'},
                        'candidate': {'id': 'test', 'edition': 'v1', 'sha256': 'a'*64},
                        'resume_technical': {'technical_passed': False, 'error': 'old failure'}}
            path.write_text(json.dumps(original))
            original_bytes = path.read_bytes()
            stack.enter_context(patch.object(runner, 'ROOT', root))
            stack.enter_context(patch.object(runner, 'hardware_record', return_value={}))
            stack.enter_context(patch.object(runner, 'yes', return_value=True))
            stack.enter_context(patch.object(runner, 'volume_identity', return_value={'volume_uuid': 'same'}))
            stack.enter_context(patch.object(runner, 'verify_prerequisites', return_value={}))
            run = stack.enter_context(patch.object(runner, 'run_phase', return_value={'technical_passed': True}))
            args = SimpleNamespace(report_dir=report_dir, package_id='test', edition='v1',
                                   python=None, chrome=None, node=None, playwright=None, license_review=None)
            self.assertEqual(runner.phase_resume(args), 1)  # License gate remains open.
            self.assertEqual(next(report_dir.glob('evaluation-before-resume-*.json')).read_bytes(), original_bytes)
            self.assertTrue(json.loads(path.read_text())['resume_technical']['technical_passed'])
            original['technical_passed'] = False
            path.write_text(json.dumps(original))
            run.reset_mock()
            with self.assertRaises(runner.AcceptanceError):
                runner.phase_resume(args)
            run.assert_not_called()

    def test_install_job_id_survives_until_poll_and_cleanup(self):
        package = 'portugal-area-candidate'
        digest = 'a' * 64
        metadata = {'bytes': 1000, 'sha256': digest, 'name': 'Portugal'}
        region = {'id': package, 'sha256': digest, 'verification_state': 'verified'}
        installed = False
        calls = []

        def http(method, path, body=None):
            nonlocal installed
            calls.append((method, path))
            if path.endswith('/install'):
                installed = True
                return 202, {'job_id': 'actual-install-job'}
            if '/jobs/' in path:
                self.assertEqual(path, '/api/maps/regions/jobs/actual-install-job')
                return 200, {'state': 'installed'}
            if path == '/api/maps/status':
                return 200, {'ready': True, 'bytes': 1000}
            if path.endswith('/remove'):
                installed = False
                return 200, {'removed': True}
            if path == '/api/maps/regions':
                return 200, {'packages': [region] if installed else []}
            self.fail(path)

        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp)
            (root / 'config').mkdir()
            (root / 'config/map-package-catalog.json').write_text('{"packages": []}')
            for name, value in {'ROOT': root}.items():
                stack.enter_context(patch.object(runner, name, value))
            stack.enter_context(patch.object(runner, 'check_candidate_file', return_value={}))
            stack.enter_context(patch.object(runner, 'scan_import', return_value=({'metadata': metadata}, 1)))
            stack.enter_context(patch.object(runner, 'http_json', side_effect=http))
            stack.enter_context(patch.object(runner, 'yes', return_value=True))
            stack.enter_context(patch.object(runner.shutil, 'disk_usage', return_value=SimpleNamespace(free=10**9)))
            stack.enter_context(patch.object(runner, 'measure_ranges', side_effect=runner.AcceptanceError('range failure for test')))
            stop = stack.enter_context(patch.object(runner, 'stop_server'))
            server = Mock(); server.poll.return_value = None
            report = {}
            args = SimpleNamespace(package_id=package, edition='2026-11-16-z11')
            with self.assertRaisesRegex(runner.AcceptanceError, 'range failure for test'):
                runner.install_and_remove_trial(args, root, report, {'volume_uuid': 'test'}, server)
            self.assertIn(('POST', f'/api/maps/regions/{package}/remove'), calls)
            self.assertTrue(report['source_preserved_after_remove'])
            self.assertNotIn('cleanup_pending', report)
            stop.assert_called_once_with(server)

    def test_network_preflight_rejects_default_route_wifi_and_vpn(self):
        base = {"interface_listing_available": True, "route_query_available": True,
                "wifi": [{"power": "Wi-Fi power is Off"}],
                "default_route_interface": None, "active_non_loopback": ["awdl0"]}
        self.assertTrue(runner.network_looks_offline(base))
        self.assertFalse(runner.network_looks_offline({**base, "default_route_interface": "en0"}))
        self.assertFalse(runner.network_looks_offline({**base, "wifi": [{"power": "On"}]}))
        self.assertFalse(runner.network_looks_offline({**base, "active_non_loopback": ["utun4"]}))
        self.assertFalse(runner.network_looks_offline({**base, "interface_listing_available": False}))

    def test_percentile_95_uses_nearest_rank(self):
        self.assertEqual(runner.percentile95(list(range(1, 31))), 29)
        with self.assertRaises(ValueError):
            runner.percentile95([])

    def test_license_record_must_approve_exact_package_and_hash(self):
        digest = "a" * 64
        record = {"package_id": "portugal-area-candidate", "sha256": digest,
                  "decision": "approved", "reviewer": "Counsel", "decision_date": "2026-11-19",
                  "distribution_scope": "Public HTTPS app downloads in US/EU"}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "decision.json"
            path.write_text(json.dumps(record))
            result = runner.load_license_decision(path, "portugal-area-candidate", digest)
            self.assertTrue(result["approved"])
            self.assertFalse(runner.load_license_decision(path, "other-package", digest)["approved"])
            record["decision"] = "conditional"
            path.write_text(json.dumps(record))
            self.assertFalse(runner.load_license_decision(path, "portugal-area-candidate", digest)["approved"])

    def test_license_record_must_be_readable(self):
        result = runner.load_license_decision(Path("/does/not/exist"), "portugal-area-candidate", "a" * 64)
        self.assertFalse(result["approved"])
        self.assertEqual(result["status"], "unreadable")

    def test_hardware_guard_uses_system_profiler_fallback(self):
        def fake_command(args, timeout=10):
            if args[:2] == ["system_profiler", "SPHardwareDataType"]:
                return json.dumps({"SPHardwareDataType": [{"chip_type": "Apple M1",
                    "physical_memory": "8 GB", "machine_model": "MacBookAir10,1"}]})
            if args == ["sw_vers", "-productVersion"]:
                return "15.0"
            if args == ["sw_vers", "-buildVersion"]:
                return "24A"
            raise AssertionError(args)

        with patch.object(runner.sys, "platform", "darwin"), \
             patch.object(runner, "optional_command", return_value="unavailable"), \
             patch.object(runner, "command", side_effect=fake_command):
            record = runner.hardware_record()
        self.assertEqual(record["chip"], "Apple M1")
        self.assertEqual(record["memory_bytes"], 8_000_000_000)


if __name__ == "__main__":
    unittest.main()
