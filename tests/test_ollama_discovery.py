"""Discover a per-user app without starting a real server or touching the SSD."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

@unittest.skipUnless(sys.platform == 'darwin', 'Ollama host discovery requires macOS')
class OllamaDiscoveryTests(unittest.TestCase):
    def test_user_application_found_and_unrelated_server_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'kit'
            root.mkdir()
            source = Path(__file__).resolve().parents[1] / 'bootstrap.sh'
            # Discovery is independent of the separately tested host and SSD guards.
            (root / 'bootstrap.sh').write_text(source.read_text().replace(
                '  require_ssd\n', '  : # mount guard tested separately\n').replace(
                '  storage_preflight metadata || return 1\n', '  : # storage guard tested separately\n').replace(
                'start|start-chat) check_mac; start ;;', 'start|start-chat) start ;;'))
            home = Path(temp) / 'home'
            binary = home / 'Applications/Ollama.app/Contents/Resources/ollama'
            binary.parent.mkdir(parents=True)
            binary.write_text('#!/bin/sh\nexit 0\n')
            binary.chmod(0o755)
            # Bootstrap prepends kit/bin; fake curl reports an existing listener.
            (root / 'bin').mkdir()
            curl = root / 'bin/curl'
            curl.write_text('#!/bin/sh\nexit 0\n')
            curl.chmod(0o755)
            result = subprocess.run(['bash', str(root / 'bootstrap.sh'), 'start'],
                env={**os.environ, 'HOME':str(home)}, capture_output=True, text=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('Ollama missing', result.stderr)
            self.assertIn('Offline Kit port 11435 is occupied', result.stderr)
            self.assertIn('Host Ollama on port 11434 can remain running', result.stderr)
            self.assertFalse((root / 'runtime/ollama.pid').exists())


class BootstrapArchitectureTests(unittest.TestCase):
    def test_production_host_guard_accepts_arm_and_rejects_intel(self):
        source = Path(__file__).resolve().parents[1] / 'bootstrap.sh'
        definitions = source.read_text().split('case "$MODE" in')[0]
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / 'guard.sh'
            script.write_text(definitions + """
uname() { if [[ "$1" == -s ]]; then echo Darwin; else echo "$TEST_ARCH"; fi; }
sw_vers() { echo 15.0; }
check_mac
""")
            for architecture, expected in [('arm64', 0), ('x86_64', 1)]:
                with self.subTest(architecture=architecture):
                    result = subprocess.run(['bash', str(script)],
                        env={**os.environ, 'TEST_ARCH': architecture},
                        capture_output=True, text=True, timeout=5)
                    self.assertEqual(result.returncode, expected)
                    if expected:
                        self.assertIn('This version targets Apple Silicon Macs', result.stderr)
