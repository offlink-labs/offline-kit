"""Relationship audits bind syntax locally without asserting entailment."""
import hashlib,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.evidence_relations import check_relation,parse_request

class RelationChecks(unittest.TestCase):
    def test_named_active_actor_and_recipient_bound(self):
        text='Alice advised Bruno to wait because the path was flooded.'
        audit=check_relation('Why does Alice advise Bruno to wait?',text,text)
        self.assertEqual(audit['status'],'bound')
        self.assertEqual(audit['request']['recipient'],'Bruno')
        self.assertEqual(audit['observations'][0]['slots'],{'actor':'bound','recipient':'bound','relation':'bound'})
    def test_wrong_actor_and_reversed_recipient_are_rejected(self):
        for text in ['Clara advised Bruno to wait because the path was flooded.','Bruno advised Alice to wait because the path was flooded.','Alice advised Clara to wait because the path was flooded.']:
            self.assertEqual(check_relation('Why does Alice advise Bruno to wait?',text,text)['status'],'mismatch')
    def test_unrelated_paragraph_name_cannot_rescue_wrong_actor(self):
        quote='Clara advised Bruno to wait because the path was flooded.'
        passage='Alice was mentioned in the register.\n\n'+quote
        audit=check_relation('Why does Alice advise Bruno to wait?',quote,passage)
        self.assertEqual(audit['status'],'mismatch');self.assertEqual(audit['context_spans'][0]['text'],quote)
    def test_specific_quote_keeps_its_own_speaker(self):
        passage='Alice said, “I will review the map.” Bruno said, “I advise you to wait because the path is flooded.”'
        quote='I advise you to wait because the path is flooded.'
        audit=check_relation('Why does Alice advise Clara to wait?',quote,passage)
        self.assertEqual(audit['status'],'mismatch')
    def test_source_quote_speaker_without_action_is_not_entailment(self):
        text='Alice said, “The path is flooded.”'
        self.assertEqual(check_relation('Why does Alice refuse the crossing?','The path is flooded.',text)['status'],'uncertain')
    def test_different_honorifics_do_not_collapse(self):
        text='Mrs. Rowan refused the invitation because she was ill.'
        self.assertEqual(check_relation('Why does Mr. Rowan refuse the invitation?',text,text)['status'],'mismatch')
    def test_shortened_name_is_uncertain_not_false_mismatch(self):
        text='Rowan refused the invitation because she was ill.'
        self.assertEqual(check_relation('Why does Mrs. Rowan refuse the invitation?',text,text)['status'],'uncertain')
    def test_explicit_negative_action_preserves_polarity(self):
        text='Alice did not accept the invitation because she was ill.'
        audit=check_relation('Why does Alice accept the invitation?',text,text)
        self.assertEqual(audit['status'],'bound')
        self.assertEqual(audit['observations'][0]['polarity'],'negative')
    def test_possessive_role_owner_and_recipient_remain_uncertain(self):
        text='“Mira,” said her supervisor, “Let me advise you to wait unless housing is secure.”'
        audit=check_relation("Why does Mira's supervisor advise her to wait?",text,text)
        self.assertEqual(audit['status'],'uncertain')
        self.assertNotIn('mismatch',str(audit['observations']))
    def test_conditions_and_offsets_are_exact(self):
        text='Alice advised Bruno to wait. However, the crossing is permitted if the river falls.'
        passage='Earlier context.\n\n'+text+'\n\nLater context.'
        audit=check_relation('Why does Alice advise Bruno to wait?','Alice advised Bruno to wait.',passage)
        span=audit['context_spans'][0]
        self.assertEqual(span['text'],text);self.assertEqual(passage[span['start']:span['end']],text)
        self.assertEqual(span['sha256'],hashlib.sha256(text.encode()).hexdigest())
    def test_same_paragraph_cannot_lend_a_different_sentence_its_actor(self):
        quote='Ivo refused Alba because of rain.'
        passage='Mira advised Rowan to wait. '+quote
        audit=check_relation('Why does Mira advise Rowan to wait?',quote,passage)
        self.assertEqual(audit['status'],'mismatch')
        self.assertEqual([o['actor'] for o in audit['observations']],['Ivo'])
    def test_reason_subspan_binds_only_to_its_enclosing_action_sentence(self):
        passage='Mira advised Rowan to wait because of rain. Ivo advised Alba to go.'
        audit=check_relation('Why does Mira advise Rowan to wait?','because of rain.',passage)
        self.assertEqual(audit['status'],'bound')
        self.assertEqual([o['actor'] for o in audit['observations']],['Mira'])
    def test_opposite_action_rejected_but_unrecognized_paraphrase_uncertain(self):
        text='Mira rejected the offer because it was costly.'
        self.assertEqual(check_relation('Why does Mira accept the offer?',text,text)['status'],'mismatch')
        self.assertEqual(check_relation('Why does Mira refuse the offer?',text,text)['status'],'uncertain')
    def test_fact_question_preserves_actor_recipient_slots(self):
        text='Mira gave Ronan the sealed map.'
        for question in ['What did Mira give Ronan?', 'Which document did Mira give Ronan?']:
            audit=check_relation(question,text,text)
            self.assertEqual(audit['status'],'bound')
            self.assertEqual(audit['request']['recipient'],'Ronan')
            wrong='Ronan gave Mira the sealed map.'
            self.assertEqual(check_relation(question,wrong,wrong)['status'],'mismatch')
    def test_adjacent_nominal_advice_introduction_binds_complete_quote(self):
        intro = "Mira’s caution to Rowan was kindly given; she thus went on:--"
        quote = '“Wait for the tide unless the harbour is safe.”'
        passage = intro+'\n\n'+quote
        audit = check_relation('Why does Mira advise Rowan to wait?',quote,passage)
        self.assertEqual(audit['status'],'bound')
        self.assertEqual(audit['context_spans'][0]['text'],passage)
        for question in ['Why does Alba advise Rowan to wait?', 'Why does Mira advise Alba to wait?']:
            self.assertEqual(check_relation(question,quote,passage)['status'],'mismatch')
    def test_nominal_introduction_requires_unambiguous_complete_adjacency(self):
        quote = '“Wait unless the harbour is safe.”'
        for passage in [
            "Mira’s warning to Rowan was given."+'\n\n'+quote,
            "Mira’s warning to Rowan was given:"+'\n\nInterruption.\n\n'+quote,
            "Mira’s warning to Rowan was given; Alba said:"+'\n\n'+quote,
            "Mira’s warning to Rowan and Alba’s warning to Rowan:"+'\n\n'+quote,
            "Mira’s warning to Rowan:"+'\n\n'+quote[:-1],
        ]:
            selected = quote if quote in passage else quote[:-1]
            self.assertEqual(check_relation('Why does Mira advise Rowan to wait?',selected,passage)['status'],'uncertain')
    def test_same_pronominal_role_does_not_resolve_its_owner(self):
        text = 'her father advised Mira to wait.'
        audit = check_relation('Why does her father advise Mira to wait?',text,text)
        self.assertEqual(audit['status'],'uncertain')
        self.assertEqual(audit['observations'][0]['slots']['actor'],'uncertain')
    def test_all_pronominal_owners_remain_unresolved(self):
        for wanted in ('her', 'his', 'their', 'our'):
            for actual in ('her', 'his', 'their', 'our', "Mira's"):
                with self.subTest(wanted=wanted, actual=actual):
                    text = actual+' father advised Rowan to wait.'
                    audit = check_relation('Why does '+wanted+' father advise Rowan to wait?',text,text)
                    self.assertEqual(audit['status'],'uncertain')
                    self.assertEqual(audit['observations'][0]['slots']['actor'],'uncertain')
                    if actual == "Mira's":
                        reverse = wanted+' father advised Rowan to wait.'
                        self.assertEqual(check_relation("Why does Mira's father advise Rowan to wait?",reverse,reverse)['status'],'uncertain')
    def test_different_role_determiners_do_not_identify_individual(self):
        text = 'a pilot refused the crossing.'
        self.assertEqual(check_relation('Why does the pilot refuse the crossing?',text,text)['status'],'uncertain')
    def test_role_actor_stops_at_first_action_before_gerund(self):
        request = parse_request("Why did Rowan's sisters recommend sending a message?")
        self.assertEqual(request['actor'], "Rowan's sisters")
        self.assertEqual(request['relation'], 'recommend')
        self.assertNotIn('recipient',request)
    def test_passive_nominalization_and_prepositional_gerund_are_not_active(self):
        text = ("Alba urged Mr. Rowan’s being sent for immediately; while his sisters, "
                "convinced that no advice could help, recommended a physician. "
                "He found relief to his feelings than by giving directions.")
        audit = check_relation("Why did Alba's sisters recommend sending for a physician?",text,text)
        self.assertEqual(audit['status'],'uncertain')
        self.assertEqual(audit['observations'],[])
    def test_reported_actor_is_not_replaced_by_quotation_speaker(self):
        quote = 'Alice advised David to stay.'
        passage = '“'+quote+'” said Clara.'
        audit = check_relation('What did Alice advise David to do?',quote,passage)
        self.assertEqual(audit['status'],'bound')
        self.assertEqual(audit['observations'][0]['actor'],'Alice')
        self.assertEqual(check_relation('What did Clara advise David to do?',quote,passage)['status'],'mismatch')
    def test_speaker_of_unrelated_statement_is_not_action_actor(self):
        quote = 'The harbour was closed.'
        passage = 'Clara said, “'+quote+'”'
        self.assertEqual(check_relation('Why does Alice refuse the crossing?',quote,passage)['status'],'uncertain')
    def test_role_modifier_does_not_prove_different_actor(self):
        text = 'The experienced pilot recommended waiting because visibility was poor.'
        self.assertEqual(check_relation('Why did the pilot recommend waiting?',text,text)['status'],'uncertain')
    def test_absent_named_actor_with_role_action_is_insufficient_not_mismatch(self):
        text = 'The physician advised Mira to rest.'
        audit = check_relation('What did Mr. Rowan advise Mira to do?',text,text)
        self.assertEqual(audit['status'],'uncertain')
        self.assertFalse(audit['selection_eligible'])
        self.assertEqual(audit['reason'],'requested_named_actor_not_locally_established')
    def test_local_alias_and_generic_role_keep_uncertainty_eligible(self):
        for prefix in ['Mr. Rowan entered. ', 'Rowan entered. ']:
            text = prefix+'His physician advised Mira to rest.'
            self.assertNotEqual(check_relation('What did Mr. Rowan advise Mira to do?',text,text).get('selection_eligible'),False)
        text='The physician advised Mira to rest.'
        self.assertNotEqual(check_relation('What did her physician advise Mira to do?',text,text).get('selection_eligible'),False)
    def test_coordinated_role_action_insufficiency_and_bounded_context(self):
        quote = 'The physician came; and having examined her, said that she had a cold; advised her to rest.'
        passage = 'Mr. Rowan was elsewhere.\n\n'+quote
        audit = check_relation('What did Mr. Rowan advise Mira to do?',quote,passage)
        self.assertEqual(audit['status'],'uncertain')
        self.assertFalse(audit['selection_eligible'])
        self.assertEqual(audit['observations'][0]['kind'],'role_shared_subject_candidate')
        unknown = 'The physician thought about the rain.'
        self.assertNotEqual(check_relation('What did Mr. Rowan advise Mira to do?',unknown,unknown).get('selection_eligible'),False)
    def test_adjacent_named_advice_introduction_remains_eligible(self):
        quote = '“Wait until the tide falls.”'
        passage = 'Mr. Rowan’s advice to Mira was given:--\n\n'+quote
        audit=check_relation('What did Mr. Rowan advise Mira to do?',quote,passage)
        self.assertEqual(audit['status'],'bound')
        self.assertNotEqual(audit.get('selection_eligible'),False)
    def test_unknown_grammar_and_code_are_not_assessed(self):
        text='Alice owns a blue box.'
        self.assertEqual(check_relation('What colour is the box?',text,text)['status'],'not_assessed')
        self.assertEqual(check_relation('Why does Value return the result?',text,text,path='engine.py')['status'],'not_assessed')
    def test_duplicate_support_is_not_given_arbitrary_owner(self):
        text='Alice refused.\n\nAlice refused.'
        self.assertEqual(check_relation('Why does Alice refuse?','Alice refused.',text)['status'],'uncertain')
    def test_mere_names_and_topic_cooccurrence_are_not_bound(self):
        text='Alice and Bruno were in the room. The path was flooded.'
        self.assertEqual(check_relation('Why does Alice advise Bruno to wait?',text,text)['status'],'uncertain')
    def test_ambiguous_conjoined_actor_is_outside_grammar(self):
        self.assertIsNone(parse_request('Why do Alice and Bruno refuse the invitation?'))

if __name__=='__main__':unittest.main()
