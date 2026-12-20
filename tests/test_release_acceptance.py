import datetime
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import run_release_acceptance as runner
import validate_release_acceptance as gate

URL = 'https://example.org/evidence'


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.build = dict(advisory_expires='2099-01-01', mitigation_expires='2099-01-01', sha256='a' * 64, build_sha='b' * 40,
                          policy_sha256=runner.fingerprint(runner.POLICY))
        self.ci = {name: ['success', URL] for name in runner.POLICY['ci']}
        self.record = runner.generate(self.build.copy(), self.ci.copy())
        for env in self.record['environments'].values():
            env.update(os_version=str(env['target'][2]) + '.1', machine='fixture',
                       browser='browser 1', runtime='runtime 1')
        for row in self.record['checks'].values():
            row.update(status='pass', observed='verified', evidence=URL, reviewer='fixture reviewer')
        self.record['decision'] = 'accept'
        self.approve()

    def approve(self, *exceptions):
        self.record['approval'] = dict(review_id=gate.review_id(self.record), url=URL,
                                       date=datetime.date.today().isoformat(),
                                       role='release manager', exceptions=list(exceptions))

    def errors(self):
        return gate.blockers(self.record, self.build, self.ci)

    def test_complete(self):
        self.assertEqual(len(self.record['checks']), 45)
        self.assertEqual(self.errors(), [])

    def test_each_check_requires_reviewer_even_with_fresh_approval(self):
        row = self.record['checks']['A/chat']
        for reviewer in (None, '', '   ', [], {}, 3, True):
            with self.subTest(reviewer=reviewer):
                row['reviewer'] = reviewer
                self.approve()
                self.assertIn('Reviewer: A/chat', self.errors())
        del row['reviewer']
        self.approve()
        self.assertIn('Reviewer: A/chat', self.errors())

    def test_changed_reviewer_voids_approval(self):
        self.record['checks']['A/chat']['reviewer'] = 'different reviewer'
        self.assertIn('Explicit approval required for this record and all exceptions', self.errors())

    def test_collector_leaves_reviewer_pending(self):
        record = runner.generate(self.build, self.ci)
        self.assertTrue(all(row['reviewer'] == '' for row in record['checks'].values()))
        self.assertEqual(record['decision'], 'reject')
        self.assertIsNone(record['approval'])

    def test_additive_inventory_pin_preserves_legacy_comparison(self):
        self.build['package_inventory_sha256'] = 'c' * 64
        self.assertEqual(self.errors(), [])
        self.record['decision'] = 'reject'
        self.record['approval'] = None
        self.assertTrue(self.errors())

    def test_inventory_pin_mismatch_blocks_even_with_fresh_approval(self):
        self.build['package_inventory_sha256'] = 'c' * 64
        self.record['build']['package_inventory_sha256'] = 'd' * 64
        self.approve()
        self.assertIn('Artifact, source, schema or policy changed', self.errors())

    def test_expired_build_review(self):
        self.build['mitigation_expires'] = '2020-01-01'
        self.record['build'] = self.build.copy()
        self.approve()
        self.assertTrue(self.errors())

    def test_new_record_rejected(self):
        self.record = runner.generate(self.build, self.ci)
        self.assertTrue(self.errors())

    def test_digest_mismatch_even_with_approval(self):
        self.record['build']['sha256'] = 'c' * 64
        self.approve()
        self.assertTrue(self.errors())

    def test_changed_evidence_voids_approval(self):
        self.record['checks']['A/chat']['observed'] = 'changed'
        self.assertTrue(self.errors())

    def test_dropped_check(self):
        del self.record['checks']['D/eject']
        self.approve()
        self.assertTrue(self.errors())

    def test_bad_environment(self):
        self.record['environments']['B']['os_version'] = '26.0'
        self.approve()
        self.assertTrue(self.errors())

    def test_no_evidence(self):
        self.record['checks']['C/login']['evidence'] = ''
        self.approve()
        self.assertTrue(self.errors())

    def test_failure_cannot_be_waived(self):
        self.record['checks']['D/index']['status'] = 'fail'
        self.approve()
        self.assertTrue(self.errors())

    def test_exception_explicit_and_expiring(self):
        row = self.record['checks']['A/clean']
        row.update(status='deferred', risk='unknown setup', mitigation='limit rollout',
                   owner='QA', expires='2099-01-01')
        self.record['decision'] = 'accept-with-limitations'
        self.approve()
        self.assertTrue(self.errors())
        self.approve('A/clean')
        self.assertEqual(self.errors(), [])
        row['expires'] = '2020-01-01'
        self.approve('A/clean')
        self.assertTrue(self.errors())

    def test_license_not_waivable(self):
        self.record['checks']['licenses'].update(status='deferred', risk='unknown',
            mitigation='review', owner='QA', expires='2099-01-01')
        self.record['decision'] = 'accept-with-limitations'
        self.approve('licenses')
        self.assertTrue(self.errors())

    def test_missing_ci(self):
        self.ci['ui'] = 'missing'
        self.record['ci'] = self.ci
        self.approve()
        self.assertTrue(self.errors())

    def test_updater_and_browser_session_jobs_are_required_and_cannot_be_waived(self):
        for name in ('beta-updater (ubuntu-24.04)', 'beta-updater (macos-15)',
                     'Packaged browser session tests'):
            self.assertIn(name, runner.POLICY['ci'])
            for state in ('missing', 'pending', 'failure', 'cancelled', 'skipped'):
                with self.subTest(name=name, state=state):
                    self.setUp()
                    self.ci[name] = [state, URL]
                    self.record['ci'] = self.ci.copy()
                    self.approve()
                    self.assertIn('CI: ' + name, self.errors())
            with self.subTest(name=name, state='absent'):
                self.setUp()
                del self.ci[name]
                self.record['ci'] = self.ci.copy()
                self.approve()
                self.assertIn('Refresh check runs for this commit', self.errors())

    def test_pre_updater_policy_cannot_reuse_approval(self):
        old_policy = copy.deepcopy(runner.POLICY)
        old_policy['ci'] = [name for name in old_policy['ci']
                            if not name.startswith('beta-updater (')]
        self.record['build']['policy_sha256'] = runner.fingerprint(old_policy)
        self.approve()
        self.assertIn('Artifact, source, schema or policy changed', self.errors())

    def test_pre_browser_session_policy_cannot_reuse_approval(self):
        old_policy = copy.deepcopy(runner.POLICY)
        old_policy['ci'].remove('Packaged browser session tests')
        self.record['build']['policy_sha256'] = runner.fingerprint(old_policy)
        self.approve()
        self.assertIn('Artifact, source, schema or policy changed', self.errors())

    def test_wrong_commit_or_app_and_newer_failure(self):
        run = dict(name='ui', app={'id': 15368}, id=1, html_url=URL,
                   head_sha='abc', conclusion='success')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'ci.json'
            path.write_text(json.dumps(dict(check_runs=[run, dict(run, id=2, conclusion='failure'),
                dict(run, id=3, app={'id': 1}), dict(run, id=4, head_sha='other')])))
            self.assertEqual(runner.ci_results(path, 'abc')['ui'][0], 'failure')
            self.assertEqual(runner.ci_results(path, 'absent')['ui'], 'missing')

    def test_sidecar_mismatch_before_archive_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'kit.tar.gz'
            path.write_bytes(b'fixture')
            Path(str(path) + '.sha256').write_text('bad')
            with self.assertRaisesRegex(ValueError, 'Sidecar'):
                runner.inspect_archive(path, 'a' * 40, 'v1')


