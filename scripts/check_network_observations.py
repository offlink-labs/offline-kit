"""Reject contradictory network observations; never grant privacy acceptance.

Consumes externally collected process attempts and browser HAR. A consistent
bundle still needs independent capture/provenance and inventory-payload review.
"""
import argparse
import datetime
import hashlib
import ipaddress
import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
JOURNEYS = {'startup', 'search', 'reading', 'chat', 'maps', 'diagnostics', 'restart'}


def number(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def evidence(root, descriptor):
    name = descriptor['path']
    if not isinstance(name, str) or Path(name).is_absolute():
        raise ValueError('Capture paths must be relative')
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError('Missing or unsafe capture: ' + name)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != descriptor['sha256']:
        raise ValueError('Capture digest mismatch: ' + name)
    if not raw.strip():
        raise ValueError('Empty capture: ' + name)
    return raw


def window(value):
    if not isinstance(value, list) or len(value) != 2 or not all(number(v) for v in value) or not value[0] < value[1]:
        raise ValueError('Expected a nonempty capture time window')
    return value


def loopback(address):
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return ip.is_loopback or (isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None and ip.ipv4_mapped.is_loopback)


def events(raw, interval):
    rows = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    if not rows:
        raise ValueError('No process observations')
    for row in rows:
        if not number(row.get('timestamp')) or not interval[0] <= row['timestamp'] <= interval[1]:
            raise ValueError('Observation outside capture window')
        if not isinstance(row.get('process_id'), str) or not row['process_id']:
            raise ValueError('Missing process identity')
        if row.get('action') not in {'connect', 'sendto'} or row.get('transport') not in {'tcp', 'udp'}:
            raise ValueError('Unknown process event; retain connection/send attempts including failures')
        ipaddress.ip_address(row['address'])
        if not isinstance(row.get('port'), int) or isinstance(row['port'], bool) or not 1 <= row['port'] <= 65535:
            raise ValueError('Invalid destination port')
    return rows


def validate(manifest, directory, inventory):
    if manifest.get('schema') != 1 or manifest.get('journey') not in JOURNEYS:
        raise ValueError('Unknown schema or journey')
    if manifest.get('connectivity') not in {'connected', 'disconnected'}:
        raise ValueError('Record intended connectivity; review actual host configuration separately')
    if not re.fullmatch('[0-9a-f]{40}', manifest.get('source_revision', '')):
        raise ValueError('Missing full source revision')
    digest = manifest.get('archive_sha256')
    if digest is not None and not re.fullmatch('[0-9a-f]{64}', digest):
        raise ValueError('Invalid archive digest')
    if not isinstance(manifest.get('collector'), str) or not manifest['collector'].strip():
        raise ValueError('Missing collector command/version provenance')
    app_window, control_window = window(manifest['application_window']), window(manifest['control_window'])
    if not (control_window[1] <= app_window[0] or app_window[1] <= control_window[0]):
        raise ValueError('Host control must be a separate time window')
    captures = manifest['captures']
    if set(captures) != {'processes', 'application', 'host_control', 'browser'}:
        raise ValueError('Require process tree, application attempts, host control and browser HAR')
    raw = {key: evidence(directory, value) for key, value in captures.items()}
    process_rows = json.loads(raw['processes'])
    if not isinstance(process_rows, list) or not process_rows:
        raise ValueError('Missing process tree')
    processes = {}
    for row in process_rows:
        identity = row['id']
        if not isinstance(identity, str) or not identity or identity in processes:
            raise ValueError('Process identities must be unique, including process start identity')
        if not isinstance(row.get('pid'), int) or isinstance(row['pid'], bool) or row['pid'] <= 0:
            raise ValueError('Invalid PID')
        if not isinstance(row.get('executable'), str) or not row['executable'].strip():
            raise ValueError('Missing executable provenance')
        processes[identity] = row
    roots = manifest['root_processes']
    if not isinstance(roots, list) or not roots or not set(roots) <= set(processes):
        raise ValueError('Missing application/browser/model root identities')

    def in_scope(identity):
        seen = set()
        matches_root = False
        while identity is not None:
            if identity in seen or identity not in processes:
                raise ValueError('Broken or cyclic process ancestry')
            seen.add(identity)
            if identity in roots:
                matches_root = True
            identity = processes[identity]['parent']
        return matches_root

    # Validate every ancestry, not only processes that happened to send traffic.
    scoped = {identity for identity in processes if in_scope(identity)}
    application = events(raw['application'], app_window)
    control = events(raw['host_control'], control_window)
    attempts = []
    findings = []
    outside = 0
    for row in application:
        if row['process_id'] not in processes:
            raise ValueError('Unattributed application observation')
        if row['process_id'] not in scoped:
            outside += 1
            continue
        if not loopback(row['address']):
            attempts.append({'channel': 'process', 'process_id': row['process_id'],
                             'destination': row['address'], 'port': row['port'],
                             'timestamp': row['timestamp']})
    har = json.loads(raw['browser'])
    entries = har['log']['entries']
    if not isinstance(entries, list) or not entries:
        raise ValueError('Browser capture has no requests; completeness remains unproved')
    for entry in entries:
        stamp = datetime.datetime.fromisoformat(entry['startedDateTime'].replace('Z', '+00:00'))
        if stamp.tzinfo is None or not app_window[0] <= stamp.timestamp() <= app_window[1]:
            raise ValueError('Browser observation outside application window')
        url = urlsplit(entry['request']['url'])
        if url.scheme == 'file' and url.hostname not in {None, '', 'localhost'}:
            attempts.append({'channel': 'browser', 'destination': url.hostname, 'timestamp': stamp.timestamp()})
            continue
        if url.scheme in {'file', 'data', 'blob'}:
            if url.scheme == 'blob':
                raise ValueError('Blob requests need their source-origin observations; cannot classify alone')
            continue
        if url.scheme not in {'http', 'https', 'ws', 'wss'} or not url.hostname:
            raise ValueError('Unknown browser request destination')
        if url.hostname != 'localhost' and not loopback(url.hostname):
            # Do not echo URL paths, queries, credentials, headers or request bodies.
            attempts.append({'channel': 'browser', 'destination': url.hostname, 'timestamp': stamp.timestamp()})
    operation = manifest.get('operation')
    operations = {row['id']: row for row in inventory['operations']}
    if operation is not None and (operation not in operations or operations[operation]['boundary'] != 'external'):
        raise ValueError('Explicit online operation is absent from the existing inventory')
    if attempts and (operation is None or manifest['connectivity'] == 'disconnected'):
        findings.append('External attempts observed during an offline-use or disconnected journey')
    if not any(row['process_id'] in scoped for row in application):
        raise ValueError('No observations for nominated application roots')
    return {
        'schema': 1,
        'manifest_content_sha256': hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
        'inventory_content_sha256': hashlib.sha256(json.dumps(inventory, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
        'status': 'contradiction-found' if findings else 'capture-review-required',
        'source_revision': manifest['source_revision'], 'archive_sha256': digest,
        'journey': manifest['journey'], 'connectivity_intent': manifest['connectivity'],
        'capture_sha256': {key: value['sha256'] for key, value in captures.items()},
        'findings': findings, 'external_attempts': attempts,
        'host_control_observations': len(control), 'out_of_scope_observations': outside,
        'inventory_operation': operation,
        'inventory_destination_contract': operations[operation]['destinations'] if operation else None,
        'inventory_payload_contract': operations[operation]['payload'] if operation else None,
        'required_review': [
            'Verify collector provenance, timestamps, failed-attempt visibility and complete browser/backend/model/child process coverage.',
            'Verify actual network state; the connectivity field records intent, not proof of disconnection.',
            'Compare the separate host control; never subtract matching application attempts as unrelated traffic.',
            'For online operations, review each actual destination, redirects and payload against the inventory and explicit user action.',
            'Record an independent reviewer role, procedure revision and durable evidence; this validator grants no acceptance.'
        ]
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        manifest = json.loads(args.manifest.read_text())
        inventory = json.loads((ROOT / 'config/data-ownership.json').read_text())
        report = validate(manifest, args.manifest.resolve().parent, inventory)
        with args.output.open('x') as handle:
            json.dump(report, handle, indent=2)
            handle.write('\n')
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(1, 'Capture rejected: ' + str(exc) + '\n')
    print(report['status'] + '; no release acceptance granted')
    # Deliberately no success exit: even consistent observations need review.
    return 1 if report['findings'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
