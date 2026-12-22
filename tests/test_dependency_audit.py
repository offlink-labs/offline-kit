"""Advisory audit fails closed; no test contacts an external service."""
import contextlib
import importlib.util
import io
import json
import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
import ssl
import tempfile
import unittest
from unittest import mock
from urllib.error import URLError

SOURCE = Path(__file__).resolve().parents[1] / 'scripts/audit_dependencies.py'
spec = importlib.util.spec_from_file_location('fixture_dependency_audit', SOURCE)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class Response(io.BytesIO):
    status = 200
    def geturl(self):
        return audit.ENDPOINT


class DependencyAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'frontend').mkdir()
        (self.root / 'config').mkdir()
        (self.root / audit.INPUTS[0]).write_text(json.dumps({'lockfileVersion': 3, 'packages': {
            '': {'name': 'private-project-name'},
            'node_modules/react': {'version': '1.2.3'},
            'node_modules/example/node_modules/react': {'version': '1.2.3'},
        }}))
        (self.root / audit.INPUTS[1]).write_text('# fixture\nfastapi==1.2.3 \\\n  --hash=sha256:' + 'a' * 64 + '\n')
        (self.root / audit.INPUTS[2]).write_text(json.dumps({'schema_version': 1, 'packages': [
            {'ecosystem': 'PyPI', 'name': 'FastAPI', 'version': '1.2.3',
             'scope': 'runtime', 'license': 'MIT', 'private_extra': 'must not transmit'},
        ]}))

    def response(self, data):
        return Response(json.dumps(data).encode())

    def add_wordnet_data(self):
        record = {
            'ecosystem': 'lexical-data', 'name': 'princeton-wordnet-nouns', 'version': '3.0',
            'scope': 'optional-runtime-data', 'license': 'WordNet',
            'license_source': 'https://wordnet.princeton.edu/license-and-commercial-use',
            'notice': 'docs/third-party/WordNet-LICENSE.txt',
            'notice_sha256': '49b6785d639f9f5b7e8ffc84aed2708c337e57f77d2f3b15cc78a0cc730b7fe9',
        }
        notice = self.root / record['notice']
        notice.parent.mkdir(parents=True)
        notice.write_bytes((SOURCE.parents[1] / record['notice']).read_bytes())
        path = self.root / audit.INPUTS[2]
        runtime = json.loads(path.read_text())
        runtime['packages'].append(record)
        path.write_text(json.dumps(runtime))
        return record

    def test_verified_wordnet_data_is_excluded_without_skipping_registry_audit_or_review(self):
        self.make_policy()
        self.add_wordnet_data()
        report, status = self.reviewed_audit()
        self.assertEqual(status, 0)
        self.assertEqual(report['advisory_matches'], 1)
        self.assertEqual(report['blocking_matches'], 0)
        self.assertEqual({q['package']['name'] for q in report['queries']},
                         {'fastapi', 'react', 'minimatch'})
        self.assertIn('WordNet noun data excluded', report['scope'])
        report, status = self.reviewed_audit(additional='GHSA-new-unreviewed')
        self.assertEqual(status, 1)
        self.assertEqual(report['blocking_matches'], 1)

    def test_unknown_ecosystems_and_modified_lexical_records_fail_in_both_paths(self):
        self.make_policy()
        self.add_wordnet_data()
        report, status = self.reviewed_audit()
        self.assertEqual(status, 0)
        path = self.root / audit.INPUTS[2]
        original = path.read_text()
        changes = {'ecosystem': 'unknown-data', 'name': 'unreviewed-dataset',
                   'version': '3.1', 'scope': 'runtime', 'license': 'MIT',
                   'license_source': 'https://example.invalid/',
                   'notice': '../outside.txt', 'notice_sha256': 'a' * 64,
                   'extra_field': 'unreviewed'}
        for field, value in changes.items():
            with self.subTest(field=field):
                runtime = json.loads(original)
                runtime['packages'][-1][field] = value
                path.write_text(json.dumps(runtime))
                with mock.patch.object(audit, 'urlopen', side_effect=AssertionError('network attempted')):
                    failed, status = audit.audit(self.root, online=True)
                self.assertEqual(status, 2)
                self.assertEqual(failed['status'], 'incomplete')
                # Exercise apply_review independently, with its input-hash guard satisfied.
                report['input_sha256'][audit.INPUTS[2]] = hashlib.sha256(path.read_bytes()).hexdigest()
                with self.assertRaises(audit.AuditError):
                    audit.apply_review(self.root, report, self.policy_path)

    def test_wordnet_notice_must_remain_present_intact_and_confined(self):
        self.make_policy()
        record = self.add_wordnet_data()
        report, status = self.reviewed_audit()
        self.assertEqual(status, 0)
        notice = self.root / record['notice']
        with tempfile.TemporaryDirectory() as external:
            outside = Path(external) / 'notice.txt'
            outside.write_bytes(notice.read_bytes())
            for mode in ('changed', 'missing', 'escaped'):
                with self.subTest(mode=mode):
                    if notice.exists() or notice.is_symlink():
                        notice.unlink()
                    if mode == 'changed':
                        notice.write_text('changed notice')
                    elif mode == 'escaped':
                        notice.symlink_to(outside)
                    with mock.patch.object(audit, 'urlopen', side_effect=AssertionError('network attempted')):
                        failed, status = audit.audit(self.root, online=True)
                    self.assertEqual(status, 2)
                    self.assertEqual(failed['status'], 'incomplete')
                    with self.assertRaises((audit.AuditError, OSError)):
                        audit.apply_review(self.root, report, self.policy_path)

    def test_inventory_deduplicates_and_only_sends_public_package_coordinates(self):
        inputs, queries = audit.inventory(self.root)
        self.assertEqual(len(inputs), 3)
        self.assertEqual(len(queries), 2)
        self.assertEqual(queries[0], {'package': {'ecosystem': 'PyPI', 'name': 'fastapi'}, 'version': '1.2.3'})
        with mock.patch.object(audit, 'urlopen', return_value=self.response({'results': [{}, {}]})) as send:
            report, status = audit.audit(self.root, online=True)
        self.assertEqual(status, 0)
        self.assertEqual(report['status'], 'no_known_advisories')
        self.assertTrue(report['checked_at_utc'].endswith('+00:00'))
        request = send.call_args.args[0]
        self.assertEqual(json.loads(request.data), {'queries': queries})
        self.assertNotIn(b'private', request.data)
        self.assertNotIn(b'must not transmit', request.data)
        context = send.call_args.kwargs['context']
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_network_requires_explicit_online_flag(self):
        with mock.patch.object(audit, 'urlopen', side_effect=AssertionError('network attempted')):
            report, status = audit.audit(self.root)
        self.assertEqual(status, 2)
        self.assertEqual(report['status'], 'incomplete')
        self.assertIn('--online', report['error'])

    def test_known_advisory_is_nonzero_and_preserved(self):
        data = {'results': [{'vulns': [{'id': 'GHSA-fixture-1234', 'modified': '2026-11-13T00:00:00Z'}]}, {}]}
        with mock.patch.object(audit, 'urlopen', return_value=self.response(data)):
            report, status = audit.audit(self.root, online=True)
        self.assertEqual(status, 1)
        self.assertEqual(report['advisory_matches'], 1)
        self.assertEqual(report['results'], data['results'])

    def test_malformed_missing_and_paginated_results_fail_closed(self):
        cases = [[], {}, {'error': 'unavailable'}, {'results': []}, {'results': [{}, {}, {}]},
                 {'results': [None, {}]}, {'results': [{'error': 'partial'}, {}]},
                 {'results': [{'next_page_token': 'more'}, {}]},
                 {'results': [{'next_page_token': 0}, {}]},
                 {'results': [{'vulns': None}, {}]},
                 {'results': [{'vulns': [{}]}, {}]}]
        for data in cases:
            with self.subTest(data=data), mock.patch.object(audit, 'urlopen', return_value=self.response(data)):
                report, status = audit.audit(self.root, online=True)
                self.assertEqual(status, 2)
                self.assertEqual(report['status'], 'incomplete')

    def test_network_error_is_incomplete_and_does_not_leak_error_details(self):
        with mock.patch.object(audit, 'urlopen', side_effect=URLError('private error URL token')):
            report, status = audit.audit(self.root, online=True)
        self.assertEqual(status, 2)
        self.assertNotIn('private', json.dumps(report))

    def test_oversized_response_is_rejected(self):
        with mock.patch.object(audit, 'urlopen', return_value=Response(b'x' * (audit.MAX_BYTES + 1))):
            report, status = audit.audit(self.root, online=True)
        self.assertEqual(status, 2)
        self.assertIn('size limit', report['error'])

    def test_redirect_or_non_success_status_is_rejected(self):
        for url, status_code in [('https://example.invalid/', 200), (audit.ENDPOINT, 503)]:
            response = self.response({'results': [{}, {}]})
            response.status = status_code
            response.geturl = lambda: url
            with mock.patch.object(audit, 'urlopen', return_value=response):
                report, status = audit.audit(self.root, online=True)
            self.assertEqual(status, 2)

    def test_unpinned_requirements_fail_before_network(self):
        for text in ('fastapi>=1.0', '-r other.txt', 'fastapi @ https://example.invalid/a.whl', 'fastapi==1.*'):
            (self.root / audit.INPUTS[1]).write_text(text)
            with self.subTest(text=text), mock.patch.object(audit, 'urlopen', side_effect=AssertionError('network attempted')):
                report, status = audit.audit(self.root, online=True)
                self.assertEqual(status, 2)

    def test_missing_input_is_incomplete(self):
        (self.root / audit.INPUTS[2]).unlink()
        with mock.patch.object(audit, 'urlopen', side_effect=AssertionError('network attempted')):
            report, status = audit.audit(self.root, online=True)
        self.assertEqual(status, 2)

    def test_batch_partial_failure_is_not_reported_clean(self):
        with mock.patch.object(audit, 'BATCH_SIZE', 1), mock.patch.object(audit, 'urlopen',
                side_effect=[self.response({'results': [{}]}), URLError('second batch failed')]):
            report, status = audit.audit(self.root, online=True)
        self.assertEqual(status, 2)
        self.assertEqual(report['status'], 'incomplete')
        self.assertEqual(report['results'], [{}])

    def test_cli_saves_incomplete_result_without_network(self):
        destination = self.root / 'evidence/result.json'
        output = io.StringIO()
        with contextlib.redirect_stdout(output), mock.patch.object(audit, 'urlopen', side_effect=AssertionError('network attempted')):
            status = audit.main(['--root', str(self.root), '--output', str(destination)])
        self.assertEqual(status, 2)
        self.assertEqual(json.loads(destination.read_text())['status'], 'incomplete')
        summary = json.loads(output.getvalue())
        self.assertEqual(summary['status'], 'incomplete')
        self.assertIn('--online', summary['error'])
        self.assertEqual(list(destination.parent.iterdir()), [destination])

    def test_cli_file_summary_preserves_success_and_blocking_exit_codes(self):
        for status in (0, 1):
            with self.subTest(status=status):
                report = {'status': 'advisories_found' if status else 'no_known_advisories',
                          'advisory_matches': status, 'blocking_matches': status,
                          'results': [{'fixture': 'full report only'}]}
                output = io.StringIO()
                destination = self.root / 'result.json'
                with contextlib.redirect_stdout(output), mock.patch.object(audit, 'audit', return_value=(report, status)):
                    self.assertEqual(audit.main(['--output', str(destination)]), status)
                self.assertEqual(json.loads(destination.read_text()), report)
                self.assertEqual(json.loads(output.getvalue()), {key: report[key] for key in
                                 ('status', 'advisory_matches', 'blocking_matches')})

    def test_repository_review_bindings_match_checked_in_inputs(self):
        root = SOURCE.parents[1]
        policy = json.loads((root / 'config/dependency-advisory-review.json').read_text())
        self.assertEqual(set(policy['bound_inputs_sha256']), set(audit.POLICY_INPUTS))
        for name, digest in policy['bound_inputs_sha256'].items():
            with self.subTest(path=name):
                self.assertEqual(hashlib.sha256((root / name).read_bytes()).hexdigest(), digest,
                                 'Build inputs changed: review advisory reachability before refreshing the binding')

    def make_policy(self):
        (self.root / 'frontend/package.json').write_text(json.dumps({
            'packageManager': 'npm@11.21.2', 'scripts': {'build': 'tsc --noEmit && vite build'}}))
        (self.root / 'frontend/.node-version').write_text('22.23.5\n')
        (self.root / '.github/workflows').mkdir(parents=True)
        (self.root / '.github/workflows/ui-tests.yml').write_text('reviewed fixture workflow')
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts/prepare_npm_ci.py').write_text('reviewed fixture bootstrap helper')
        runtime = json.loads((self.root / audit.INPUTS[2]).read_text())
        runtime['packages'].append({'ecosystem': 'npm', 'name': 'minimatch',
                                    'version': '10.2.5', 'scope': 'build-tool-npm'})
        (self.root / audit.INPUTS[2]).write_text(json.dumps(runtime))
        record = {'id': 'npm-cli', 'version': '11.21.2',
                  'path': 'installers/staged/npm-11.21.2.tgz', 'sha256_local': 'a' * 64}
        for name in ('config/provisioning.json', 'config/provisioning-m1.json'):
            (self.root / name).write_text(json.dumps({'artifacts': [record]}))
        inputs = {name: hashlib.sha256((self.root / name).read_bytes()).hexdigest() for name in audit.POLICY_INPUTS}
        executions = {}
        for mode in ('offline', 'online'):
            ci = ['npm', 'ci', '--ignore-scripts'] + (['--offline'] if mode == 'offline' else []) + ['--no-audit', '--no-fund']
            executions[mode] = {'observed_instrumented_calls': [],
                'observed_glob_minimatch_module_loads': 2,
                'positive_control_kinds': ['glob.glob', 'Minimatch', 'minimatch.minimatch'],
                'fresh_empty_cache': mode == 'online',
                'commands': [{'command': ci, 'exit_code': 0},
                             {'command': ['npm', 'run', 'build'], 'exit_code': 0}]}
        proof = {'npm': '11.21.2', 'node': '22.23.5', 'executions': executions,
                 'frontend_inputs_sha256': {name: inputs['frontend/' + name] for name in ('package.json', 'package-lock.json')}}
        (self.root / 'proof.json').write_text(json.dumps(proof))
        callpath = {'package': 'minimatch@10.2.5', 'advisory_id': 'GHSA-g3hv-75wg-m249',
                    'npm_archive_sha256': 'a' * 64,
                    'reviewed_commands': {
                        mode: [entry['command'] for entry in run['commands']]
                        for mode, run in executions.items()}}
        (self.root / 'callpath.json').write_text(json.dumps(callpath))
        today = datetime.now(timezone.utc).date()
        self.policy = {'schema_version': 1, 'scope': 'build-tool-npm',
            'reviewed_at': today.isoformat(), 'expires_at': (today + timedelta(days=30)).isoformat(),
            'bound_inputs_sha256': inputs,
            'tool': {'name': 'npm', 'version': '11.21.2', 'artifact_path': record['path'], 'artifact_sha256': 'a' * 64},
            'evidence': {'path': 'proof.json', 'sha256': hashlib.sha256((self.root / 'proof.json').read_bytes()).hexdigest()},
            'reviews': [{'ecosystem': 'npm', 'name': 'minimatch', 'version': '10.2.5',
                         'advisory_id': 'GHSA-g3hv-75wg-m249', 'classification': 'reviewed_unreachable',
                         'rationale': 'Exact fixture command does not invoke the affected API',
                         'callpath_evidence': {'path': 'callpath.json',
                             'sha256': hashlib.sha256((self.root / 'callpath.json').read_bytes()).hexdigest()}}]}
        self.policy_path = self.root / 'policy.json'
        self.save_policy()

    def save_policy(self):
        self.policy_path.write_text(json.dumps(self.policy))

    def reviewed_audit(self, additional=None, policy=True):
        _, queries = audit.inventory(self.root)
        results = []
        for query in queries:
            if query['package']['name'] == 'minimatch':
                vulns = [{'id': 'GHSA-g3hv-75wg-m249'}]
                if additional:
                    vulns.append({'id': additional})
                results.append({'vulns': vulns})
            else:
                results.append({})
        with mock.patch.object(audit, 'urlopen', return_value=self.response({'results': results})):
            return audit.audit(self.root, online=True, policy=self.policy_path if policy else None)

    def test_review_requires_both_exact_command_paths_and_detection(self):
        self.make_policy()
        original = (self.root / 'proof.json').read_text()
        mutations = [
            lambda p: p['executions'].pop('online'),
            lambda p: p['executions']['online']['commands'][0]['command'].insert(3, '--offline'),
            lambda p: p['executions']['online'].update(fresh_empty_cache=False),
            lambda p: p['executions']['online'].update(observed_instrumented_calls=[{'kind': 'glob.glob'}]),
            lambda p: p['executions']['online'].update(positive_control_kinds=[]),
            lambda p: p['executions']['offline']['commands'][1].update(exit_code=1),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                proof = json.loads(original)
                mutate(proof)
                (self.root / 'proof.json').write_text(json.dumps(proof))
                self.policy['evidence']['sha256'] = hashlib.sha256((self.root / 'proof.json').read_bytes()).hexdigest()
                self.save_policy()
                report, status = self.reviewed_audit()
                self.assertEqual(status, 2)
                self.assertEqual(report['status'], 'incomplete')

    def test_review_retains_raw_matches_and_raw_mode_still_blocks(self):
        self.make_policy()
        report, status = self.reviewed_audit()
        self.assertEqual(status, 0)
        self.assertEqual(report['advisory_matches'], 1)
        self.assertEqual(report['blocking_matches'], 0)
        self.assertEqual(report['status'], 'no_applicable_advisories_with_reviewed_tool_matches')
        self.assertTrue(any(row.get('vulns') for row in report['results']))
        report, status = self.reviewed_audit(policy=False)
        self.assertEqual(status, 1)
        self.assertEqual(report['status'], 'advisories_found')

    def test_expired_review_and_changed_inputs_fail_closed(self):
        self.make_policy()
        today = datetime.now(timezone.utc).date()
        self.policy['reviewed_at'] = (today - timedelta(days=31)).isoformat()
        self.policy['expires_at'] = (today - timedelta(days=1)).isoformat()
        self.save_policy()
        self.assertEqual(self.reviewed_audit()[1], 2)
        self.policy['reviewed_at'] = today.isoformat()
        self.policy['expires_at'] = (today + timedelta(days=30)).isoformat()
        self.save_policy()
        with (self.root / '.github/workflows/ui-tests.yml').open('a') as stream:
            stream.write('changed')
        report, status = self.reviewed_audit()
        self.assertEqual(status, 2)
        self.assertIn('inputs changed', report['error'])

    def test_review_cannot_cover_same_dependency_in_runtime_scope(self):
        self.make_policy()
        runtime = json.loads((self.root / audit.INPUTS[2]).read_text())
        runtime['packages'].append({'ecosystem': 'npm', 'name': 'minimatch',
                                    'version': '10.2.5', 'scope': 'runtime'})
        (self.root / audit.INPUTS[2]).write_text(json.dumps(runtime))
        report, status = self.reviewed_audit()
        self.assertEqual(status, 2)
        self.assertIn('exclusive npm build-tool', report['error'])

    def test_new_advisory_remains_blocking(self):
        self.make_policy()
        report, status = self.reviewed_audit(additional='GHSA-new-unreviewed')
        self.assertEqual(status, 1)
        self.assertEqual(report['blocking_matches'], 1)
        self.assertEqual(report['advisory_matches'], 2)

    def test_changed_tool_artifact_or_proof_fails_closed(self):
        self.make_policy()
        original = (self.root / 'config/provisioning.json').read_text()
        manifest = json.loads(original)
        manifest['artifacts'][0]['sha256_local'] = 'b' * 64
        (self.root / 'config/provisioning.json').write_text(json.dumps(manifest))
        self.assertEqual(self.reviewed_audit()[1], 2)
        (self.root / 'config/provisioning.json').write_text(original)
        (self.root / 'proof.json').write_text('{}')
        self.assertEqual(self.reviewed_audit()[1], 2)

    def test_changed_or_mismatched_callpath_evidence_fails_closed(self):
        self.make_policy()
        original = (self.root / 'callpath.json').read_text()
        (self.root / 'callpath.json').write_text('{}')
        self.assertEqual(self.reviewed_audit()[1], 2)
        callpath = json.loads(original)
        callpath['reviewed_commands']['online'][0].append('--unreviewed')
        (self.root / 'callpath.json').write_text(json.dumps(callpath))
        self.policy['reviews'][0]['callpath_evidence']['sha256'] = hashlib.sha256(
            (self.root / 'callpath.json').read_bytes()).hexdigest()
        self.save_policy()
        self.assertEqual(self.reviewed_audit()[1], 2)

    def test_changed_npm_bootstrap_helper_invalidates_review(self):
        self.make_policy()
        (self.root / 'scripts/prepare_npm_ci.py').write_text('unreviewed helper')
        report, status = self.reviewed_audit()
        self.assertEqual(status, 2)
        self.assertIn('inputs changed', report['error'])


if __name__ == '__main__':
    unittest.main()
