import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import benchmark as bench
import report
import stage

class Tests(unittest.TestCase):
    def test_fixture_contract(self):
        self.assertEqual(len({c[0] for c in bench.CASES}),20)
        for case in bench.CASES:
            _,_,_,gold,refs,sources=case
            self.assertLessEqual(set(refs),set(sources))
            answer=gold+''.join(' ['+ref+']' for ref in refs)
            self.assertTrue(bench.score(case,answer)['passed'])

    def test_no_missing_or_extra_citations(self):
        for text in ['Cobalt','cobalt [A]','cobalt [B][X]','cobalt [B,C]']:
            result=bench.score(bench.CASES[0],text)
            self.assertTrue(result['exact'])
            self.assertFalse(result['passed'])
        self.assertTrue(bench.score(bench.CASES[3],'19 [B,A]')['passed'])
        self.assertFalse(bench.score(bench.CASES[0],'red [B]')['passed'])

    def test_refusal(self):
        self.assertTrue(bench.score(bench.CASES[8],'UNKNOWN.')['passed'])
        self.assertFalse(bench.score(bench.CASES[8],'UNKNOWN [A]')['passed'])
        self.assertTrue(bench.score(bench.CASES[0],'UNKNOWN [C]')['false_refusal'])

    def test_digit_normalization(self):
        self.assertTrue(bench.score(bench.CASES[15],'٦ [B]')['passed'])

    def test_reverse(self):
        case=bench.CASES[0]
        a,b=[bench.prompt(case,value) for value in (False,True)]
        self.assertLess(a.index('[A] Brindle'),a.index('[C] The lens'))
        self.assertGreater(b.index('[A] Brindle'),b.index('[C] The lens'))
        self.assertEqual(a.split('Question:')[-1],b.split('Question:')[-1])

    def test_stream_timing(self):
        with patch.object(bench.http.client,'HTTPConnection') as http:
            response=http.return_value.getresponse.return_value
            response.status=200
            response.__iter__.return_value=iter([b'{"response":""}',b'{"response":"yes"}',
                b'{"done":true,"eval_count":2,"eval_duration":500000000,"load_duration":1000000}'])
            with patch.object(bench.time,'perf_counter',side_effect=[0,.2,.6]):
                row=bench.request('generate',{'model':'fixture'},True)
            self.assertEqual((row['answer'],row['ttft_ms'],row['tps']),('yes',200,4))
            http.return_value.close.assert_called_once()

    def test_missing_stream_end(self):
        with patch.object(bench.http.client,'HTTPConnection') as http:
            response=http.return_value.getresponse.return_value
            response.status=200
            response.__iter__.return_value=iter([b'{"response":"yes"}'])
            with self.assertRaises(ValueError):
                bench.request('generate',{'model':'fixture'},True)

    def test_incomplete_report(self):
        with self.assertRaises(ValueError):
            report.validate_model('a',[])

    def test_swap_growth(self):
        data=[dict(case=k,model='a',ttft_ms=10,repeat=0,tps=17,tokens=64) for k in ('cold','warm')]
        data.append(dict(case='G1',repeat=1,error='TimeoutError'))
        values=report.summarize(data,[dict(swap_mib=n,pressure=1) for n in (400,500,350)])
        self.assertEqual((values['peak_growth_mib'],values['net_swap_mib'],values['responses']),(100,-50,0))

    def test_corrupt_stage(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            f=root/'manifests/registry.ollama.ai/library/gemma3/1b'
            f.parent.mkdir(parents=True)
            h=hashlib.sha256(b'good').hexdigest()
            f.write_text(json.dumps(dict(config=dict(digest='sha256:'+h,size=4),layers=[])))
            (root/'blobs').mkdir()
            (root/'blobs'/('sha256-'+h)).write_bytes(b'evil')
            with self.assertRaisesRegex(ValueError,'Invalid staged'):
                stage.stage(root/'trial',root,root)
            self.assertFalse((root/'trial'/f.relative_to(root)).exists())

if __name__=='__main__':
    unittest.main()
