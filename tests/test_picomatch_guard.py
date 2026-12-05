"""Fail-closed artifact, scope and evidence checks; all package fixtures are synthetic."""
import copy
from datetime import datetime, timedelta, timezone
import json
import io
import tarfile
import shutil
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import picomatch_guard as guard
import build_ui
import verify_picomatch_build as verifier


class PicomatchGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.package = self.root / 'node_modules/picomatch'
        (self.package / 'lib').mkdir(parents=True)
        (self.package / 'package.json').write_text('{"name":"picomatch","version":"4.0.7"}')
        self.original = b'const parse = (input, options) => {\n};\nparse.fastpaths = (input, options) => {\n};\n'
        (self.package / 'lib/parse.js').write_bytes(self.original)
        old = guard.files(self.package)
        new = dict(old, **{'lib/parse.js': guard.sha(guard.restricted(self.original))})
        self.spec = {'copies': {'frontend': {'path': 'node_modules/picomatch', 'version': '4.0.7'}},
                     'versions': {'4.0.7': {'original_files': old, 'restricted_files': new}}}

    def test_requires_guard_then_idempotently_applies_exact_patch(self):
        with self.assertRaises(ValueError):
            guard.enforce(self.root, 'frontend', self.spec)
        guard.enforce(self.root, 'frontend', self.spec, apply=True)
        first = guard.files(self.package)
        guard.enforce(self.root, 'frontend', self.spec, apply=True)
        self.assertEqual(first, guard.files(self.package))
        self.assertEqual((self.package / 'lib/parse.js').read_text().count('OFFLINE_KIT_UNSUPPORTED_GLOB'), 2)

    def test_missing_removed_bypassed_partial_and_altered_guard_fail(self):
        guard.enforce(self.root, 'frontend', self.spec, apply=True)
        parser = self.package / 'lib/parse.js'
        good = parser.read_bytes()
        for broken in (self.original, good.replace(b"typeof input", b"false && typeof input", 1),
                       good.replace(guard.GUARD.encode(), b'', 1), good + b'// modified'):
            parser.write_bytes(broken)
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                guard.enforce(self.root, 'frontend', self.spec)
        parser.unlink()
        with self.assertRaises(ValueError):
            guard.enforce(self.root, 'frontend', self.spec, apply=True)

    def test_other_files_and_unknown_versions_cannot_bypass_hash_checks(self):
        for name, content in [('package.json', '{"name":"picomatch","version":"4.0.8"}'),
                              ('index.js', 'module.exports = () => /unsafe/;')]:
            p = self.package / name
            previous = p.read_bytes() if p.exists() else None
            p.write_text(content)
            with self.assertRaises(ValueError):
                guard.enforce(self.root, 'frontend', self.spec, apply=True)
            if previous is None:
                p.unlink()
            else:
                p.write_bytes(previous)

    def test_extra_nested_or_aliased_copy_is_rejected(self):
        for name in ('picomatch', 'alias'):
            extra = self.root / 'node_modules/extra/node_modules' / name
            extra.mkdir(parents=True)
            (extra / 'package.json').write_text('{"name":"picomatch"}')
            with self.assertRaises(ValueError):
                guard.enforce(self.root, 'frontend', self.spec, apply=True)
            (extra / 'package.json').unlink()
            extra.rmdir()

    def test_package_file_or_dependency_symlink_is_rejected_without_write(self):
        outside = self.root / 'outside.js'
        outside.write_bytes(self.original)
        parser = self.package / 'lib/parse.js'
        parser.unlink()
        parser.symlink_to(outside)
        with self.assertRaises(ValueError):
            guard.enforce(self.root, 'frontend', self.spec, apply=True)
        self.assertEqual(outside.read_bytes(), self.original)

    def test_complete_npm_cli_and_archive_are_verified(self):
        work = self.root / 'work'
        pkg = work / 'npm/package'
        shutil.copytree(self.root / 'node_modules', pkg / 'node_modules')
        (pkg / 'bin').mkdir()
        cli = pkg / 'bin/npm-cli.js'
        cli.write_text('reviewed cli')
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode='w:gz') as output:
            for path in sorted(pkg.rglob('*')):
                if path.is_file():
                    data = path.read_bytes()
                    member = tarfile.TarInfo('package/' + path.relative_to(pkg).as_posix())
                    member.size = len(data)
                    output.addfile(member, io.BytesIO(data))
        raw = archive.getvalue()
        (work / 'npm-qualified.tar').write_bytes(raw)
        spec = copy.deepcopy(self.spec)
        spec['copies']['npm'] = spec['copies'].pop('frontend')
        guard.enforce(pkg, 'npm', spec, apply=True)
        with mock.patch.object(build_ui.npm, 'artifact_record', return_value={'qualified_sha256': guard.sha(raw)}):
            build_ui.verify_npm(work, self.root, spec)
            cli.write_text('altered cli bypasses guard')
            with self.assertRaises(ValueError):
                build_ui.verify_npm(work, self.root, spec)
            cli.write_text('reviewed cli')
            (work / 'npm-qualified.tar').write_bytes(raw + b'changed')
            with self.assertRaises(ValueError):
                build_ui.verify_npm(work, self.root, spec)

    def test_unrecognized_parser_cannot_be_patched(self):
        with self.assertRaises(ValueError):
            guard.restricted(b'function parse() {}')

    def test_review_rejects_expiry_changed_inputs_and_unknown_advisory(self):
        (self.root / 'config').mkdir()
        today = datetime.now(timezone.utc).date()
        policy = {'schema_version': 1, 'advisory_id': guard.ADVISORY,
                  'reviewed_at': str(today), 'expires_at': str(today + timedelta(days=7)),
                  'bound_inputs_sha256': {'fixture': 'hash'}}
        path = self.root / 'config/picomatch-mitigation-review.json'
        with mock.patch.object(build_ui, 'bindings', return_value={'fixture': 'hash'}):
            path.write_text(json.dumps(policy))
            verifier.review(self.root)
            for changes in ({'expires_at': str(today - timedelta(days=1))},
                            {'expires_at': str(today + timedelta(days=32))},
                            {'bound_inputs_sha256': {}}, {'advisory_id': 'GHSA-new'}):
                path.write_text(json.dumps(dict(policy, **changes)))
                with self.assertRaises(ValueError):
                    verifier.review(self.root)

    def test_current_repository_review_binds_all_build_and_test_inputs(self):
        verifier.review(guard.ROOT)

    def test_only_exact_advisory_in_exclusive_build_scopes_can_be_mitigated(self):
        (self.root / 'config').mkdir()
        inv = self.root / 'config/release-dependencies.json'
        entries = [{'ecosystem': 'npm', 'name': 'picomatch', 'version': v, 'scope': s}
                   for v, s in [('4.0.4', 'build-tool-npm'), ('4.0.7', 'frontend-build')]]
        inv.write_text(json.dumps({'packages': entries}))
        item = {'package': {'ecosystem': 'npm', 'name': 'picomatch'}, 'version': '4.0.7',
                'advisory_id': guard.ADVISORY, 'classification': 'blocking'}
        report = {'results': [{'vulns': [{'id': guard.ADVISORY}, {'id': 'GHSA-new'}]}],
                  'applicability_review': {'classifications': [item, dict(item, advisory_id='GHSA-new')]}}
        raw = copy.deepcopy(report['results'])
        with mock.patch.object(verifier, 'review', return_value={'expires_at': '2026-12-01'}), \
                mock.patch.object(build_ui, 'node_version'), mock.patch.object(verifier, 'validate', return_value='hash'):
            self.assertEqual(verifier.apply(self.root, report, self.root/'online', self.root/'offline'), 1)
            self.assertEqual(report['blocking_matches'], 1)
            self.assertEqual(report['results'], raw)
            self.assertEqual(report['applicability_review']['classifications'][0]['classification'], 'mitigated_build_only')
            with self.assertRaises(ValueError):
                verifier.apply(self.root, report, self.root/'online', self.root/'online')
            inv.write_text(json.dumps({'packages': entries + [dict(entries[1], scope='operational-runtime')]}))
            with self.assertRaises(ValueError):
                verifier.apply(self.root, report, self.root/'online', self.root/'offline')

    def test_failed_or_missing_build_and_tampered_artifacts_fail(self):
        work = self.root/'work'
        work.mkdir()
        (work/'result.json').write_text(json.dumps({'status': 'failed'}))
        with mock.patch.object(build_ui, 'verify_npm', return_value=self.package), \
                mock.patch.object(guard, 'enforce', return_value=self.package), \
                mock.patch.object(guard, 'probe'), mock.patch.object(guard, 'load_spec', return_value={}):
            with self.assertRaises(ValueError):
                verifier.validate(self.root, work, 'online', 'node')
            (work/'result.json').unlink()
            with self.assertRaises(OSError):
                verifier.validate(self.root, work, 'online', 'node')
        # An artifact verification error must propagate, never accept JSON alone.
        with mock.patch.object(guard, 'load_spec', return_value={}), \
                mock.patch.object(build_ui, 'verify_npm', side_effect=ValueError('tampered')):
            with self.assertRaises(ValueError):
                verifier.validate(self.root, work, 'online', 'node')


if __name__ == '__main__':
    unittest.main()
