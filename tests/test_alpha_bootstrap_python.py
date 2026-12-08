"""Regression checks for initial host Python and managed CLI selection."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import library


class BootstrapPythonTests(unittest.TestCase):
    def test_state_validation_uses_legacy_compatible_lstat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = root / "index/library-state.json"
            state.parent.mkdir()
            original_stat = Path.stat

            def legacy_stat(path):
                return original_stat(path)

            with patch.object(library, "ROOT", root), patch.object(library, "STATEFILE", state), patch.object(Path, "stat", legacy_stat), patch.object(Path, "lstat", lambda path: os.lstat(path)):
                library._validate_state_path()
                state.symlink_to(root / "missing")
                with self.assertRaises(RuntimeError):
                    library._validate_state_path()

    @unittest.skipUnless(shutil.which("make"), "make required")
    def test_make_interpreter_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "workspace with spaces"
            root.mkdir()
            shutil.copyfile(ROOT / "Makefile", root / "Makefile")
            env = dict(os.environ)
            env.pop("PYTHON", None)
            env.pop("MAKEFLAGS", None)
            env.pop("MFLAGS", None)
            def recipe(*args):
                return subprocess.check_output(["make", "-n", "library-list", *args], cwd=root, env=env, text=True)
            self.assertIn("python3 ", recipe())
            managed = root / "projects/offline-lab/.venv/bin/python"
            managed.parent.mkdir(parents=True)
            managed.write_text("#!/bin/sh\nexit 0\n")
            managed.chmod(0o755)
            self.assertIn(str(managed), recipe())
            self.assertIn("custom-python ", recipe("PYTHON=custom-python"))
