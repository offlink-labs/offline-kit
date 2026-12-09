"""Scoring rejects missing/wrong evidence and separates retrieval from answers."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from evaluate_library_qa import retrieval_score,selection_score,answer_score,sha

class EvaluationScoringTests(unittest.TestCase):
    def setUp(self):
        self.sources={'a':{'path':'a','text':'Minimum 2 bar. Maximum 8 bar.'},'b':{'path':'b','text':'Maximum 12 bar.'}}
        self.case={'requirements':[{'facts':['8 bar'],'answer_patterns':['8 bar'],'expected_sources':['a']}]}
    def test_retrieval_requires_identity_not_just_matching_text(self):
        self.assertFalse(retrieval_score(self.case,[{'path':'b','excerpt':'8 bar'}],self.sources)['passed'])
        self.assertTrue(retrieval_score(self.case,[{'path':'a','excerpt':'Maximum 8 bar.'}],self.sources)['passed'])
        self.assertFalse(answer_score(self.case,{'answer':'Maximum 12 bar.','outcome':'answered'},200)['automatic_passed'])
    def test_selection_requires_support_span_fact_not_only_correct_source(self):
        text=self.sources['a']['text'];record={'status':'evidence_found','evidence':[{'path':'a','text':text,'excerpt_sha256':sha(text.encode())}],'source_checks':[{'status':'selected','support_span':{'text':'2 bar'}}]}
        self.assertFalse(selection_score(self.case,[record],self.sources)['passed'])
        record['source_checks'][0]['support_span']['text']='8 bar'
        self.assertTrue(selection_score(self.case,[record],self.sources)['passed'])
        self.assertFalse(selection_score(self.case,[],self.sources)['passed'])
    def test_clarification_and_abstention_are_not_missing_fact_passes(self):
        self.assertFalse(answer_score(self.case,{'answer':'Please clarify.','outcome':'needs_clarification'},200)['automatic_passed'])
        empty={'requirements':[{'facts':[],'answer_patterns':[],'expected_sources':[]}]}
        self.assertIsNone(retrieval_score(empty,[],self.sources)['passed'])
        self.assertFalse(answer_score(empty,{'answer':'It is 8 bar.'},200)['automatic_passed'])
        self.assertTrue(answer_score(empty,{'answer':'Not specified in the retrieved source.'},200)['automatic_passed'])
        self.assertTrue(answer_score({'expected_action':'clarify'}, {'outcome':'needs_clarification'},200)['automatic_passed'])
    def test_missing_conflicting_edition_fails_retrieval(self):
        case={'requirements':[{'facts':['8 bar','12 bar'],'answer_patterns':['8 bar','12 bar'],'expected_sources':['a','b']}]}
        self.assertFalse(retrieval_score(case,[{'path':'a','excerpt':self.sources['a']['text']}],self.sources)['passed'])

class StrictScoringTests(unittest.TestCase):
    def test_cautious_partial_gap_is_not_a_technical_failure(self):
        from score_library_qa import score_answer
        case={'requirements':[{'answer_patterns':['8 bar'],'expected_sources':['a']},{'answer_patterns':[],'expected_sources':[]}]}
        response={'answer':'Supporting excerpts by question part:\nSource 1:\n> Maximum 8 bar.\nNo supporting evidence established for authority.',
                  'outcome':'partial','requirement_records':[{'status':'evidence_found','evidence':[{'text':'Maximum 8 bar.'}]},
                  {'status':'incomplete_coverage','evidence':[],'source_checks':[{'status':'not_selected'}]}]}
        self.assertTrue(score_answer(case,response,200)['automatic_passed'])
        response['requirement_records'][1]['source_checks'][0]['status']='error'
        self.assertFalse(score_answer(case,response,200)['automatic_passed'])

    def test_renderer_heading_cannot_falsely_establish_a_gap(self):
        from score_library_qa import score_answer
        case={'requirements':[{'answer_patterns':[],'expected_sources':[]}]}
        for heading in ('Supporting excerpts by question part (not a synthesized answer):','Grounded extractive answer:'):
            response={'answer':heading+'\nSource 1:\n> The package is available.',
                      'outcome':'evidence_only','requirement_records':[{'status':'evidence_found','evidence':[{'text':'The package is available.'}]}]}
            self.assertFalse(score_answer(case,response,200)['automatic_passed'])

    def test_grounded_labels_and_unverified_context_do_not_earn_credit(self):
        from score_library_qa import score_answer
        case={'requirements':[{'answer_patterns':['8 bar'],'expected_sources':['a']}]}
        for heading in ('Grounded extractive answer:', 'Supporting excerpts by question part:'):
            text=heading+'\n\nr1. Is the pressure 8 bar?\n\nSource 1:\n> Maximum 2 bar.\n\nUnverified context from Source 2 (not selected as support):\n> Maximum 8 bar.'
            self.assertFalse(score_answer(case,{'answer':text,'outcome':'partial'},200)['automatic_passed'])

    def test_question_echo_and_technical_failure_never_earn_answer_credit(self):
        from score_library_qa import score_answer
        case={'requirements':[{'answer_patterns':['zero'],'expected_sources':['a']}]}
        response={'answer':'Supporting excerpts by question part:\n\nr1. What does zero_grad do?\n\nNot all sources could be checked.','outcome':'error'}
        result=score_answer(case,response,200)
        self.assertEqual(result['fact_hits'],[False]);self.assertFalse(result['automatic_passed'])
        empty={'requirements':[{'answer_patterns':[],'expected_sources':[]}]}
        self.assertFalse(score_answer(empty,{'detail':'No matching catalog content found.'},503)['automatic_passed'])
    def test_fabricated_support_span_is_rejected_even_with_correct_source(self):
        from score_library_qa import score_selection
        case={'requirements':[{'facts':['8 bar'],'answer_patterns':['8 bar'],'expected_sources':['a']}]}
        text='Maximum 8 bar.';sources={'a':{'path':'a','text':text}}
        record={'status':'evidence_found','evidence':[{'path':'a','text':text,'excerpt_sha256':sha(text.encode())}],
                'source_checks':[{'status':'selected','path':'a','support_span':{'text':'8 bar','start':8,'end':13,'sha256':'fake'}}]}
        self.assertFalse(score_selection(case,[record],sources)['passed'])

if __name__=='__main__':unittest.main()
