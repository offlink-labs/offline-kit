"""Disposable event decisions; no live Endpoint Security or filter claim."""
import importlib.util
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'tools/offline-mode/native/helper_event_fixture.py'
spec = importlib.util.spec_from_file_location('helper_event_fixture', SOURCE)
module = importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name] = module
spec.loader.exec_module(module)


def token(number):
    return number.to_bytes(32, 'big')


class HelperEventTests(unittest.TestCase):
    def setUp(self):
        self.drops = []
        self.model = module.HelperEventFixture(token(1), 'signed-browser', lambda: self.drops.append('all'))

    def assert_closed(self):
        self.assertTrue(self.model.closed)
        self.assertEqual(self.model.roster, set())
        self.assertEqual(self.model.pending, set())
        self.assertEqual(self.drops, ['all'])
        self.model.stop()
        self.assertEqual(self.drops, ['all'])

    def test_signed_child_and_exit(self):
        self.assertTrue(self.model.created(1, module.ProcessIdentity(token(2), token(1), 'signed-browser'), True))
        self.assertFalse(self.model.flow_allowed(token(2)))
        self.assertTrue(self.model.provider_acknowledged(token(2)))
        self.assertTrue(self.model.flow_allowed(token(2)))
        self.assertFalse(self.model.exited(2, token(2)))
        self.assertFalse(self.model.flow_allowed(token(2)))
        self.assert_closed()

    def test_wrong_parent_or_signature_closes_all_flows(self):
        for parent, code, valid in [(token(9), 'signed-browser', True),
                                    (token(1), 'unrelated', True), (token(1), 'signed-browser', False)]:
            with self.subTest(parent=parent, code=code, valid=valid):
                self.setUp()
                self.assertFalse(self.model.created(1, module.ProcessIdentity(token(2), parent, code), valid))
                self.assert_closed()

    def test_unknown_flow_and_lost_event_source(self):
        self.assertFalse(self.model.flow_allowed(token(2)))
        self.model.source_lost()
        self.assert_closed()

    def test_sequence_gap_and_replacement(self):
        self.assertTrue(self.model.created(1, module.ProcessIdentity(token(2), token(1), 'signed-browser'), True))
        self.assertFalse(self.model.created(3, module.ProcessIdentity(token(3), token(1), 'signed-browser'), True))
        self.assert_closed()

    def test_late_ack_and_pending_exit(self):
        self.assertTrue(self.model.created(1, module.ProcessIdentity(token(2), token(1), 'signed-browser'), True))
        self.assertFalse(self.model.exited(2, token(2)))
        self.assertFalse(self.model.provider_acknowledged(token(2)))
        self.assert_closed()

    def test_overflow_and_root_exit(self):
        self.model.limit = 1
        self.assertFalse(self.model.created(1, module.ProcessIdentity(token(2), token(1), 'signed-browser'), True))
        self.assert_closed()
        self.setUp()
        self.assertFalse(self.model.exited(1, token(1)))
        self.assert_closed()


if __name__ == '__main__':
    unittest.main()
