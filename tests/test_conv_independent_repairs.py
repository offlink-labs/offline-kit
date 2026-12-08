"""General regressions for the independent evaluation failure classes."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.answer_requirements import plan_question,RequirementPlanError,attribute_mismatch,collect_records,assemble,relationship_mismatch
from offline_kit.conversation import ConversationContext,resolve_question

RAG={'default_model':'fixture','max_num_ctx':2048,'max_tokens':256}


class IndependentRepairTests(unittest.TestCase):
    def test_long_markdown_heading_does_not_block_local_evidence(self):
        from scripts import ai
        answer='The engineer delayed the transfer because the storage room needed ventilation.'
        text='# Maintenance log\n\n'+('Routine archive entry.\n\n'*400)+answer
        row=('reference.md',text,None,None,None,0,'indexed',None,None,{'complete_selected':True,'source_sha256':'fixture'})
        passages=ai.context_passages([row],'Why did the engineer delay the transfer?',6000)
        self.assertTrue(passages)
        self.assertIn(answer,passages[0]['excerpt'])
        self.assertFalse(passages[0]['scope_complete'])

    def test_override_synonyms_need_explicit_relation_not_dates(self):
        for question in ('Which guide overrides the other?','Which version replaces the other?','Which directive has priority?'):
            self.assertTrue(relationship_mismatch(question,'The 2024 guide specifies a 10-day interval.'))
            self.assertFalse(relationship_mismatch(question,'The revised guide overrides the earlier guide for coastal sites.'))
        self.assertFalse(relationship_mismatch('What component replaces the broken seal?','If the seal breaks, fit a silicone gasket.'))
        self.assertFalse(relationship_mismatch('What component replaces the broken seal according to the manual?','If the seal breaks, fit a silicone gasket.'))
        self.assertFalse(relationship_mismatch('What component in the manual replaces the broken seal?','If the seal breaks, fit a silicone gasket.'))

    def test_causal_catalog_keeps_negated_alternative_in_same_paragraph(self):
        from offline_kit.evidence_catalog import selection_request
        text='The engineer accepted the change because it improves ventilation. Lower costs were not the reason.'
        _,catalog=selection_request({'label':'Why did the engineer accept the change?'},{'path':'reference.md','excerpt':text},None,RAG)
        self.assertTrue(catalog)
        self.assertTrue(all('not the reason' in value for value in catalog.values()))

    def test_oversized_causal_paragraph_cannot_drop_late_qualification(self):
        from offline_kit.evidence_catalog import selection_request
        text='The engineer approved the change because it improves ventilation. '+('Routine inspection was documented. '*40)+'Lower costs were not the reason.'
        payload,catalog=selection_request({'label':'Why did the engineer approve the change?'},{'path':'reference.md','excerpt':text},None,RAG)
        self.assertIsNone(payload);self.assertFalse(catalog)

    def test_alternative_windows_refresh_receipt_excerpt_hashes(self):
        import hashlib
        from scripts import ai
        config=ai.load_config();config['rag']['evidence_selection']='span_ids'
        candidate={'path':'reference.txt','citation':'reference','excerpt':'Old context.',
                   'provenance':{'sha256':'source-identity','excerpt_sha256':'old'}}
        with mock.patch.object(ai,'fts_retrieve',return_value=[('reference.txt','x'*7000)]),mock.patch.object(ai,'context_passages',return_value=[candidate]),mock.patch('offline_kit.evidence_windows.ranked_windows',return_value=['First context.','Second context.']):
            _,passages=ai.requirement_passages('What limit?',config,file_paths=['reference.txt'])
        self.assertEqual(len(passages),2)
        for passage in passages:
            self.assertEqual(passage['provenance']['excerpt_sha256'],hashlib.sha256(passage['excerpt'].encode()).hexdigest())
            self.assertEqual(passage['provenance']['sha256'],'source-identity')
        self.assertEqual(candidate['provenance']['excerpt_sha256'],'old')

    def test_coordinated_scope_is_one_complete_requirement(self):
        for question in ('What labels must be attached to containers in boxes or sealed bags?',
                         'What records should be kept for purchases and returns?',
                         'Which notices must be included in copies or substantial portions of a work?'):
            parts=plan_question(question)
            self.assertEqual(len(parts),1)
            self.assertEqual(parts[0]['label'],question.rstrip('?'))

    def test_multiple_predicates_and_unclear_comparisons_still_clarify(self):
        for question in ('Compare performance and reliability across products',
                         'What records should be kept for purchases or explain returns?',
                         'What files must be stored in the archive and deleted after 30 days?',
                         'What records must be kept for purchases and transferred to suppliers?',
                         'How does it heat or cool the water?'):
            with self.assertRaises(RequirementPlanError):plan_question(question)
        self.assertEqual(len(plan_question('What power does it use, and what rate does it provide?')),2)

    def test_infinitive_list_modifies_one_attribute(self):
        question='What permissions to read, edit, export, and print does this policy grant?'
        self.assertEqual([p['label'] for p in plan_question(question)],[question.rstrip('?')])

    def test_attribute_veto_cannot_pool_unrelated_fields(self):
        passage="version='2.1'\npython_requires='>=3.10'\n"
        self.assertFalse(attribute_mismatch('What Python version does it require',"python_requires='>=3.10'",passage))
        passage='The Python version is 3.10. The package version is 2.1.'
        self.assertTrue(attribute_mismatch('What Python version does it require','The package version is 2.1.',passage))
        self.assertTrue(attribute_mismatch('What maximum pressure does it allow','Minimum pressure is 2 bar.','Minimum pressure is 2 bar. Maximum pressure is 8 bar.'))

    def test_followup_uses_user_anchor_without_inventing_entity_name(self):
        context=ConversationContext(anchor='What is the package name in this setup file?')
        question,operation,clarify=resolve_question('What Python version does it require?',context)
        self.assertEqual(question,'What Python version does this setup file require?')
        self.assertIsNone(operation);self.assertIsNone(clarify)
        context=ConversationContext(anchor='What is the license of Toolkit?')
        self.assertEqual(resolve_question('What format does it support?',context)[0],'What format does Toolkit support?')
        context=ConversationContext(anchor='What is the title of this equipment checklist?')
        self.assertEqual(resolve_question('What does it recommend for winter storage?',context)[0],
                         'What does this equipment checklist recommend for winter storage?')
        context=ConversationContext(anchor='What is Alpha and Beta?')
        self.assertIsNotNone(resolve_question('What format does it support?',context)[2])

    def test_prepositional_definition_modifiers_remain_part_of_subject(self):
        cases=[('What is a tool for measuring pressure?','How does it work?','How does a tool for measuring pressure work?'),
               ('What is a pump in a cooling system?','What power does it use?','What power does a pump in a cooling system use?'),
               ('What is a filter for drinking water?','What are its limitations?','What are the limitations of a filter for drinking water?')]
        for anchor,question,expected in cases:
            self.assertEqual(resolve_question(question,ConversationContext(anchor=anchor))[0],expected)

    def test_successful_abstention_across_sources_is_not_runtime_error(self):
        passages=[{'path':'one','excerpt':'Inspection every 10 days.'},{'path':'two','excerpt':'Inspection every 20 days.'}]
        records=collect_records(plan_question('Which edition supersedes the other?'),passages,None,RAG,
                                lambda *a:{'done':True,'response':json.dumps({'quote':''})})
        self.assertEqual(records[0]['status'],'not_established')
        self.assertEqual(assemble(records)[1],'unsupported')
        self.assertEqual(len(records[0]['source_checks']),2)
        self.assertIn('does not establish absence',assemble(records)[0])

    def test_missing_source_and_transport_still_block_coverage(self):
        parts=plan_question('Which edition supersedes the other?');parts[0]['retrieval_missing_sources']=['two']
        passages=[{'path':'one','excerpt':'Inspection every 10 days.'}]
        records=collect_records(parts,passages,None,RAG,lambda *a:{'done':True,'response':'{"quote":""}'})
        self.assertEqual(records[0]['status'],'incomplete_coverage')
        records=collect_records(plan_question('What interval?'),passages,None,RAG,lambda *a:(_ for _ in ()).throw(OSError()))
        self.assertEqual(assemble(records)[1],'error')

    def test_one_supported_comparison_side_stays_partial(self):
        responses=iter(['Inspection every 10 days.',''])
        records=collect_records(plan_question('What interval?'),[{'path':'one','excerpt':'Inspection every 10 days.'},{'path':'two','excerpt':'No interval supplied.'}],None,RAG,
                                lambda *a:{'done':True,'response':json.dumps({'quote':next(responses)})})
        self.assertEqual(records[0]['status'],'incomplete_coverage')
        self.assertEqual(assemble(records)[1],'partial')


if __name__=='__main__':unittest.main()
