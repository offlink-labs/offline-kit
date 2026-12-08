import copy
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('relation_scoring', Path(__file__).resolve().parents[1]/'scripts/score_relation_checks.py')
scorer = importlib.util.module_from_spec(spec); spec.loader.exec_module(scorer)


class RelationScoringTests(unittest.TestCase):
    def setUp(self):
        self.text = 'Alice advised Clara to stay.'
        self.passages = [{'path':'book.txt', 'excerpt':self.text}]
        span = {'start':0, 'end':len(self.text), 'text':self.text, 'sha256':scorer.sha(self.text)}
        self.check = {'status':'selected', 'path':'book.txt', 'excerpt_sha256':scorer.sha(self.text),
            'subject_relationship':{'status':'bound', 'basis':'source_local_structure_not_entailment',
                'request':{'actor':'Alice','relation':'advise','recipient':'Clara'}, 'context_spans':[span],
                'observations':[{'start':0,'end':19,'slots':{'actor':'bound','relation':'bound','recipient':'bound'}}]}}

    def score(self): return scorer.score_records([{'source_checks':[self.check]}], self.passages)

    def test_valid_and_no_source_text_in_output(self):
        result = self.score(); self.assertTrue(result['passed']); self.assertNotIn(self.text, str(result))

    def test_rejects_changed_context_hash_and_offsets(self):
        for field, value in [('sha256','bad'), ('start',1), ('text','different')]:
            original = copy.deepcopy(self.check)
            self.check['subject_relationship']['context_spans'][0][field] = value
            self.assertFalse(self.score()['passed']); self.check = original

    def test_bound_requires_requested_recipient(self):
        del self.check['subject_relationship']['observations'][0]['slots']['recipient']
        self.assertFalse(self.score()['passed'])

    def test_selected_mismatch_fails(self):
        self.check['subject_relationship']['status'] = 'mismatch'
        self.assertFalse(self.score()['passed'])
        self.check['status'] = 'rejected'; self.assertTrue(self.score()['passed'])

    def test_uncertain_and_missing_are_coverage_not_quality_failures(self):
        self.check['subject_relationship']['status'] = 'uncertain'
        self.assertEqual(self.score()['selected_counts'], {'uncertain':1})
        del self.check['subject_relationship']
        self.assertEqual(self.score()['selected_counts'], {'missing':1})
        self.assertTrue(self.score()['passed'])

    def test_uncertain_ineligible_selection_fails(self):
        self.check['subject_relationship'].update(status='uncertain', selection_eligible=False)
        self.assertFalse(self.score()['passed'])
        self.check['status'] = 'not_selected'; self.assertTrue(self.score()['passed'])

    def test_wrong_passage_identity_fails(self):
        self.passages[0]['path'] = 'other.txt'; self.assertFalse(self.score()['passed'])

    def test_outside_context_observation_fails(self):
        self.check['subject_relationship']['observations'][0]['end'] = 100
        self.assertFalse(self.score()['passed'])


if __name__ == '__main__': unittest.main()
