import importlib.util
from pathlib import Path
import unittest
import tempfile
import json
import sys
from unittest import mock
from urllib import request

spec=importlib.util.spec_from_file_location('isolated',Path(__file__).resolve().parents[1]/'scripts/run_isolated_model_validation.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class IsolatedTransportTests(unittest.TestCase):
    def setUp(self):
        self.transport=mock.Mock();self.ledger={'requests':[]}
        self.adapter=module.IsolatedOpener(self.transport,11436,self.ledger,mock.Mock())
    def test_preserves_request_body_method_options_headers_and_original(self):
        body=b'{"model":"qwen","options":{"temperature":0},"prompt":"private"}'
        req=request.Request('http://127.0.0.1:11435/api/generate',data=body,headers={'Content-Type':'application/json'},method='POST')
        self.adapter.open(req,timeout=90)
        forwarded=self.transport.open.call_args.args[0]
        self.assertEqual(forwarded.full_url,'http://127.0.0.1:11436/api/generate')
        self.assertEqual(forwarded.data,body);self.assertEqual(forwarded.get_method(),'POST')
        self.assertEqual(forwarded.header_items(),req.header_items())
        self.assertEqual(req.full_url,'http://127.0.0.1:11435/api/generate')
        self.assertNotIn('private',str(self.ledger))
    def test_tags_and_explicit_data_forward_unchanged(self):
        self.adapter.open('http://127.0.0.1:11435/api/tags',data=b'x',timeout=5)
        self.transport.open.assert_called_once_with('http://127.0.0.1:11436/api/tags',data=b'x',timeout=5)
    def test_other_endpoints_and_query_strings_blocked(self):
        for url in ['https://127.0.0.1:11435/api/tags','http://localhost:11435/api/tags','http://127.0.0.1:11435/api/pull','http://127.0.0.1:11435/api/tags?x=1']:
            with self.assertRaises(ValueError):self.adapter.open(url)
        self.transport.open.assert_not_called()
    def test_transport_error_recorded_without_sensitive_exception_text(self):
        self.transport.open.side_effect=RuntimeError('private content')
        with self.assertRaises(RuntimeError):self.adapter.open('http://127.0.0.1:11435/api/tags')
        self.assertEqual(self.ledger['requests'][0]['error_type'],'RuntimeError')
        self.assertNotIn('private content',str(self.ledger))
    def test_main_runs_frozen_runner_with_preserved_handlers_and_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();scripts=root/'scripts';scripts.mkdir()
            runner=scripts/'frozen.py';runner.write_text('# unchanged runner\n')
            ledger=root/'ledger.json';handler=request.ProxyHandler({})
            transport=mock.Mock()
            def execute(path,run_name):
                self.assertEqual(path,str(runner));self.assertEqual(run_name,'__main__')
                self.assertEqual(sys.argv,[str(runner),'--example','value'])
                self.assertEqual(sys.path[:3],[str(scripts),str(root/'src'),str(root)])
                request.build_opener(handler).open('http://127.0.0.1:11435/api/tags',timeout=5)
            with mock.patch.object(sys,'argv',['adapter','--port','11436','--ledger',str(ledger),'--',str(runner),'--example','value']), mock.patch.object(module.runpy,'run_path',side_effect=execute), mock.patch.object(request,'build_opener',return_value=transport) as builder:
                module.main()
                builder.assert_called_once_with(handler)
            result=json.loads(ledger.read_text())
            self.assertEqual(result['status'],'completed');self.assertEqual(result['request_count'],1)
            self.assertEqual(result['requests'][0]['sent_url'],'http://127.0.0.1:11436/api/tags')
            self.assertEqual(runner.read_text(),'# unchanged runner\n')
    def test_redirect_policy_is_not_replaced(self):
        class NoRedirect(request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):return None
        handler=NoRedirect();opener=request.build_opener(handler)
        adapter=module.IsolatedOpener(opener,11436,{'requests':[]},lambda:None)
        self.assertIs(adapter.opener,opener)
        self.assertIn(handler,opener.handlers)
        self.assertEqual(sum(isinstance(h,request.HTTPRedirectHandler) for h in opener.handlers),1)

if __name__=='__main__':unittest.main()
