import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('regression_scoring',Path(__file__).resolve().parents[1]/'scripts/score_regression_library.py')
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
class RegressionScoringTests(unittest.TestCase):
    def test_null_oracle_is_absent_not_empty_success(self):
        self.assertEqual(s.lanes({'response':{},'oracle':None}),([],None))
        self.assertEqual(s.metric([True,None]),{'passed':1,'denominator':1})
    def test_present_empty_oracle_remains_distinct(self):
        self.assertEqual(s.lanes({'response':{},'oracle':{'records':[]}}),([],[]))
    def test_full_context_must_be_displayed(self):
        r=[{'evidence':[{'text':'First\nSecond'}]}]
        self.assertTrue(s.displayed(r,'> First\n> Second'))
        self.assertFalse(s.displayed(r,'> First'))
if __name__=='__main__':unittest.main()
