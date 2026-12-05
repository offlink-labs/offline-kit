"""Fail-closed validation of current, enforced build-only Picomatch evidence."""
from datetime import date, datetime, timezone
import json
from pathlib import Path
import shutil

import build_ui
import picomatch_guard as guard


def review(root):
    policy = json.loads((root / 'config/picomatch-mitigation-review.json').read_text())
    start, end = date.fromisoformat(policy['reviewed_at']), date.fromisoformat(policy['expires_at'])
    today = datetime.now(timezone.utc).date()
    if not start <= today <= end or not 0 <= (end - start).days <= 31:
        raise ValueError('Picomatch mitigation review expired')
    if policy.get('schema_version') != 1 or policy.get('advisory_id') != guard.ADVISORY:
        raise ValueError('Unknown Picomatch mitigation review')
    if policy.get('bound_inputs_sha256') != build_ui.bindings(root):
        raise ValueError('Picomatch mitigation build inputs changed')
    return policy


def validate(root, work, mode, node):
    work = Path(work)
    if any(p.is_symlink() for p in (work, *work.parents)):
        raise ValueError('Linked build evidence')
    for name in ('npm-qualified.tar', 'result.json'):
        if (work / name).is_symlink():
            raise ValueError('Linked build artifact')
    spec = guard.load_spec(root)
    guard.probe(node, build_ui.verify_npm(work, root, spec), root)
    guard.probe(node, guard.enforce(root / 'frontend', 'frontend', spec), root)
    evidence = json.loads((work / 'result.json').read_text())
    modes = ['review', 'screen-review'] if mode == 'online' else []
    cli = str(work / 'npm/package/bin/npm-cli.js')
    install = [cli, 'ci', '--ignore-scripts'] + (['--offline'] if mode == 'offline' else []) + ['--no-audit', '--no-fund']
    commands = [install, [cli, 'run', 'build']]
    commands += [[str(root / 'frontend/node_modules/vite/bin/vite.js'), 'build', '--mode', value] for value in modes]
    reach = evidence.get('reachability', {})
    if (evidence.get('schema_version') != 1 or evidence.get('mode') != mode or
            evidence.get('status') != 'passed' or evidence.get('review_modes') != modes or
            evidence.get('bound_inputs_sha256') != build_ui.bindings(root) or
            evidence.get('commands') != [{'command': c, 'exit_code': 0} for c in commands] or
            (mode == 'online' and evidence.get('fresh_empty_cache') is not True) or
            reach.get('calls') != [] or type(reach.get('loads')) is not int or reach['loads'] < 1 or
            not {'minimatch.Minimatch', 'minimatch.minimatch', 'glob.glob'} <= set(reach.get('positive_controls', []))):
        raise ValueError('Missing successful enforced build evidence')
    return guard.sha((work / 'result.json').read_bytes())


def apply(root, report, online, offline):
    root = Path(root).resolve()
    policy = review(root)
    node = shutil.which('node')
    build_ui.node_version(node, root)
    if Path(online).resolve() == Path(offline).resolve():
        raise ValueError('Separate online and offline builds are required')
    hashes = {mode: validate(root, Path(path).absolute(), mode, node)
              for mode, path in [('online', online), ('offline', offline)]}
    inventory = json.loads((root / 'config/release-dependencies.json').read_text())
    expected = {'4.0.4': {'build-tool-npm'}, '4.0.7': {'frontend-build'}}
    for version, scopes in expected.items():
        actual = {p['scope'] for p in inventory['packages']
                  if p.get('ecosystem') == 'npm' and p.get('name') == 'picomatch' and p.get('version') == version}
        if actual != scopes:
            raise ValueError('Picomatch mitigation cannot cover runtime or unknown scopes')
    classifications = report['applicability_review']['classifications']
    for item in classifications:
        if (item['package'] == {'ecosystem': 'npm', 'name': 'picomatch'} and
                item['version'] in expected and item['advisory_id'] == guard.ADVISORY):
            item['classification'] = 'mitigated_build_only'
    report['picomatch_mitigation'] = {'advisory_id': guard.ADVISORY,
        'expires_at': policy['expires_at'], 'build_report_sha256': hashes,
        'restriction': 'All parenthesized glob inputs rejected before parser compilation; exact verified build artifacts only'}
    report['blocking_matches'] = sum(c['classification'] == 'blocking' for c in classifications)
    if report['blocking_matches'] == 0:
        report['status'] = 'no_applicable_advisories_with_verified_build_mitigation'
    return int(bool(report['blocking_matches']))
