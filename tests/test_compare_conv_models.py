import io
import json
from pathlib import Path
import unittest
from unittest import mock
from scripts import compare_conv_models as comparison


class IsolatedComparisonTests(unittest.TestCase):
    def test_sampling_overrides_are_request_local(self):
        config=comparison.ai.load_config();before=json.dumps(config,sort_keys=True);requests=[]
        def infer(req,timeout):
            requests.append(json.loads(req.data))
            return io.BytesIO(json.dumps({'response':json.dumps({'answer':'Supported response.'}),'done':True}).encode())
        case={'id':'fixture','question':'How does the fixture work?','passages':[{'excerpt':'The fixture runs locally.'}]}
        with mock.patch.object(comparison.ai,'_local_urlopen',side_effect=infer):
            first=comparison.run_case(case,'qwen3:4b-instruct-2507-q4_K_M',{'temperature':0,'seed':0},config)
            second=comparison.run_case(case,'gemma3:1b',{},config)
        self.assertNotIn('error',first)
        self.assertNotIn('error',second)
        self.assertEqual(requests[0]['options'],{'num_predict':256,'num_ctx':2048,'temperature':0,'seed':0})
        self.assertEqual(requests[1]['options'],{'num_predict':256,'num_ctx':2048})
        self.assertEqual(requests[0]['prompt'],requests[1]['prompt'])
        self.assertEqual(requests[0]['format'],requests[1]['format'])
        self.assertEqual(json.dumps(config,sort_keys=True),before)
        self.assertEqual(config['rag']['default_model'],'gemma3:1b')

    def test_failures_remain_visible_without_retry(self):
        case={'id':'fixture','question':'Question','passages':[{'excerpt':'Evidence.'}]}
        with mock.patch.object(comparison.ai,'_local_urlopen',side_effect=TimeoutError('fixture')) as transport:
            result=comparison.run_case(case,'gemma3:1b',{},comparison.ai.load_config())
        self.assertIn('error',result)
        self.assertEqual(transport.call_count,1)
        self.assertEqual(result['review'],'pending')


if __name__=='__main__':unittest.main()
