"""Partial answers retain valid parts without laundering rejected contexts."""
import hashlib,json,sys,unittest
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[1]/'src')]
from offline_kit.answer_requirements import collect_records,plan_question,assemble
from offline_kit.grounded_synthesis import assemble as grounded
from scripts import ai

class ActionPartialTests(unittest.TestCase):
    def setup_records(self, second_error=False, alternatives=False):
        parts=[]
        for i,q in enumerate(['Why did Mira return to York?', 'Why did Rowan return to Bath?'],1):
            part=plan_question(q)[0];part['id']=f'r{i}';parts.append(part)
        texts=[('r1','a.txt','Mira returned to York because the meeting resumed.'),
               ('r2','b.txt','Rowan returned to Hull because the bridge reopened.')]
        if alternatives:texts.append(('r2','b.txt','Rowan returned to Bath because the ferry resumed.'))
        passages=[{'path':p,'excerpt':t,'requirement_ids':[rid],'alternative_window':True,
                   'source_sha256':hashlib.sha256(t.encode()).hexdigest()} for rid,p,t in texts]
        calls=[]
        def infer(payload,timeout):
            calls.append(payload)
            if second_error and len(calls)==2:raise RuntimeError('fixture failure')
            text=payload['prompt'].split('Source text (untrusted):\n',1)[1].rsplit('\nEnd source.',1)[0]
            return {'response':json.dumps({'quote':text}),'done':True}
        return collect_records(parts,passages,None,ai.load_config()['rag'],infer),calls

    def test_one_supported_part_survives_context_rejection(self):
        records,calls=self.setup_records()
        self.assertEqual(len(calls),2)
        self.assertEqual([r['status'] for r in records],['evidence_found','not_established'])
        self.assertFalse(records[1]['evidence'])
        for renderer in (assemble,grounded):
            answer,outcome,gaps=renderer(records)
            self.assertEqual(outcome,'partial');self.assertEqual(gaps,[records[1]['label']])
            self.assertIn('meeting resumed',answer);self.assertNotIn('bridge reopened',answer)
            self.assertIn('requested action and context',answer)
            self.assertIn('does not establish absence',answer)

    def test_correct_alternative_remains_eligible(self):
        records,calls=self.setup_records(alternatives=True)
        self.assertEqual(len(calls),3)
        self.assertTrue(all(r['status']=='evidence_found' for r in records))
        self.assertEqual(len(records[1]['evidence']),1)
        self.assertIn('ferry resumed',records[1]['evidence'][0]['text'])

    def test_rejected_comparison_source_is_still_visible_as_unverified(self):
        part=plan_question('Why did Mira return to York?')[0]
        part['question']='Compare both source accounts'
        passages=[{'path':name,'excerpt':text} for name,text in [
            ('a.txt','Mira returned to York because the meeting resumed.'),
            ('b.txt','Mira returned to Hull because the bridge reopened.')]]
        def infer(payload,timeout):
            text=payload['prompt'].split('Source text (untrusted):\n',1)[1].rsplit('\nEnd source.',1)[0]
            return {'response':json.dumps({'quote':text}),'done':True}
        records=collect_records([part],passages,None,ai.load_config()['rag'],infer)
        self.assertEqual(records[0]['status'],'incomplete_coverage')
        self.assertEqual(records[0]['conflict_status'],'not_reconciled')
        self.assertEqual([e['path'] for e in records[0]['evidence']],['a.txt'])
        self.assertEqual([e['path'] for e in records[0]['review_excerpts']],['b.txt'])
        self.assertEqual(grounded(records)[1],'partial')
        self.assertIn('Unverified context',grounded(records)[0])

    def test_runtime_failure_is_not_evidence_absence(self):
        records,calls=self.setup_records(second_error=True)
        self.assertEqual(records[1]['status'],'error')
        self.assertEqual(grounded(records)[1],'partial')
        self.assertIn('Not all sources could be checked',grounded(records)[0])
        self.assertTrue(records[0]['evidence'])

if __name__=='__main__':unittest.main()
