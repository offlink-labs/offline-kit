"""make ui-build gates PATH versions and delegates to the restricted offline driver."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BuildToolchainTests(unittest.TestCase):
    def make_fixture(self, directory, node, npm):
        root = Path(directory) / 'toolkit with spaces'
        (root / 'frontend').mkdir(parents=True)
        (root / 'scripts').mkdir()
        binaries = root / 'bin'
        binaries.mkdir()
        shutil.copyfile(ROOT / 'Makefile', root / 'Makefile')
        shutil.copyfile(ROOT / 'scripts/check_build_toolchain.py', root / 'scripts/check_build_toolchain.py')
        (root / 'scripts/build_ui.py').write_text("import os\nfrom pathlib import Path\nPath(os.environ['BUILD_LOG']).write_text('guarded offline driver\\n')\n")
        (root / 'frontend/.node-version').write_text('22.23.5\n')
        (root / 'frontend/package.json').write_text(json.dumps({'packageManager': 'npm@11.21.2'}))
        for name, version in [('node', node), ('npm', npm)]:
            binary = binaries / name
            binary.write_text('#!/bin/sh\n'
                              f'if [ "$1" = "--version" ]; then echo "{version}"; exit 0; fi\n'
                              'printf "%s\\n" "$*" >> "$BUILD_LOG"\n')
            binary.chmod(0o755)
        log = root / 'build.log'
        env = dict(os.environ, PATH=str(binaries) + os.pathsep + os.environ.get('PATH', ''),
                   BUILD_LOG=str(log))
        result = subprocess.run(['make', 'ui-build', f'PYTHON={sys.executable}'],
                                cwd=root, env=env, capture_output=True, text=True, timeout=20)
        return result, log

    def test_matching_pins_delegate_to_restricted_offline_driver(self):
        with tempfile.TemporaryDirectory() as directory:
            result, log = self.make_fixture(directory, 'v22.23.5', '11.21.2')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(log.read_text().splitlines(),
                             ['guarded offline driver'])

    def test_mismatched_node_or_npm_stops_before_install(self):
        for node, npm in [('v22.12.0', '11.21.2'), ('v22.23.5', '11.6.2')]:
            with self.subTest(node=node, npm=npm), tempfile.TemporaryDirectory() as directory:
                result, log = self.make_fixture(directory, node, npm)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('docs/OFFLINE_REBUILD.md', result.stderr)
                self.assertIn('no installation was attempted', result.stderr)
                self.assertFalse(log.exists())


if __name__ == '__main__':
    unittest.main()
