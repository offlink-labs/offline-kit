#!/usr/bin/env python3
"""Run release CI tests without silently skipping optional runtime coverage."""
import argparse
import importlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_MODULES = ('fastapi', 'uvicorn', 'httpx', 'httpx2', 'starlette.testclient', 'pypdf', 'jsonschema', 'fastapi.testclient', 'offline_kit.web')
MAC_ONLY_TESTS = {
    'test_web.WebTests.test_unsigned_named_app_refused_at_configuration_and_at_launch',
    'test_ollama_discovery.OllamaDiscoveryTests.test_user_application_found_and_unrelated_server_rejected',
    'test_ollama_offline_install.OfflineOllamaInstallTests.test_install_then_repeat_preserves_app_and_models',
    'test_ollama_offline_install.OfflineOllamaInstallTests.test_atomic_publish_refuses_even_empty_existing_destination',
    'test_music_catalog.MusicCatalogTests.test_native_scanning_without_ffmpeg_runtime',
}


def dependency_errors():
    errors = []
    for name in REQUIRED_MODULES:
        try:
            importlib.import_module(name)
        except ImportError as exc:
            errors.append(f'{name}: {exc}')
    return errors


def unexpected_skips(skipped, platform=None):
    platform = platform or sys.platform
    return [(test.id(), reason) for test, reason in skipped
            if platform == 'darwin' or test.id() not in MAC_ONLY_TESTS]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-only', action='store_true')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args(argv)
    sys.path.insert(0, str(ROOT / 'src'))
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    missing = dependency_errors()
    if missing:
        print('CI dependencies are unavailable; install requirements-ci.txt with --require-hashes.', file=sys.stderr)
        print('\n'.join(missing), file=sys.stderr)
        return 1
    if args.check_only:
        print('CI dependencies: ready (web API, HTTPX and PDF adapter)')
        return 0
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    skipped = unexpected_skips(result.skipped)
    passed = result.wasSuccessful() and bool(result.testsRun) and not skipped
    report = {'platform': sys.platform, 'python': sys.version.split()[0],
              'tests_run': result.testsRun, 'failures': len(result.failures),
              'errors': len(result.errors), 'allowed_platform_skips': len(result.skipped) - len(skipped),
              'unexpected_skips': skipped, 'status': 'passed' if passed else 'failed'}
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + '\n')
    if skipped:
        print('CI failed: unexpected skipped tests: ' + repr(skipped), file=sys.stderr)
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
