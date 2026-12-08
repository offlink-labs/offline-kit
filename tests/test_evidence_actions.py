import hashlib
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.evidence_actions import check_action_context
from offline_kit.evidence_relations import check_relation


def audit(question, quote, passage=None):
    passage = quote if passage is None else passage
    return check_action_context(question,quote,passage,check_relation(question,quote,passage))


class ActionChecks(unittest.TestCase):
    def test_wrong_named_destination_rejected(self):
        a=audit('Why did Mira return to Paris?', 'Mira returned to London because the roads were clear.')
        self.assertEqual(a['status'],'mismatch');self.assertFalse(a['selection_eligible'])
        self.assertEqual(a['checks'][0]['slot'],'destination')
    def test_same_named_destination_matches_structure_only(self):
        a=audit('Why did Mira return to Paris?', 'Mira returned to Paris because the roads were clear.')
        self.assertEqual(a['status'],'bound')
        self.assertIn('not_entailment',a['reason'])
    def test_before_after_identical_event_rejected(self):
        a=audit('Why did Mira return before the ceremony?', 'Mira returned after the ceremony.')
        self.assertEqual(a['status'],'mismatch')
        self.assertEqual(a['checks'][0]['slot'],'event_order')
    def test_different_events_are_not_interpreted_as_same(self):
        a=audit('Why did Mira return before the ceremony?', 'Mira returned after the service.')
        self.assertEqual(a['status'],'uncertain');self.assertTrue(a['selection_eligible'])
    def test_matching_destination_does_not_resolve_missing_or_different_event(self):
        for text in ['Mira returned to Paris.', 'Mira returned to Paris after breakfast.']:
            a=audit('Why did Mira return to Paris after dinner?',text)
            self.assertEqual(a['status'],'uncertain')
            self.assertEqual([c['status'] for c in a['checks']],['bound','uncertain'])
            self.assertTrue(a['selection_eligible'])
    def test_matching_time_does_not_resolve_missing_destination(self):
        a=audit('Why did Mira return to Paris after dinner?','Mira returned after dinner.')
        self.assertEqual(a['status'],'uncertain')
        self.assertEqual([c['status'] for c in a['checks']],['uncertain','bound'])
    def test_explicit_named_object_mismatch(self):
        self.assertEqual(audit('Why did Mira visit Paris?','Mira visited London.')['status'],'mismatch')
        self.assertEqual(audit('Why did Mira choose Atlas?','Mira chose Beacon.')['status'],'mismatch')
    def test_shared_name_components_are_uncertain(self):
        self.assertEqual(audit('Why did Mira visit New York?','Mira visited York.')['status'],'uncertain')
    def test_unresolved_pronouns_and_synonyms_do_not_veto(self):
        self.assertEqual(audit('Why did Mira return to Paris?','She returned to London.')['status'],'uncertain')
        self.assertEqual(audit('Why did Mira return to Paris?','Mira came home.')['status'],'uncertain')
    def test_unrelated_sentence_cannot_lend_destination(self):
        quote='The train arrived in London.'
        a=audit('Why did Mira return to Paris?',quote,'Mira returned to Paris. '+quote)
        self.assertEqual(a['status'],'uncertain')
    def test_quoted_report_not_assessed_as_plain_statement(self):
        quote='Mira returned to Paris.'
        a=audit('Why did Mira return to London?',quote,'“'+quote+'” said Rowan.')
        self.assertEqual(a['status'],'uncertain')
    def test_negative_premise_correction_stays_eligible(self):
        a=audit('Why did Mira return to Paris?','Mira did not return to Paris.')
        self.assertEqual(a['status'],'uncertain');self.assertTrue(a['selection_eligible'])
        self.assertEqual(a['qualifiers'][0]['text'],'not')
    def test_unselected_conditional_tail_retained_and_uncertain(self):
        quote='Mira returned to Paris'
        passage=quote+' unless the bridge was closed.'
        a=audit('Why did Mira return to Paris?',quote,passage)
        self.assertEqual(a['status'],'uncertain')
        self.assertFalse(a['qualifiers'][0]['selected'])
        self.assertEqual(a['context_spans'][0]['text'],passage)
    def test_conditional_question_does_not_prove_binding(self):
        self.assertEqual(audit('Why did Mira return to Paris if the bridge closed?','Mira returned to Paris.')['status'],'uncertain')
    def test_span_offsets_and_hash(self):
        quote='Mira returned to Paris.';passage='Earlier.\n\n'+quote+'\n\nLater.'
        a=audit('Why did Mira return to Paris?',quote,passage)
        for span in a['context_spans']+[a['frame_span']]:
            self.assertEqual(span['text'],passage[span['start']:span['end']])
            self.assertEqual(span['sha256'],hashlib.sha256(span['text'].encode()).hexdigest())
    def test_single_verb_destination_lists_are_not_single_destination(self):
        a=audit('Why did Mira visit Paris?','Mira visited London, Paris.')
        self.assertEqual(a['status'],'uncertain')
        self.assertTrue(a['selection_eligible'])
    def test_modal_scope_does_not_establish_actual_action_mismatch(self):
        for modal in ('would','could','can','will'):
            a=audit('Why did Mira return to Rome?',f'Mira {modal} return to Paris.')
            self.assertEqual(a['status'],'uncertain')
            self.assertTrue(a['selection_eligible'])
        self.assertEqual(audit('Why would Mira return to Rome?','Mira returned to Paris.')['status'],'uncertain')
    def test_stale_relation_audit_not_trusted(self):
        q='Why did Mira return to Paris?';text='Mira returned to London.'
        relation=check_relation(q,text,text);relation['context_spans'][0]['sha256']='bad'
        self.assertEqual(check_action_context(q,text,text,relation)['status'],'uncertain')
    def test_unknown_question_and_duplicate_support(self):
        self.assertEqual(audit('Where is Paris?','Paris is a city.')['status'],'not_assessed')
        self.assertEqual(audit('Why did Mira visit Paris?','Mira visited Paris.','Mira visited Paris. Mira visited Paris.')['status'],'uncertain')


