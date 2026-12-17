"""Render the review summary or enforce an exact-artifact acceptance decision."""
import datetime
import json
import re
import sys
from pathlib import Path

from run_release_acceptance import POLICY, arguments, checks, ci_results, fingerprint, inspect_archive


def review_id(record):
    return fingerprint({k: v for k, v in record.items() if k != 'approval'})


def link(value):
    return isinstance(value, str) and re.fullmatch(r'https://[a-zA-Z0-9.-]+/\S+', value)


def filled(value):
    return isinstance(value, str) and bool(value.strip())


def blockers(record, build, ci):
    errors = []
    # Earlier records bind the same archive/source/files without the additive
    # versioned-inventory byte pin. Preserve their comparison and decision.
    comparable_build = dict(build)
    if 'package_inventory_sha256' not in record['build']:
        comparable_build.pop('package_inventory_sha256', None)
    if record['schema'] != 1 or record['build'] != comparable_build or build['policy_sha256'] != fingerprint(POLICY):
        errors.append('Artifact, source, schema or policy changed')
    today = datetime.datetime.now(datetime.timezone.utc).date()
    if datetime.date.fromisoformat(build['advisory_expires']) < today:
        errors.append('Dependency applicability review expired')
    if datetime.date.fromisoformat(build['mitigation_expires']) < today:
        errors.append('Picomatch mitigation review expired')
    if record['ci'] != ci or set(ci) != set(POLICY['ci']):
        errors.append('Refresh check runs for this commit')
    for name, result in ci.items():
        if not isinstance(result, list) or len(result) != 2 or result[0] != 'success' or not link(result[1]):
            errors.append('CI: ' + name)
    if set(record['checks']) != set(checks()):
        errors.append('Incomplete or unknown test matrix')
    if set(record['environments']) != set(POLICY['environments']):
        errors.append('Invalid environment list')
    for key, target in POLICY['environments'].items():
        env = record['environments'][key]
        if env['target'] != target:
            errors.append('Changed target ' + key)
        if any(row['status'] == 'pass' for name, row in record['checks'].items()
               if name.startswith(key + '/')):
            if (not re.fullmatch(str(target[2]) + r'(\.\d+){1,2}', env['os_version'])
                    or not all(filled(env[k]) for k in ('machine', 'browser', 'runtime'))):
                errors.append('Incomplete environment ' + key)
    deferred = []
    for name, expected in checks().items():
        row = record['checks'].get(name, {})
        state = row.get('status')
        if not filled(row.get('reviewer')):
            errors.append('Reviewer: ' + name)
        if (row.get('expected') != expected or not filled(row.get('observed'))
                or not link(row.get('evidence'))):
            errors.append('Evidence: ' + name)
        if state == 'deferred' and name not in POLICY['mandatory']:
            deferred.append(name)
            if (not all(filled(row.get(field)) for field in ('risk', 'mitigation', 'owner'))
                    or datetime.date.fromisoformat(row.get('expires') or '1970-01-01') <= datetime.date.today()):
                errors.append('Missing or expired exception: ' + name)
        elif state != 'pass':
            errors.append('Unresolved: ' + name)
    expected = 'accept-with-limitations' if deferred else 'accept'
    if record['decision'] != expected:
        errors.append('Decision must be ' + expected)
    approval = record['approval'] or {}
    if (approval.get('review_id') != review_id(record) or not link(approval.get('url'))
            or not filled(approval.get('role')) or approval.get('exceptions') != sorted(deferred)
            or not datetime.date.fromisoformat(record['collected']) <=
            datetime.date.fromisoformat(approval['date']) <= datetime.date.today()):
        errors.append('Explicit approval required for this record and all exceptions')
    return errors


def summary(record):
    build = record['build']
    print(f"## {build['tag']} · {record['decision']}")
    print(f"\nBuild `{build['build_sha']}` · SHA-256 `{build['sha256']}`")
    print(f"\nReview ID `{review_id(record)}`")
    print('\n| Check | Result | Reviewer | Observed | Evidence |\n|---|---|---|---|---|')
    for name, result in record['ci'].items():
        state, url = result if isinstance(result, list) else (result, '')
        print(f"| {name} | {state} | | | {url} |")
    for name, row in record['checks'].items():
        print(f"| {name} | {row['status']} | {row.get('reviewer') or 'Pending attribution'} | {row['observed']} | {row['evidence']} |")


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--report':
        summary(json.loads(Path(sys.argv[2]).read_text()))
    else:
        args = arguments()
        record = json.loads(args.record.read_text())
        build = inspect_archive(args.archive, args.sha, args.tag)
        errors = blockers(record, build, ci_results(args.ci, args.sha))
        if errors:
            sys.exit('Release blocked\n' + '\n'.join(errors))
        print('Approved review ID:', review_id(record))