class AcceptanceInventoryConsumptionTests(unittest.TestCase):
    """Exercise the acceptance consumer against an independent verifier result."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.archive = self.root / 'kit.tar.gz'
        self.archive.write_bytes(b'independently verified archive fixture')
        self.digest = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        Path(str(self.archive) + '.sha256').write_text(f'{self.digest}  kit.tar.gz\n')
        self.sha = 'a' * 40
        self.files = {name: b'fixture bytes' for name in (
            'docs/releases/v1.md', 'frontend/dist/THIRD_PARTY_NOTICES.txt',
            'manual/THIRD-PARTY-NOTICES.txt', 'schemas/product/UNICODE-LICENSE.txt',
            'config/map-gazetteer.json')}
        for name in ('picomatch-mitigation-review', 'dependency-advisory-review'):
            self.files[f'config/{name}.json'] = b'{"expires_at":"2099-01-01"}'
        self.metadata = {name: {'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}
                         for name, raw in self.files.items()}
        self.info = {'files':self.metadata, 'sha256':self.digest, 'local_path_review':[]}
        self.inventory = runner.package_inventory.build(files=self.metadata,
            archive={'name':self.archive.name, 'bytes':self.archive.stat().st_size, 'sha256':self.digest},
            source_commit=self.sha, package_version='v1')
        self.raw = None

    def git(self, *args):
        if args[:2] == ('cat-file', '-t'):
            return b'commit'
        if args[0] == 'ls-tree':
            return b''.join(f'100644 blob {name}\t{name}\0'.encode() for name in self.files)
        if args[:2] == ('cat-file', 'blob'):
            return self.files[args[2]]
        raise AssertionError(args)

    def inspect(self, mutate=None, missing=False):
        def verify(path, output, **kwargs):
            self.assertEqual(kwargs['source_commit'], self.sha)
            self.assertEqual(kwargs['package_version'], 'v1')
            value = copy.deepcopy(self.inventory)
            if mutate:
                mutate(value)
            self.raw = runner.package_inventory.dumps(value).encode()
            if not missing:
                (output / 'package-inventory.json').write_bytes(self.raw)
            return copy.deepcopy(self.info)
        blobs = b''.join(f'{name} blob {len(raw)}\n'.encode() + raw + b'\n'
                         for name, raw in self.files.items())
        with patch.object(runner.rc, 'verify', side_effect=verify), patch.object(runner.rc, 'REQUIRED', set()), \
                patch.object(runner, 'git', side_effect=self.git), \
                patch.object(runner.subprocess, 'check_output', return_value=blobs):
            return runner.inspect_archive(self.archive, self.sha, 'v1')

    def test_generated_inventory_is_consumed_and_exact_bytes_pinned(self):
        build = self.inspect()
        self.assertEqual(build['package_inventory_sha256'], hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(build['inventory_sha256'], runner.fingerprint(self.metadata))

    def test_missing_versioned_inventory_rejected(self):
        with self.assertRaises(FileNotFoundError):
            self.inspect(missing=True)

    def test_valid_but_conflicting_inventory_rejected(self):
        changes = {
            'package': lambda v: v.update(package_id='other-package'),
            'version': lambda v: v.update(package_version='v2'),
            'source': lambda v: v.update(source_commit='b' * 40),
            'archive-name': lambda v: v['archive'].update(name='other.tar.gz'),
            'archive-size': lambda v: v['archive'].update(bytes=1),
            'archive-digest': lambda v: v['archive'].update(sha256='b' * 64),
            'missing-file': lambda v: v['files'].pop(),
            'file-digest': lambda v: v['files'][0].update(sha256='c' * 64),
        }
        for name, mutate in changes.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.inspect(mutate)


class DistributionWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workflow = (ROOT / '.github/workflows/release-acceptance.yml').read_text()
        cls.job = workflow.split('\n  distribution:\n', 1)[1]

    def step(self, name):
        return self.job.split('      - name: ' + name + '\n', 1)[1].split('\n      - ', 1)[0]

    def test_distribution_credential_boundaries(self):
        permissions = self.job.split('    permissions:\n', 1)[1].split('\n    runs-on:', 1)[0]
        self.assertEqual(permissions.strip(), 'checks: read')
        self.assertIn("if: github.event_name == 'workflow_dispatch'", self.job)
        self.assertLess(self.job.index('Verify release credential'), self.job.index('actions/checkout'))
        self.assertIn('token: ${{ secrets.RELEASE_READ_TOKEN }}', self.job)
        self.assertIn('persist-credentials: false', self.job)
        candidate = self.step('Retrieve candidate and verify release branch rules')
        self.assertIn('GH_TOKEN: ${{ secrets.RELEASE_READ_TOKEN }}', candidate)
        self.assertIn('gh release download', candidate)
        self.assertIn('/rules/branches/release', candidate)
        checks = self.step('Read CI checks for the exact tag commit')
        self.assertIn('GH_TOKEN: ${{ github.token }}', checks)
        self.assertEqual(self.job.count('github.token'), 1)
        self.assertNotIn('RELEASE_READ_TOKEN', checks)
        self.assertIn('/commits/$BUILD_SHA/check-runs', checks)
        self.assertEqual(self.job.count('/check-runs'), 1)
        self.assertIn('vars.APPROVED_RELEASE_REVIEW_ID', self.job)

    def test_dispatch_and_rerun_require_publisher(self):
        guard = self.step('Require the reviewed branch and publisher').split('run: |', 1)[1]
        env = dict(GITHUB_REF='refs/heads/release', GITHUB_ACTOR='arelis-offlink',
                   GITHUB_TRIGGERING_ACTOR='arelis-offlink', TAG='v1', RECORD_FILE='acceptance.json')
        for key in (None, 'GITHUB_REF', 'GITHUB_ACTOR', 'GITHUB_TRIGGERING_ACTOR'):
            with self.subTest(key=key):
                result = subprocess.run(['bash', '-ec', guard], env={**env, **({key: 'other'} if key else {})})
                self.assertEqual(result.returncode == 0, key is None)

    def test_release_secret_requires_correct_owner(self):
        step = self.step('Verify release credential before checkout')
        self.assertIn('GH_TOKEN: ${{ secrets.RELEASE_READ_TOKEN }}', step)
        script = 'gh() { echo "$LOGIN"; }\n' + step.split('run: |', 1)[1]
        for token, login, allowed in [('fixture', 'arelis-offlink', True), ('fixture', 'other', False),
                                      ('', 'arelis-offlink', False)]:
            with self.subTest(login=login, allowed=allowed):
                result = subprocess.run(['bash', '-ec', script], env=dict(GH_TOKEN=token, LOGIN=login))
                self.assertEqual(result.returncode == 0, allowed)
