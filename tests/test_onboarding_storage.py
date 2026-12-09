"""Test CLI onboarding metadata without accessing or modifying a real disk."""
import os
from pathlib import Path
import subprocess
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/onboarding_storage.sh"


class OnboardingStorageTests(unittest.TestCase):
    def run_metadata(self, fs="apfs", internal="false", writable="true",
                     readonly="false", unavailable="false"):
        harness = '''
source "$STORAGE_SCRIPT"
VOLUME=/Volumes/example
storage_disk_info() { [[ "$UNAVAILABLE" == false ]] && printf fixture; }
storage_field() {
  case "$2" in
    FilesystemType) printf '%s' "$FS" ;;
    Internal) printf '%s' "$INTERNAL" ;;
    Writable) printf '%s' "$WRITABLE" ;;
    ReadOnlyVolume) printf '%s' "$READONLY" ;;
    *) return 1 ;;
  esac
}
storage_metadata
'''
        return subprocess.run(["/bin/bash", "-c", harness], capture_output=True,
            text=True, timeout=5, env={**os.environ, "STORAGE_SCRIPT": str(SCRIPT),
            "FS": fs, "INTERNAL": internal, "WRITABLE": writable,
            "READONLY": readonly, "UNAVAILABLE": unavailable})

    def test_external_apfs(self):
        result = self.run_metadata()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Filesystem: apfs", result.stdout)

    def test_incompatible_filesystems(self):
        for fs in ("msdos", "exfat", "unknown", "hfs"):
            with self.subTest(fs=fs):
                result = self.run_metadata(fs=fs)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("SETUP-002", result.stderr)

    def test_read_only_or_internal(self):
        for kwargs in ({"internal": "true"}, {"writable": "false"},
                       {"readonly": "true"}, {"internal": "unknown"}):
            with self.subTest(kwargs=kwargs):
                result = self.run_metadata(**kwargs)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("SETUP-011", result.stderr)

    def test_unavailable_volume(self):
        result = self.run_metadata(unavailable="true")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SETUP-010", result.stderr)
