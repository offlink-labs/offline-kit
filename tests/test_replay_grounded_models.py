import copy
import json
import unittest
from urllib.request import Request
from scripts.replay_grounded_models import ExactReplay, ReplayMismatch, OPTIONS, digest, semantic_records


class ReplayGroundedTests(unittest.TestCase):
    def setUp(self):
        self.plan = {'models': {'candidate': 'local-model'}, 'model_digests': {'local-model': 'pin'}}
        self.baseline = {'arm': 'candidate', 'model': 'local-model', 'total_calls': 2, 'model_calls': [
            {'prompt_sha256': digest(p.encode()), 'response': r, 'done': True, 'done_reason': 'stop'}
            for p,r in [('first','{"span_id":"s1"}'),('second','{"span_id":""}')]]}
        self.replay = ExactReplay(self.baseline,self.plan)

    def request(self, prompt, **updates):
        data = {'model':'local-model','options':OPTIONS,'prompt':prompt};data.update(updates)
        return Request('http://127.0.0.1:11435/api/generate', data=json.dumps(data).encode())

    def test_exact_responses_and_count(self):
        self.assertEqual(json.load(self.replay.open(self.request('first')))['response'], '{"span_id":"s1"}')
        self.replay.open(self.request('second'));self.replay.finish()

    def test_reordered_or_changed_prompt_rejected(self):
        for prompt in ('second','first altered'):
            with self.assertRaises(ReplayMismatch):self.replay.open(self.request(prompt))

    def test_model_and_sampling_changes_rejected(self):
        for update in ({'model':'other'},{'options':{**OPTIONS,'temperature':0}}):
            with self.assertRaises(ReplayMismatch):self.replay.open(self.request('first',**update))

    def test_extra_and_missing_calls_rejected(self):
        with self.assertRaises(ReplayMismatch):self.replay.finish()
        self.replay.open(self.request('first'));self.replay.open(self.request('second'))
        with self.assertRaises(ReplayMismatch):self.replay.open(self.request('first'))

    def test_unexpected_url_rejected(self):
        with self.assertRaises(ReplayMismatch):self.replay.open('https://example.invalid')

    def test_controls_do_not_consume_response(self):
        self.replay.open('http://127.0.0.1:11435/api/tags')
        req=Request('http://127.0.0.1:11435/api/generate',data=b'{"model":"local-model","keep_alive":0}')
        self.replay.open(req);self.assertEqual(self.replay.index,0)

    def test_incomplete_baseline_rejected(self):
        self.replay.calls[0]['done']=False
        with self.assertRaises(ReplayMismatch):self.replay.open(self.request('first'))

    def test_comparison_excludes_only_elapsed_seconds(self):
        report={'records':[{'id':'x','seconds':1,'response':{'answer':'same'},'retrieved':['source']} ]}
        changed=copy.deepcopy(report);changed['records'][0]['seconds']=2
        self.assertEqual(semantic_records(report),semantic_records(changed))
        changed['records'][0]['retrieved']=['different']
        self.assertNotEqual(semantic_records(report),semantic_records(changed))


if __name__ == '__main__':unittest.main()
