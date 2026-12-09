import copy
import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('action_scoring',Path(__file__).resolve().parents[1]/'scripts/score_action_checks.py')
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)


class ActionScoringTests(unittest.TestCase):
    def setUp(self):
        text='Alice returned to Rome if permitted.'
        self.passages=[{'path':'book','excerpt':text}]
        span={'start':0,'end':len(text),'text':text,'sha256':s.sha(text)}
        self.check={'path':'book','excerpt_sha256':s.sha(text),'status':'selected','support_span':span,
            'action_context':{'status':'uncertain','basis':'bounded_action_context_not_entailment','selection_eligible':True,
                'context_spans':[span],'frame_span':{'start':0,'end':14,'text':text[:14],'sha256':s.sha(text[:14])},
                'checks':[],'qualifiers':[{'start':23,'end':25,'text':'if','selected':True}]}}
    def score(self):return s.score_records([{'source_checks':[self.check]}],self.passages)
    def test_exact_offsets_and_no_raw_text(self):
        self.assertTrue(self.score()['passed']);self.assertNotIn('Alice returned',str(self.score()))
    def test_qualifier_outside_context_fails(self):
        self.check['action_context']['qualifiers'][0]['start']=0
        self.assertFalse(self.score()['passed'])
    def test_wrong_selected_qualifier_flag_fails(self):
        self.check['action_context']['qualifiers'][0]['selected']=False
        self.assertFalse(self.score()['passed'])
    def test_bad_frame_hash_fails(self):
        self.check['action_context']['frame_span']['sha256']='bad';self.assertFalse(self.score()['passed'])
    def test_ineligible_must_not_be_selected(self):
        self.check['action_context']['selection_eligible']=False;self.assertFalse(self.score()['passed'])
        self.check['status']='not_selected';self.assertTrue(self.score()['passed'])
    def test_measurement_basis_requires_uncertainty_and_context(self):
        a=self.check['action_context']
        a.update(basis='explicit_code_measurement_sufficiency_not_verification',qualifiers=[],checks=[])
        del a['frame_span']
        self.assertTrue(self.score()['passed'])
        a['status']='bound';self.assertFalse(self.score()['passed'])
        a['status']='uncertain';a['context_spans']=[];self.assertFalse(self.score()['passed'])

    def test_bound_needs_bound_slots(self):
        self.check['action_context']['status']='bound';self.assertFalse(self.score()['passed'])


if __name__=='__main__':unittest.main()
