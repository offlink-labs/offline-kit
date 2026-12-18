"""Inventory comparison and observer controls for update/recovery traces."""
import copy
import hashlib
import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts import trace_update_recovery as trace


class TransactionTraceTests(unittest.TestCase):
    def test_closed_child_classification(self):
        for path in ('beta/.kit.beta-stage-<id>/unknown.secret',
                     'workspace/restored/runtime/unknown.secret',
                     'tmp/offline-update-verifier-<id>/metadata/secret.key'):
            self.assertEqual(trace.classify(path), [])

    def test_unexpected_network_and_link_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            observer=trace.Observer(base,[])
            sys.addaudithook(observer.audit)
            with socket.socket() as sock:
                with self.assertRaisesRegex(RuntimeError,'network'),observer.capture():
                    sock.connect(('192.0.2.1',443))
            self.assertFalse(observer.network[-1]['allowed'])
            with self.assertRaisesRegex(RuntimeError,'Symlink'),observer.capture():
                (base/'link').symlink_to('../../outside')
            self.assertFalse((base/'link').is_symlink())

    def test_missing_journey_membership_is_reported(self):
        inventory=json.loads((trace.ROOT/'config/data-ownership.json').read_text())
        inventory=copy.deepcopy(inventory)
        inventory['journeys']['restore']['stores']=[]
        inventory['journeys']['restore']['operations']=[]
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve();(base/'workspace/restored/knowledge').mkdir(parents=True)
            observer=trace.Observer(base,[]);sys.addaudithook(observer.audit)
            results=[]
            trace.measure(observer,'fixture','restore',['backup-restore'],
                          lambda:(base/'workspace/restored/knowledge/synthetic.txt').write_text('fixture'),
                          inventory=inventory,output=base,results=results)
            self.assertEqual(results[0]['unclassified_paths'],[])
            self.assertEqual(results[0]['stores_missing_from_journey'],['knowledge'])
            self.assertEqual(results[0]['operations_missing_from_journey'],['backup-restore'])
            report=json.loads((base/'trace.json').read_text())
            evidence=(base/report['inventory_file']).read_bytes()
            self.assertEqual(json.loads(evidence),inventory)
            self.assertEqual(report['inventory_sha256'],hashlib.sha256(evidence).hexdigest())

    def test_unrelated_interruptions_do_not_satisfy_fault_phases(self):
        original=trace.BetaUpdater.apply
        for point in ('after_exchange', 'after_copied'):
            def unrelated(updater, *args, **kwargs):
                def fail(observed):
                    if observed==point:
                        raise InterruptedError('unrelated interruption')
                updater.fault=fail
                return original(updater, *args, **kwargs)
            with self.subTest(point=point), tempfile.TemporaryDirectory() as tmp:
                output=Path(tmp)/'evidence'
                # Apply the replacement only when the trace reaches the named
                # injected-fault phase, leaving successful setup updates intact.
                measure=trace.measure
                def inject(observer, name, *args, **kwargs):
                    phase={'after_exchange':'interrupted-apply',
                           'after_copied':'interrupted-stage-copy'}[point]
                    if name==phase:
                        with patch.object(trace.BetaUpdater,'apply',unrelated):
                            return measure(observer,name,*args,**kwargs)
                    return measure(observer,name,*args,**kwargs)
                with patch.object(trace,'measure',inject):
                    with self.assertRaisesRegex(InterruptedError,'unrelated interruption'):
                        trace.run(output)

    def test_full_disposable_trace_matches_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'evidence'
            self.assertEqual(trace.run(output),0)
            phases=json.loads((output/'trace.json').read_text())['phases']
            self.assertEqual(len(phases),14)
            self.assertTrue(all(not p['network'] and not p['unclassified_paths'] and
                                not p['stores_missing_from_journey'] for p in phases))
