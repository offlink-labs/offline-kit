#!/usr/bin/env python3
"""Validate the reviewed data inventory and render its deterministic reference.

Read-only by default. --write only updates the generated Markdown file.
This is structural/source verification, not a filesystem or traffic tracer.
"""
import argparse
import ast
import importlib.util
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = 'config/data-ownership.json'
DOCUMENT = 'docs/reference/DATA_OWNERSHIP.md'
CLASSIFICATIONS = {'shipped', 'user-owned', 'rebuildable', 'temporary', 'container'}
SCOPES = {'workspace', 'resources', 'static', 'host', 'browser', 'process', 'external'}
LIFECYCLE = {'retention', 'deletion', 'backup', 'upgrade', 'rollback'}
UI_SOURCES = ('src/offline_kit/ui_memory.py', 'src/offline_kit/music_personal.py')


def module_at(root, relative, name):
    spec = importlib.util.spec_from_file_location(name, root / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def ui_columns(root):
    result = {}
    for source in UI_SOURCES:
        for node in ast.walk(ast.parse((root / source).read_text())):
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            sql = node.value
            for match in re.finditer(r'CREATE TABLE\s+(?:IF NOT EXISTS\s+)?(\w+)\s*\(', sql, re.I):
                depth, start, parts = 1, match.end(), []
                for index in range(start, len(sql)):
                    char = sql[index]
                    if char == '(':
                        depth += 1
                    elif char == ')':
                        depth -= 1
                    if (char == ',' and depth == 1) or depth == 0:
                        parts.append(sql[start:index].strip())
                        start = index + 1
                    if depth == 0:
                        break
                columns = {part.split()[0] for part in parts if part and part.split()[0].upper() not in
                           {'PRIMARY', 'FOREIGN', 'UNIQUE', 'CHECK', 'CONSTRAINT'}}
                result[match[1]] = columns
    return result


def ui_tables(root):
    return set(ui_columns(root))


def network_imports(root):
    interfaces = {'urllib.request', 'http.client', 'socket', 'requests', 'httpx', 'aiohttp'}
    files = list((root / 'src/offline_kit').rglob('*.py'))
    for name in ('ai.py', 'library.py', 'repos.py', 'install_signed.py', 'provision.py'):
        files.append(root / 'scripts' / name)
    result = set()
    for path in files:
        for node in ast.walk(ast.parse(path.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) else []
            for name in names:
                if name in interfaces:
                    result.add((path.relative_to(root).as_posix(), name))
    return result


def browser_accesses(root):
    # Include the server's embedded launcher bootstrap as well as first-party TS.
    files = [root / 'src/offline_kit/launcher_sessions.py']
    for directory in ('frontend/src', 'packages/ui/src'):
        files.extend(p for p in (root / directory).rglob('*') if p.suffix in {'.ts', '.tsx'})
    result = set()
    for path in files:
        for match in re.finditer(r'\.(getItem|setItem|removeItem)\(\s*([^,)]+)', path.read_text()):
            result.add((path.relative_to(root).as_posix(), match[1], match[2].strip()))
    return result


def leaf_paths(value, prefix=''):
    if isinstance(value, dict):
        return {p for key, child in value.items() for p in leaf_paths(child, f'{prefix}.{key}' if prefix else key)}
    if isinstance(value, list):
        return {p for child in value for p in leaf_paths(child, prefix + '[]')} if value else {prefix + '[]'}
    return {prefix}


def validate(data, root=ROOT):
    errors = []
    def require(ok, message):
        if not ok:
            errors.append(message)
    def text(value):
        return isinstance(value, str) and bool(value.strip())
    require(type(data.get('schema_version')) is int and data.get('schema_version') == 1, 'Unsupported inventory schema')
    policies = data.get('policies', {})
    stores = data.get('stores', [])
    operations = data.get('operations', [])
    require(isinstance(policies, dict) and bool(policies) and all(text(v) for v in policies.values()), 'Invalid lifecycle policies')
    require(isinstance(stores, list) and bool(stores), 'Missing stores')
    require(isinstance(operations, list) and bool(operations), 'Missing operations')
    if errors:
        return errors
    ids = [s.get('id') for s in stores if isinstance(s, dict)]
    require(len(ids) == len(stores) and all(text(i) for i in ids) and len(ids) == len(set(ids)), 'Missing or duplicate store IDs')
    if errors:
        return errors
    known = set(ids)
    if (root / 'tools/offline-mode/native/ProcessAdmission.swift').is_file():
        require('native-offline-session' in known, 'Unclassified native admission/session state')
    bindings, tables = {}, []
    def evidence(row):
        refs = row.get('evidence', [])
        require(isinstance(refs, list) and bool(refs), f"{row['id']}: missing implementation evidence")
        if not isinstance(refs, list):
            return
        for ref in refs:
            if not isinstance(ref, dict) or not text(ref.get('path')) or not text(ref.get('contains')):
                require(False, f"{row['id']}: invalid evidence"); continue
            path = (root / ref['path']).resolve()
            require(path.is_relative_to(root.resolve()) and path.is_file(), f"{row['id']}: missing/unsafe evidence path")
            if path.is_relative_to(root.resolve()) and path.is_file():
                require(ref['contains'] in path.read_text(), f"{row['id']}: stale evidence anchor in {ref['path']}")
    for store in stores:
        name = store['id']
        for field in ('owner', 'location', 'purpose', 'default', 'sensitivity', 'format'):
            require(text(store.get(field)), f'{name}: missing {field}')
        require(store.get('classification') in CLASSIFICATIONS, f'{name}: missing/invalid classification')
        require(store.get('scope') in SCOPES, f'{name}: missing/invalid scope')
        fields = store.get('fields')
        require(isinstance(fields, list) and bool(fields) and all(text(f) for f in fields), f'{name}: missing fields')
        lifecycle = store.get('lifecycle', {})
        require(isinstance(lifecycle, dict) and set(lifecycle) == LIFECYCLE and all(v in policies for v in lifecycle.values()), f'{name}: missing/unknown lifecycle policy')
        evidence(store)
        for binding in store.get('roles', []):
            key = (binding.get('mode'), binding.get('role'))
            require(key not in bindings, f'Duplicate role classification: {key}')
            bindings[key] = (binding, name)
        tables.extend(store.get('tables', []))
    roles = module_at(root, 'src/offline_kit/path_roles.py', '_inventory_roles')
    actual = {(mode, name): role for mode in ('legacy', 'packaged') for name, role in roles.roles(mode).items()}
    require(set(bindings) == set(actual), f'Unclassified or stale path roles: {sorted(set(actual) ^ set(bindings))}')
    for key in set(actual) & set(bindings):
        b, name = bindings[key]; role = actual[key]
        require((b.get('authority'), b.get('relative'), b.get('directory')) == (role.authority, role.relative, role.directory), f'{name}: changed role location: {key}')
    require(len(tables) == len(set(tables)), 'Duplicate UI table classification')
    require(set(tables) == ui_tables(root), f'Unclassified or stale UI tables: {sorted(set(tables) ^ ui_tables(root))}')
    columns = ui_columns(root)
    for store in stores:
        for table in store.get('tables', []):
            require(set(store['fields']) == columns.get(table), f'Unclassified or stale UI columns: {table}')
    accesses = data.get('browser_accesses', [])
    expected = set()
    for access in accesses:
        require(access.get('store') in known, 'Browser access has unknown store')
        expected.add((access.get('source'), access.get('method'), access.get('expression')))
    require(len(expected) == len(accesses), 'Duplicate browser access')
    require(expected == browser_accesses(root), f'Unclassified or stale browser accesses: {sorted(expected ^ browser_accesses(root))}')
    opids = set()
    for operation in operations:
        if not isinstance(operation, dict) or not text(operation.get('id')):
            require(False, 'Invalid operation'); continue
        require(operation['id'] not in opids, 'Duplicate operation ID'); opids.add(operation['id'])
        for field in ('owner', 'trigger', 'destinations', 'payload', 'default', 'purpose'):
            require(text(operation.get(field)), f"{operation['id']}: missing {field}")
        require(operation.get('boundary') in {'external', 'loopback', 'local-file'}, f"{operation['id']}: missing boundary")
        require(bool(operation.get('stores')) and all(s in known for s in operation.get('stores', [])), f"{operation['id']}: unknown/missing store")
        evidence(operation)
    network = data.get('network_interfaces', [])
    declared = set()
    for entry in network:
        declared.add((entry.get('source'), entry.get('module')))
        require(bool(entry.get('operations')) and all(op in opids for op in entry.get('operations', [])), 'Network interface has unclassified operation')
    require(len(declared) == len(network), 'Duplicate network interface')
    require(declared == network_imports(root), f'Unclassified or stale network interfaces: {sorted(declared ^ network_imports(root))}')
    for journey in ('setup', 'chat', 'indexing', 'export', 'update', 'restore'):
        entry = data.get('journeys', {}).get(journey, {})
        require(bool(entry.get('stores')) and all(s in known for s in entry.get('stores', [])), f'{journey}: missing/unknown stores')
        require(bool(entry.get('operations')) and all(s in opids for s in entry.get('operations', [])), f'{journey}: missing/unknown operations')
        require(text(entry.get('procedure')) and entry.get('observation') == 'pending', f'{journey}: observation needs separate evidence record')
        # The direct fixture calls bypass the browser routes and the index job wrapper.
        if journey in ('indexing', 'export'):
            require('local-browser-api' in entry.get('operations', []), f'{journey}: missing local-browser-api')
        if journey == 'indexing':
            require('diagnostics' in entry.get('stores', []), 'indexing: missing diagnostics')
    rules = data.get('fixture_trace_rules', [])
    require(isinstance(rules, list) and bool(rules), 'Missing fixture trace rules')
    patterns = []
    for rule in rules:
        require(isinstance(rule, dict) and rule.get('store') in known, 'Unclassified fixture trace rule')
        pattern = rule.get('pattern') if isinstance(rule, dict) else None
        try:
            require(text(pattern), 'Missing fixture trace pattern')
            re.compile(pattern)
        except (TypeError, re.error):
            require(False, 'Invalid fixture trace pattern')
        patterns.append(pattern)
    require(len(patterns) == len(set(patterns)), 'Duplicate fixture trace pattern')
    # Compare the existing recovery implementation, not an invented backup promise.
    recovery = ast.parse((root / 'scripts/recovery.py').read_text())
    included = next(ast.literal_eval(n.value) for n in recovery.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'INCLUDED' for t in n.targets))
    require(data.get('metadata_backup_includes') == list(included), 'Backup inclusion classification drift')
    contract = data.get('recovery_contract', {})
    require(contract.get('metadata_backup', {}).get('included') == list(included), 'Recovery contract inclusion drift')
    require(bool(contract.get('metadata_backup', {}).get('excluded_examples')), 'Missing recovery exclusion examples')
    workspace = contract.get('workspace_backup', {})
    for field, constant in (('included', 'WORKSPACE_INCLUDED'), ('excluded', 'WORKSPACE_EXCLUDED'),
                            ('excluded_controls', 'WORKSPACE_CONTROLS'), ('skipped_directories', 'SKIP_DIRS')):
        actual = next(ast.literal_eval(n.value) for n in recovery.body if isinstance(n, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == constant for t in n.targets))
        expected = sorted(actual) if field == 'skipped_directories' else list(actual)
        require(workspace.get(field) == expected, 'Workspace backup scope classification drift: ' + field)
    require(workspace.get('schema_version') == 2 and workspace.get('scope') == 'workspace'
            and workspace.get('private_data') is True, 'Missing workspace backup private-data classification')
    # Exercise the closed report projection with synthetic values only; no service or network call.
    sys.path.insert(0, str(root))
    try:
        diagnostic = module_at(root, 'src/offline_kit/diagnostics.py', '_inventory_diagnostics')
        event = {'timestamp': '2026-01-01T00:00:00+00:00', 'component': 'backend', 'code': 'backend_started', 'severity': 'info', 'duration_ms': 1}
        observed = set()
        for packaged in (False, True):
            observed |= leaf_paths(diagnostic.support_report({}, {'status': 'available', 'events': [event]}, packaged=packaged))
        review = data.get('diagnostics', {})
        for kind, actual_fields in (('report_fields', observed), ('event_fields', set(event))):
            entries = review.get(kind, {})
            require(set(entries) == actual_fields and all(text(v) for v in entries.values()), f'Unclassified or stale diagnostic {kind}')
        tree = ast.parse((root / 'src/offline_kit/diagnostics.py').read_text())
        valid = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'valid_event')
        accepted = {v.value for n in ast.walk(valid) if isinstance(n, ast.Set) for v in n.elts if isinstance(v, ast.Constant) and isinstance(v.value, str)}
        require(accepted == set(review.get('event_fields', {})), 'Unclassified diagnostic event acceptance field')
        require(set(review.get('events', {})) == set(diagnostic.EVENTS) and all(text(v) for v in review.get('events', {}).values()), 'Unclassified diagnostic event code')
    finally:
        sys.path.pop(0)
    return errors