class CodeMeasurementChecks(unittest.TestCase):
    question='What peak-memory byte count does this source state for Unit.__repr__?'
    def check(self,quote,passage=None,question=None):
        return check_action_context(question or self.question,quote,passage or quote,{},path='model.py')
    def test_count_and_representation_do_not_supply_memory_bytes(self):
        for text in ['return len(self.weights)', 'return "Unit(32)"', 'count = 32']:
            result=self.check(text)
            self.assertFalse(result['selection_eligible'])
            self.assertEqual(result['status'],'uncertain')
    def test_explicit_documented_measurement_remains_unverified(self):
        text='def render():\n    """Measured peak memory: 64 bytes."""\n    return "Unit"\n'
        result=self.check('return "Unit"',text)
        self.assertTrue(result['selection_eligible']);self.assertEqual(result['status'],'uncertain')
        self.assertEqual(result['context_spans'][0]['text'],text)
    def test_explicit_unknown_allowed_without_invented_number(self):
        self.assertTrue(self.check('# Peak memory is not measured.')['selection_eligible'])
    def test_other_function_measurement_cannot_rescue_selected_method(self):
        text='def other():\n    """Peak memory: 64 bytes."""\n    return 1\n\ndef render():\n    return "Unit"\n'
        self.assertFalse(self.check('return "Unit"',text)['selection_eligible'])
    def test_nonmetric_code_question_unchanged(self):
        result=self.check('return "Unit"',question='What label does Unit return?')
        self.assertEqual(result['status'],'not_assessed');self.assertTrue(result['selection_eligible'])
    def test_metric_words_without_measurement_do_not_establish_count(self):
        self.assertFalse(self.check('# TODO measure peak memory bytes\ncount=64')['selection_eligible'])

    def test_literal_measurement_requires_explicit_units(self):
        self.assertFalse(self.check('peak_memory = 256')['selection_eligible'])
        self.assertTrue(self.check('peak_memory_bytes = 256')['selection_eligible'])
    def test_runtime_formula_is_not_a_stated_measurement(self):
        self.assertFalse(self.check('peak_memory_bytes = len(values) * 8')['selection_eligible'])
    def test_nested_method_metric_does_not_rescue_outer_selection(self):
        text='def outer():\n    def other():\n        """Peak memory: 64 bytes."""\n        return 1\n    return "Unit"\n'
        self.assertFalse(self.check('return "Unit"',text)['selection_eligible'])

if __name__=='__main__':unittest.main()
