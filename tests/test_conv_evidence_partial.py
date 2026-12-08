"""Complete evidence groups and explicit partial outcomes, with fake inference."""
import io,json,unittest
from scripts import ai

class EvidencePartialTests(unittest.TestCase):
    def response(self,data,passages=None):
        config=ai.load_config();config['rag']['experimental_partial_answers']=True
        return ai.generate_answer('Which audio formats and duration?' ,passages or [{'excerpt':'Images use PNG.'}],None,config,lambda *a,**k:io.BytesIO(json.dumps({'response':json.dumps(data),'done':True}).encode()))
    def test_experimental_schema_is_disabled_in_ordinary_chat(self):
        seen=[]
        def transport(req, **kwargs):
            seen.append(json.loads(req.data))
            return io.BytesIO(json.dumps({'response':json.dumps({'answer':'PNG.'}),'done':True}).encode())
        ai.generate_answer('Which image and audio formats?', [{'excerpt':'PNG images.'}],None,ai.load_config(),transport)
        self.assertNotIn('missing',seen[0]['format']['properties'])
        with self.assertRaises(ai.AIError):
            ai.generate_answer('Which image and audio formats?', [{'excerpt':'PNG images.'}],None,ai.load_config(),
                lambda *a,**k:io.BytesIO(json.dumps({'response':json.dumps({'answer':'PNG.','missing':'audio formats'}),'done':True}).encode()))

    def test_partial_preserves_answer_and_names_gap(self):
        value=self.response({'answer':'PNG images.','missing':'audio formats'})
        self.assertEqual(value.outcome,'partial');self.assertEqual(value.unresolved_parts,['audio formats'])
        self.assertIn('PNG images.',value);self.assertIn('Not established by the retrieved evidence',value)
    def test_unsupported_is_not_empty_answer_or_runtime_error(self):
        value=self.response({'answer':'','missing':['duration']})
        self.assertEqual(value.outcome,'unsupported');self.assertNotIn('Partial answer',value)
    def test_invalid_gaps_fail_closed(self):
        for missing in [123,[False],[''],['x'*161],['a']*5]:
            with self.subTest(missing=missing),self.assertRaises(ai.AIError):self.response({'answer':'PNG','missing':missing})
    def test_unrequested_gap_is_rejected(self):
        with self.assertRaises(ai.AIError):
            self.response({'answer':'PNG images.','missing':['battery lifetime']})
        value=self.response({'answer':'Supported answer.'})
        self.assertEqual(value.outcome,'answered')
        self.assertEqual(value.unresolved_parts,[])

    def test_multi_source_gap_keeps_source_positions(self):
        value=self.response({'source_1':'Six days.','source_2':'','missing':['duration']},[{'excerpt':'Six days.'},{'excerpt':'No duration supplied.'}])
        self.assertEqual(value.outcome,'partial');self.assertIn('Source 1: Six days.',value);self.assertIn('Source 2: No supported answer',value)
    def test_nested_conditions_and_multiple_sections_are_not_clipped(self):
        body='# Device\n\n'+('General information. '*100)+'\n\n## Authentication\n\nDevice authentication uses a token.\n\n### Conditions\n\nTokens expire after six hours.\n\n## Timeout\n\nA device timeout triggers one retry.\n\n## Other\n\nBlue icon.'
        row=('knowledge/device.md',body,None,None,None,1,'indexed',None,None,{'complete_selected':True})
        result=ai.bounded_context(row,'How does device authentication work and what happens on timeout?',6000)
        self.assertIn('Tokens expire after six hours.',result[0]);self.assertIn('one retry',result[0]);self.assertNotIn('Blue icon',result[0]);self.assertIn(result[0],body)
        self.assertIsNone(ai.bounded_context(row,'How does device authentication work and what happens on timeout?',80))
    def test_section_inflections_retain_both_requested_actions(self):
        text='# Device\n\n## Starting\n\nStart the indigo exporter with a source directory.\n\n## Completed files\n\nThe indigo exporter stores completed files in the output directory.'
        value=ai.complete_markdown_span(text,ai.query_terms('How is the indigo exporter started and where does it store completed files?'))
        self.assertIn('source directory',value);self.assertIn('output directory',value)

    def test_fenced_headings_do_not_end_table_or_qualification(self):
        body='# Guide\n\n## Widget settings\n\n| Widget | Limit |\n| A | 4 |\n\n```text\n## Not a heading\n```\n\nThe widget limit applies per account.\n\n## Other\n\nUnrelated.'
        result=ai.complete_markdown_span(body,['widget','limit'])
        self.assertIn('per account',result);self.assertIn('Not a heading',result);self.assertNotIn('Unrelated',result)
if __name__=='__main__':unittest.main()
