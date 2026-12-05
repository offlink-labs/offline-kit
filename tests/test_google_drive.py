import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.google_drive import DriveConnection, DriveError, MAX_BYTES, SCOPE

class DriveTests(unittest.TestCase):
    def connection(self):
        transport = Mock(return_value={'id': 'copy_123'})
        drive = DriveConnection(lambda: {}, transport)
        drive.token, drive.account, drive.expires = 'test-token', 'fixture@example.invalid', time.time()+60
        return drive, transport

    def test_status_and_disconnect_never_connect(self):
        drive, transport = self.connection()
        self.assertTrue(drive.status()['connected'])
        drive.disconnect()
        self.assertFalse(drive.status()['connected'])
        self.assertIsNone(drive.token)
        transport.assert_not_called()

    def test_conversions_create_separate_named_copies(self):
        for extension, target in [('docx','document'),('xlsx','spreadsheet'),('pptx','presentation')]:
            drive, transport = self.connection()
            result = drive.upload('fixture.'+extension, b'original bytes', drive.account)
            self.assertEqual(result['url'], 'https://docs.google.com/'+target+'/d/copy_123/edit')
            args, kwargs = transport.call_args
            self.assertIn('/files?uploadType=multipart', args[0])
            self.assertIn(b'original bytes', args[1])
            self.assertIn(b'fixture (OFFLINE-KIT copy)', args[1])
            self.assertIn(('application/vnd.google-apps.'+target).encode(), args[1])
            self.assertEqual(kwargs['token'], 'test-token')

    def test_account_change_expiration_and_unsupported_files_block_upload(self):
        drive, transport = self.connection()
        with self.assertRaises(DriveError):drive.upload('a.docx', b'x', 'other@example.invalid')
        with self.assertRaises(DriveError):drive.upload('a.pdf', b'x', drive.account)
        with self.assertRaises(DriveError):drive.upload('a.docx', b'x'*(MAX_BYTES+1), drive.account)
        drive.expires = 0
        with self.assertRaises(DriveError):drive.upload('a.docx', b'x', drive.account)
        transport.assert_not_called()

    def test_connect_requires_desktop_client(self):
        drive, transport = self.connection()
        with self.assertRaises(DriveError):drive.connect()
        transport.assert_not_called()

    def test_untrusted_result_cannot_create_external_link(self):
        drive, transport = self.connection()
        transport.return_value={'id':'../../evil?url=https://evil.invalid'}
        with self.assertRaises(DriveError):drive.upload('a.docx', b'x', drive.account)

    def test_oauth_pkce_state_and_session_token_lifecycle(self):
        from urllib.parse import parse_qs, urlsplit, urlencode
        from urllib.request import urlopen
        from urllib.error import HTTPError
        import base64
        import hashlib
        def transport(url, data=None, **kwargs):
            if url.endswith('/token'):
                form = parse_qs(data.decode())
                actual = base64.urlsafe_b64encode(hashlib.sha256(form['code_verifier'][0].encode()).digest()).rstrip(b'=').decode()
                self.assertEqual(actual, query['code_challenge'][0])
                self.assertEqual(form['code'], ['fixture-code'])
                return {'access_token':'fixture-access','scope':SCOPE,'expires_in':3600}
            return {'user':{'emailAddress':'fixture@example.invalid'}}
        drive=DriveConnection(lambda:{'installed':{'client_id':'fixture.apps.googleusercontent.com'}},transport)
        try:
            auth=drive.connect()
            query=parse_qs(urlsplit(auth).query)
            self.assertEqual(query['scope'],[SCOPE])
            self.assertEqual(query['access_type'],['online'])
            self.assertEqual(query['code_challenge_method'],['S256'])
            self.assertTrue(drive.status()['pending'])
            callback=query['redirect_uri'][0]
            with self.assertRaises(HTTPError):
                urlopen(callback+'?state=wrong&code=fixture-code')
            self.assertFalse(drive.status()['connected'])
            with urlopen(callback+'?'+urlencode({'state':query['state'][0],'code':'fixture-code'})) as response:
                self.assertIn(b'No file has been uploaded',response.read())
            self.assertTrue(drive.status()['connected'])
            self.assertNotIn('fixture-access',json.dumps(drive.status()))
            drive.disconnect()
            self.assertIsNone(drive.token)
        finally:
            drive.disconnect()
