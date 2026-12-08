import io
import unittest
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request
from unittest.mock import patch

from offline_kit.download_transport import _ReviewedRedirect, open_https


class DownloadTransportTests(unittest.TestCase):
    def setUp(self):
        self.request = Request('https://publisher.example/artifact')
        self.policy = _ReviewedRedirect(self.request.full_url, ('https://mirror.example/artifact',))

    @patch.object(HTTPRedirectHandler, 'redirect_request')
    def test_reviewed_https_origins_can_redirect(self, delegate):
        for url in ('https://publisher.example:443/updated', 'https://mirror.example/updated'):
            with self.subTest(url=url), io.BytesIO() as response:
                self.assertIs(self.policy.redirect_request(self.request, response, 302, '', {}, url),
                              delegate.return_value)
        self.assertEqual(delegate.call_count, 2)

    @patch.object(HTTPRedirectHandler, 'redirect_request')
    def test_unreviewed_redirect_is_stopped_before_delegation(self, delegate):
        for url in ('http://publisher.example/artifact', 'https://publisher.example:8443/artifact',
                    'https://other.example/artifact', 'https://account@publisher.example/artifact'):
            with self.subTest(url=url), io.BytesIO() as response:
                with self.assertRaisesRegex(HTTPError, 'Unsafe redirect'):
                    self.policy.redirect_request(self.request, response, 302, '', {}, url)
                self.assertTrue(response.closed)
        delegate.assert_not_called()

    @patch('offline_kit.download_transport.build_opener')
    def test_unsafe_initial_origin_never_creates_a_transport(self, opener):
        for url in ('http://publisher.example/artifact', 'https://%70ublisher.example/artifact'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                open_https(Request(url), timeout=1)
        opener.assert_not_called()
