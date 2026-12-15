import datetime
import json
from pathlib import Path
import sys
import tempfile
import unittest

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
            row.update(status='pass', observed='verified', evidence=URL)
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
