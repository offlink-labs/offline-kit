"""Process-level regression checks for commands that must not touch the network or library."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReadOnlyCommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        guard = Path(self.tmp.name) / "sitecustomize.py"
        guard.write_text(
            "import socket\n"
            "def blocked(*args, **kwargs): raise AssertionError('network attempted by read-only command')\n"
            "socket.socket.connect = blocked\n"
            "socket.create_connection = blocked\n"
        )
        self.env = os.environ.copy()
        self.env["PYTHONPATH"] = str(Path(self.tmp.name)) + os.pathsep + self.env.get("PYTHONPATH", "")
        self.env["PYTHONDONTWRITEBYTECODE"] = "1"

    def tearDown(self):
        self.tmp.cleanup()

    def _operational_snapshot(self):
        snapshot = {}
        for name in ("knowledge", "maps", "media", "datasets", "index"):
            path = ROOT / name
            if path.exists():
                snapshot[name] = [(p.relative_to(ROOT).as_posix(), p.stat().st_size, p.stat().st_mtime_ns)
                                  for p in sorted(path.rglob("*"))]
        return snapshot

    def test_read_only_make_and_cli_commands_do_not_connect_or_mutate_library(self):
        before = self._operational_snapshot()
        commands = [
            ["make", "plan"],
            ["make", "content-plan", "PROFILE=starter"],
            ["make", "library-list"],
            ["make", "library-plan", "PACK=programming"],
            ["make", "content-status", "PROFILE=starter"],
            ["make", "index-stats"],
            ["make", "search", "Q=offline"],
            ["make", "index-verify"],
        ]
        for command in commands:
            with self.subTest(command=" ".join(command)):
                # index-verify hashes every catalogued source, including the
                # multi-gigabyte ZIM and map assets in the real offline library.
                timeout = 120 if command == ["make", "index-verify"] else 20
                result = subprocess.run(command, cwd=ROOT, env=self.env, text=True,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
                output = result.stdout + result.stderr
                self.assertNotIn('network attempted by read-only command', output)
                # GNU make returns 2 when its recipe exits 1. In CI, the checkout
                # is not a mounted SSD and has no catalog; those are expected
                # read-only failures, unlike an arbitrary command error.
                if result.returncode == 2:
                    expected = [
                        'Refusing content operation outside mounted SSD',
                        'Run make index first', 'No catalog yet',
                    ]
                    if command == ['make', 'index-verify']:
                        expected.append('Catalog verification: failed')
                    self.assertTrue(any(message in output for message in expected), output)
                else:
                    self.assertIn(result.returncode, (0, 1), output)
        self.assertEqual(self._operational_snapshot(), before)


if __name__ == "__main__":
    unittest.main()