def render(data):
    lines = ['# Data and ownership inventory', '',
             '<!-- Generated by scripts/check_data_inventory.py --write. Edit config/data-ownership.json. -->', '',
             'Use this reference to review what an update must preserve and what a privacy check must observe. It describes the inspected implementation; it does not authorize deletion or migration.', '',
             '**Verification:** source inspection and synthetic checks. Full write/traffic observations, supported-version migration and independent acceptance remain pending under #37 and #18.', '',
             'The metadata backup and the whole-folder APFS upgrade are separate mechanisms. UI state is excluded from the metadata backup. Browser launcher session credentials are temporary sensitive state; they are not presentation preferences.', '',
             '## Check or regenerate', '', '```sh', 'python3 scripts/check_data_inventory.py', 'python3 scripts/check_data_inventory.py --write', 'python3 -m unittest discover -s tests -p test_data_inventory.py -v', '```', '',
             'CI checks required classifications, role locations in both modes, persistent UI tables and columns, first-party browser storage access points and Python network interfaces, diagnostic event/report fields, implementation anchors, backup inclusions and generated-document drift. These checks do not discover every arbitrary filesystem write or network destination.', '',
             'Container entries describe boundaries, not recursive ownership. Specific entries take precedence. The inventory never grants runtime path permissions.', '', '## Lifecycle policies', '']
    for name, value in data['policies'].items():
        lines += [f'- **{name}:** {value}']
    lines += ['', '## Stores', '']
    for s in data['stores']:
        lines += [f"### {s['id']}", '', f"{s['purpose']}", '',
                  f"- Owner: {s['owner']}. Classification: **{s['classification']}**. Sensitivity: {s['sensitivity']}.",
                  f"- Location: {s['scope']} — `{s['location']}`.", f"- Fields: {', '.join(s['fields'])}.", f"- Format: {s['format']}", f"- Default: {s['default']}",
                  '- Lifecycle: ' + '; '.join(f'{k}: **{v}**' for k,v in s['lifecycle'].items()) + '.',
                  '- Implementation: ' + ', '.join(f"[{e['path']}](../../{e['path']}) (`{e['contains']}`)" for e in s['evidence']) + '.', '']
    lines += ['## Operations', '']
    for o in data['operations']:
        lines += [f"### {o['id']}", '', o['purpose'], '', f"- Boundary: **{o['boundary']}**. Owner: {o['owner']}.", f"- Trigger: {o['trigger']}", f"- Default: {o['default']}", f"- Destination: {o['destinations']}", f"- Payload: {o['payload']}", f"- Stores: {', '.join(o['stores'])}.", '- Implementation: ' + ', '.join(f"[{e['path']}](../../{e['path']}) (`{e['contains']}`)" for e in o['evidence']) + '.', '']
    lines += ['## Diagnostic field classifications', '']
    for kind, entries in data['diagnostics'].items():
        lines += [f'### {kind.replace("_", " ")}', '']
        lines += [f'- `{key}`: {value}' for key,value in entries.items()]
        lines += ['']
    lines += ['## Disposable journey traces', '', 'Run `python3 scripts/trace_data_journeys.py --output /tmp/data-journeys.json` in the provisioned test environment. The harness creates its own disposable roots, blocks unexpected Python network calls and child processes, and compares attempted mutations plus persistent changes with the rules below. See [scope, findings and evidence](../reviews/data-journeys/README.md). These fixture checks do not close full journey acceptance.', '', '| Fixture path (regular expression) | Store |', '| --- | --- |']
    lines += [f"| `{r['pattern'].replace('|', '&#124;')}` | {r['store']} |" for r in data['fixture_trace_rules']]
    lines += ['', '## Journey observations still required', '']
    for name,j in data['journeys'].items():
        lines += [f"- **{name} — pending:** {j['procedure']} Stores: {', '.join(j['stores'])}. Operations: {', '.join(j['operations'])}."]
    workspace = data['recovery_contract']['workspace_backup']
    lines += ['', '## Recovery contract', '',
              'Metadata backup remains the default schema 1 scope: `config/`, `projects/`, `index/library-state.json` and two product identity files. It excludes UI state, knowledge, the search catalog and models.', '',
              'Explicit `--scope workspace` selects schema 2 and includes private history, settings and credential configuration. The manifest records the exact scope below; the verifier rejects scope changes and unclassified paths.', '',
              '- Included: ' + ', '.join('`' + path + '`' for path in workspace['included']) + '.',
              '- Excluded subtrees: ' + ', '.join('`' + path + '`' for path in workspace['excluded']) + '.',
              '- Excluded control files: ' + '; '.join(workspace['excluded_controls']) + '.',
              '- Skipped dependency/cache directories: ' + ', '.join('`' + path + '`' for path in workspace['skipped_directories']) + '.',
              '- Conditions: ' + workspace['conditions'], '- Restore: ' + workspace['restore'],
              '- Limits: ' + workspace['limits'], '',
              'Whole-folder upgrade is a separate operation. Rollback does not merge later edits; it blocks until `--retain-upgraded-copy` is chosen, leaving those edits in the adjacent upgraded copy.', '',
              '## Boundaries and open work', ''] + ['- ' + s for s in data['limitations']]
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    try:
        data = json.loads((args.root / INVENTORY).read_text())
        errors = validate(data, args.root)
        if errors:
            raise ValueError('\n'.join(errors))
        document = render(data)
        path = args.root / DOCUMENT
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(document)
        elif not path.is_file() or path.read_text() != document:
            raise ValueError('Generated inventory documentation is stale; run with --write')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'Data inventory failed: {exc}', file=sys.stderr)
        return 1
    print(f"Data inventory passed: {len(data['stores'])} stores, {len(data['operations'])} operations; journey observations pending")
    return 0


if __name__ == '__main__':
    sys.exit(main())
