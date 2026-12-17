"""Offline app setup on fake drives; never execute fixture app payloads."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/install_ollama_offline.py'
spec = importlib.util.spec_from_file_location('ollama_setup', SCRIPT)
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class OfflineOllamaInstallTests(unittest.TestCase):
    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'POSIX FIFO required')
    def test_staged_fifo_is_rejected_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            os.mkfifo(root / 'fixture.zip')
            code = ('import sys; sys.path.insert(0, sys.argv[1]); '
                    'from install_ollama_offline import staged_file; '
                    'staged_file(sys.argv[2], "fixture.zip").__enter__()')
            result = subprocess.run([sys.executable, '-c', code,
                str(SCRIPT.parent), str(root)], capture_output=True, text=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('regular file', result.stderr)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / 'kit'
        self.apps = self.base / 'home/Applications'
        self.apps.parent.mkdir()
        (self.root / 'config').mkdir(parents=True)
        (self.root / 'installers/staged').mkdir(parents=True)
        self.archive = self.root / 'installers/staged/Ollama.zip'
        self.make_zip()
        self.events = []

    def tearDown(self):
        self.temp.cleanup()

    def make_zip(self, extras=()):
        with zipfile.ZipFile(self.archive, 'w') as archive:
            archive.writestr('Ollama.app/Contents/Resources/ollama', 'Fixture payload; never execute')
            for entry, value in extras:
                archive.writestr(entry, value)
        self.record = {'id':'ollama-host', 'kind':'host_tool', 'version':'1.2.3',
            'architecture':'universal', 'minimum_macos':'14.0',
            'path':'installers/staged/Ollama.zip', 'license':'MIT fixture',
            'source_url':'https://example.invalid/app.zip', 'publisher_reference':'https://example.invalid/release',
            'publisher_reviewed':True, 'publisher_sha256':hashlib.sha256(self.archive.read_bytes()).hexdigest()}
        self.record['sha256_local'] = self.record['publisher_sha256']
        self.save_record()

    def save_record(self):
        (self.root / 'config/provisioning.json').write_text(json.dumps({'artifacts':[self.record]}))

    def extract(self, archive, stage):
        self.events.append('extract')
        with zipfile.ZipFile(archive) as source:
            source.extractall(stage)
        (stage / 'Ollama.app/Contents/Resources/ollama').chmod(0o755)

    def verify(self, app, record):
        self.events.append('verify')
        self.assertTrue((app / 'Contents/Resources/ollama').is_file())
        self.assertFalse((self.apps / 'Ollama.app').exists())

    def install(self, **kwargs):
        return setup.install(self.root, self.apps, lambda _:True, macos='14.0',
                             extract=self.extract, verify=self.verify, **kwargs)

    @unittest.skipUnless(sys.platform == 'darwin', 'native exclusive app rename')
    def test_install_then_repeat_preserves_app_and_models(self):
        models = self.root / 'models/model.bin'
        models.parent.mkdir()
        models.write_bytes(b'keep existing model')
        self.assertTrue(self.install())
        binary = self.apps / 'Ollama.app/Contents/Resources/ollama'
        self.assertEqual(binary.read_text(), 'Fixture payload; never execute')
        self.assertEqual(self.events, ['extract', 'verify'])
        self.archive.unlink()  # Installed apps do not require the installer on repeat.
        self.assertFalse(self.install())
        self.assertEqual(self.events, ['extract', 'verify'])
        self.assertEqual(models.read_bytes(), b'keep existing model')
        self.assertFalse(list(self.apps.glob('.offline-kit-*')))

    def test_decline_creates_no_app_and_does_not_extract(self):
        with self.assertRaisesRegex(setup.SetupError, 'declined'):
            setup.install(self.root, self.apps, lambda _:False, macos='14.0', extract=self.extract)
        self.assertFalse(self.apps.exists())
        self.assertFalse(self.events)

    def test_malformed_manifest_reports_setup_error(self):
        for value in [[], {'artifacts':None}, {'artifacts':{}}]:
            (self.root / 'config/provisioning.json').write_text(json.dumps(value))
            with self.assertRaisesRegex(setup.SetupError, 'artifact list'):
                self.install()
        self.assertFalse(self.apps.exists())

    def test_tampered_zip_fails_before_extraction(self):
        with self.archive.open('ab') as stream:
            stream.write(b'corrupt')
        with self.assertRaisesRegex(setup.SetupError, 'publisher SHA-256'):
            self.install()
        self.assertFalse(self.events)
        self.assertFalse(self.apps.exists())

    def test_unreviewed_or_blocked_artifact_and_old_macos_refused(self):
        for change in [{'publisher_reviewed':False}, {'readiness_blockers':['blocked']},
                       {'architecture':'x86_64'}, {'publisher_sha256':'a'*64}]:
            original = self.record.copy()
            self.record.update(change); self.save_record()
            with self.assertRaises(setup.SetupError):
                self.install()
            self.record = original
        self.record['minimum_macos'] = '15.0'; self.save_record()
        with self.assertRaisesRegex(setup.SetupError, 'requires macOS'):
            self.install()
        self.assertFalse(self.events)

    def test_symlinked_archive_and_manifest_refused(self):
        other = self.base / 'other.zip'
        self.archive.rename(other)
        self.archive.symlink_to(other)
        with self.assertRaises(OSError):
            self.install()
        self.assertFalse(self.events)
        self.archive.unlink(); other.rename(self.archive)
        manifest = self.root / 'config/provisioning.json'
        outside = self.base / 'manifest.json'; manifest.rename(outside); manifest.symlink_to(outside)
        with self.assertRaises(OSError):
            self.install()

    def test_unsafe_archive_paths_and_links_refused_before_extraction(self):
        link = zipfile.ZipInfo('Ollama.app/escape')
        link.create_system=3; link.external_attr=(stat.S_IFLNK|0o777)<<16
        for extras in [ [('Ollama.app/../../escape', 'bad')], [('/escape', 'bad')],
                        [(link, '../../escape')], [(link, 'Contents'), ('Ollama.app/escape/child','bad')]]:
            self.make_zip(extras)
            with self.assertRaises(setup.SetupError):
                self.install()
            self.assertFalse(self.events)
        self.assertFalse((self.base / 'escape').exists())

    def test_signature_failure_preserves_existing_files_and_cleans_staging(self):
        self.apps.mkdir(); keep=self.apps/'keep.txt'; keep.write_text('keep')
        def reject(*_):
            raise setup.SetupError('signature failure')
        with self.assertRaisesRegex(setup.SetupError, 'signature'):
            setup.install(self.root,self.apps,lambda _:True,macos='14.0',extract=self.extract,verify=reject)
        self.assertEqual(list(self.apps.iterdir()), [keep])

    def test_symlink_destination_and_incomplete_existing_app_are_preserved(self):
        self.apps.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(setup.SetupError, 'symbolic link'):
            self.install()
        self.apps.unlink(); (self.apps/'Ollama.app').mkdir(parents=True)
        with self.assertRaisesRegex(setup.SetupError, 'incomplete'):
            self.install()
        self.assertTrue((self.apps/'Ollama.app').is_dir())

    def test_verify_only_never_installs(self):
        self.assertTrue(self.install(verify_only=True))
        self.assertEqual(self.events, ['extract', 'verify'])
        self.assertFalse(self.apps.exists())

    @unittest.skipUnless(sys.platform == 'darwin', 'native exclusive app rename')
    def test_atomic_publish_refuses_even_empty_existing_destination(self):
        source=self.base/'source'; source.mkdir(); (source/'keep').write_text('source')
        destination=self.base/'existing';destination.mkdir()
        with self.assertRaises(OSError):
            setup.publish_app(source,destination)
        self.assertTrue((source/'keep').exists())
        self.assertFalse(list(destination.iterdir()))

    def test_cli_noninteractive_refuses_install_without_prompting(self):
        with mock.patch.object(setup,'ROOT',self.root), mock.patch.object(setup.platform,'system',return_value='Darwin'), \
             mock.patch.object(setup.platform,'machine',return_value='arm64'), \
             mock.patch.object(setup.platform,'mac_ver',return_value=('14.0','','')), \
             mock.patch.object(setup.Path,'home',return_value=self.apps.parent), \
             mock.patch.object(setup.sys.stdin,'isatty',return_value=False):
            self.assertEqual(setup.main([]),1)
        self.assertFalse(self.apps.exists())


class BootstrapOfflineSetupTests(unittest.TestCase):
    def test_missing_app_calls_staged_helper_and_discovery_then_starts_with_ssd_models(self):
        # Fake commands and source only the function definitions, avoiding host tools/apps.
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            bootstrap=SCRIPT.parents[1]/'bootstrap.sh'
            text=bootstrap.read_text().split('case "$MODE" in')[0]
            script=root/'bootstrap.sh';script.write_text(text)
            python=root/'projects/offline-lab/.venv/bin/python';python.parent.mkdir(parents=True)
            python.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$SETUP_LOG"\ntouch "$READY"\n')
            python.chmod(0o755)
            log=root/'setup.log'; ready=root/'ready'
            harness='''source "$TEST_BOOTSTRAP"
has() { [[ -f "$READY" ]]; }
server_active() { [[ -f "$PIDFILE" ]]; }
server_ours() { [[ -f "$PIDFILE" && "${2:-$OLLAMA_HOST}" == "$OLLAMA_HOST" ]]; }
owned_listener_ready() { server_active && server_ours; }
lsof() { return 1; }
require_ssd() { return 0; }
storage_preflight() { return 0; }
check_mount() { return 0; }
nohup() { printf '%s|%s|%s\\n' "$*" "$OLLAMA_MODELS" "$OLLAMA_HOST" > "$SERVER_LOG"; }
start
'''
            result=subprocess.run(['/bin/bash','-c',harness],env={**os.environ,
                'TEST_BOOTSTRAP':str(script),'SETUP_LOG':str(log),'READY':str(ready),
                'SERVER_LOG':str(root/'server.log')},capture_output=True,text=True,timeout=5)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(log.read_text().strip(),str(root/'scripts/install_ollama_offline.py'))
            self.assertEqual((root/'server.log').read_text().strip(),
                f'ollama serve|{root}/models/ollama|127.0.0.1:11435')


if __name__ == '__main__':
    unittest.main()
