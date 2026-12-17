#!/usr/bin/env python3
"""Exercise Beta updates with disposable authority and synthetic data only."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests/updater')]
from update_fixtures import UpdateFixture, NOW
from src.offline_kit.beta_update import initialize_fixture, inventory_digest, BetaUpdater
from src.offline_kit.ui_memory import UIMemory


def rehearse():
    with tempfile.TemporaryDirectory(prefix='offlink-beta-') as temporary:
        parent = Path(temporary).resolve()
        kit = parent / 'kit'
        (kit / 'src').mkdir(parents=True)
        (kit / 'src/application.txt').write_bytes(b'alpha fixture')
        (kit / '.setup.lock').touch()
        (kit / 'knowledge').mkdir()
        (kit / 'knowledge/synthetic.txt').write_bytes(b'synthetic retained document')
        with closing(UIMemory(kit)._connect()) as connection:
            connection.execute('PRAGMA user_version=0')
            connection.commit()
        publisher = UpdateFixture(parent / 'bundle')
        publisher.publish(version='v0.1.0-alpha.5', files={'src/application.txt': b'alpha fixture'})
        baseline = json.loads(publisher.target_bytes['releases/package-inventory.json'])
        updater = initialize_fixture(parent, trusted_root=publisher.trusted_root,
                                     version='v0.1.0-alpha.5', inventory=baseline)
        outcomes = []
        for version, sequence in [('v0.1.0-beta.1', 1), ('v0.1.0-beta.2', 2)]:
            active = updater.state()['active']
            publisher.publish(version=version, sequence=sequence, metadata_version=sequence + 1,
                from_version=active['version'], from_inventory_sha256=inventory_digest(active['inventory']),
                files={'src/application.txt': version.encode()})
            outcomes.append(updater.apply(publisher.directory, now=NOW)['status'])
            assert (kit / 'knowledge/synthetic.txt').read_bytes() == b'synthetic retained document'
            assert updater.apply(publisher.directory, now=NOW)['status'] == 'already-current'
        trust_before = {key: updater.state()[key] for key in
                        ('trusted_root', 'metadata', 'sequence', 'last_seen_time')}
        outcomes.append(updater.rollback()['status'])
        assert updater.state()['active']['version'] == 'v0.1.0-beta.1'
        assert trust_before == {key: updater.state()[key] for key in trust_before}
        def interrupt(point):
            if point == 'after_exchange':
                raise InterruptedError('disposable interruption')
        updater.fault = interrupt
        try:
            updater.apply(publisher.directory, now=NOW)
        except InterruptedError:
            pass
        else:
            raise AssertionError('Expected fixture interruption')
        updater = BetaUpdater(parent)
        outcomes.append(updater.resume()['status'])
        assert updater.apply(publisher.directory, now=NOW)['status'] == 'already-current'
        return {'schema_version': 1, 'status': 'passed', 'authority': 'disposable Ed25519 keys',
                'network': 'filesystem-only TUF transport', 'transitions': ['alpha.5 → beta.1', 'beta.1 → beta.2'],
                'outcomes': outcomes, 'rollback_trust_preserved': True, 'post_exchange_resume': True,
                'release_archive_qualified': False,
                'open': ['production key enrollment', 'physical trials', 'independent acceptance']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    result = json.dumps(rehearse(), indent=2) + '\n'
    if args.report:
        args.report.write_text(result)
    else:
        print(result, end='')


if __name__ == '__main__':
    main()
