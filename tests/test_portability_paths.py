"""Portable Makefile entry points using disposable alternate-path checkouts."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('make'), 'make is required')
class MakefilePortabilityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='offline-kit-path-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / "Another user's  SSD" / 'offline kit'
        self.root.mkdir(parents=True)
        shutil.copy2(SOURCE / 'Makefile', self.root / 'Makefile')
        self.caller = self.base / 'unrelated working directory'
        self.caller.mkdir()
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        # Do not inherit an unrelated make invocation's flags or included files.
        for key in ('MAKEFLAGS', 'MFLAGS', 'MAKEFILES'):
            self.env.pop(key, None)

    def make(self, *args, cwd=None):
        return subprocess.run(
            ['make', *args], cwd=cwd or self.caller, env=self.env,
            text=True, capture_output=True, timeout=30,
        )

    def test_plan_from_absolute_makefile_path_is_read_only(self):
        shutil.copy2(SOURCE / 'bootstrap.sh', self.root / 'bootstrap.sh')
        before = sorted(path.relative_to(self.root) for path in self.root.rglob('*'))
        result = self.make('-f', str(self.root / 'Makefile'), 'plan')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f'Mount: {self.root} |', result.stdout)
        self.assertEqual(before, sorted(path.relative_to(self.root)
                                       for path in self.root.rglob('*')))
        self.assertEqual(list(self.caller.iterdir()), [])

    def test_relative_makefile_and_direct_invocation_preserve_whitespace(self):
        # A tiny bootstrap records the actual script selected, without using
        # services, the real SSD, network access, or installed developer tools.
        (self.root / 'bootstrap.sh').write_text(
            'printf "%s\\n" "$0" "$1"\n', encoding='utf-8')
        relative = os.path.relpath(self.root / 'Makefile', self.caller)
        for args, cwd in [
            (['-f', relative, 'help'], self.caller),
            (['help'], self.root),
        ]:
            with self.subTest(args=args):
                result = self.make(*args, cwd=cwd)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(),
                                 [str(self.root / 'bootstrap.sh'), 'help'])

    def test_test_target_discovers_checkout_tests_from_another_directory(self):
        (self.root / 'tests').mkdir()
        (self.root / 'tests/test_fixture.py').write_text(
            'import os, unittest\n'
            'class Fixture(unittest.TestCase):\n'
            '    def test_checkout_directory(self):\n'
            '        self.assertEqual(os.getcwd(), os.environ["EXPECTED_ROOT"])\n',
            encoding='utf-8',
        )
        self.env['EXPECTED_ROOT'] = str(self.root)
        result = self.make('-f', str(self.root / 'Makefile'), 'test',
                           f'PYTHON={sys.executable}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Ran 1 test', result.stderr)

    def test_python_cli_receives_full_checkout_path(self):
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts/index.py').write_text(
            'import pathlib, sys\n'
            'print(pathlib.Path(__file__).resolve())\n'
            'print(repr(sys.argv[1:]))\n', encoding='utf-8',
        )
        result = self.make('-f', str(self.root / 'Makefile'), 'search',
                           'Q=offline reference', f'PYTHON={sys.executable}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            str(self.root / 'scripts/index.py'), "['search', 'offline reference']",
        ])


if __name__ == '__main__':
    unittest.main()
