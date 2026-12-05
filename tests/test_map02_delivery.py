import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import contextlib
import io
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from validate_map02_delivery import validate, main


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.data=b'PMTiles\x03'+bytes(range(256))*128
        self.path=Path(self.temp.name)/'region.pmtiles';self.path.write_bytes(self.data)
        self.sha=hashlib.sha256(self.data).hexdigest()
        self.requests=[]

    def run_delivery(self,fault=None):
        def handler(request):
            self.requests.append(request)
            body=self.data;code=200
            headers={'content-length':str(len(body)),'accept-ranges':'bytes','etag':'"fixture"',
                     'access-control-allow-origin':'*','access-control-expose-headers':'Accept-Ranges, Content-Length, Content-Range, ETag, Last-Modified'}
            if request.headers.get('range'):
                start,end=map(int,request.headers['range'][6:].split('-'));body=body[start:end+1];code=206
                headers.update({'content-range':f'bytes {start}-{end}/{len(self.data)}','content-length':str(len(body))})
            if fault=='cors':headers.pop('access-control-allow-origin')
            if fault=='range' and code==206:headers['content-range']='bytes 1-2/3'
            if fault=='ignored-range' and code==206:code=200
            if fault=='etag' and request.method=='GET':headers['etag']='"changed"'
            if fault=='compression':headers['content-encoding']='gzip'
            if fault=='corrupt' and request.method=='GET':body=bytes([body[0]^1])+body[1:]
            if fault=='redirect':code=302;headers['location']='https://other.invalid/'
            if request.method=='HEAD':body=b''
            return httpx.Response(code,headers=headers,stream=httpx.ByteStream(body))
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            return validate(client,'https://maps.offlinklabs.com/fixture',self.path,len(self.data),self.sha)

    def test_good_delivery_full_and_three_ranges(self):
        self.assertTrue(self.run_delivery()['passed'])
        self.assertEqual(len(self.requests),5)
        self.assertTrue(all(r.headers['origin']=='https://offlinklabs.com' for r in self.requests))

    def test_broken_delivery_rejected(self):
        for fault in ['cors','range','ignored-range','etag','compression','corrupt','redirect']:
            with self.subTest(fault=fault):self.assertFalse(self.run_delivery(fault)['passed'])

    def test_wrong_local_hash_never_contacts_host(self):
        self.path.write_bytes(b'wrong')
        self.assertFalse(self.run_delivery()['passed']);self.assertEqual(self.requests,[])

    def test_cli_open_release_gates_prevent_client_creation(self):
        plan=Path(__file__).resolve().parents[1]/'docs/evidence/maps/map02/release-plan.json'
        argv=['validate','--plan',str(plan),'--archive','unused=/tmp/unused','--confirm-approved-publication']
        with mock.patch.object(sys,'argv',argv),mock.patch('validate_map02_delivery.httpx.Client') as client,contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:main()
            self.assertEqual(error.exception.code,2)
            client.assert_not_called()

    def test_cli_requires_explicit_publication_confirmation(self):
        argv=['validate','--plan','unused','--archive','unused=/tmp/unused']
        with mock.patch.object(sys,'argv',argv),mock.patch('validate_map02_delivery.httpx.Client') as client,contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:main()
            self.assertEqual(error.exception.code,2)
            client.assert_not_called()
