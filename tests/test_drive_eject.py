import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from starlette.requests import Request
from offline_kit.drive_eject import open_eject_terminal
from offline_kit.web import create_app


class EjectTests(unittest.TestCase):
    def test_handoff_is_off_drive_and_does_not_release_helpers(self):
        # Simulate macOS even when the test host has no /private/tmp.
        mkstemp = tempfile.mkstemp
        with tempfile.TemporaryDirectory() as directory:
            def create_wrapper(*, prefix, suffix, dir):
                self.assertEqual(dir, '/private/tmp')
                return mkstemp(prefix=prefix, suffix=suffix, dir=directory)

            with (
                patch('offline_kit.drive_eject.sys.platform', 'darwin'),
                patch.object(Path, 'is_file', return_value=True),
                patch('offline_kit.drive_eject.tempfile.mkstemp', side_effect=create_wrapper),
                patch('offline_kit.drive_eject.subprocess.run') as run,
            ):
                open_eject_terminal(Path('/Volumes/Test Drive/kit'))
            args = run.call_args.args[0]
            wrapper = Path(args[-1])
            self.assertEqual(args[:3], ['/usr/bin/open', '-a', 'Terminal'])
            self.assertEqual(run.call_args.kwargs['cwd'], '/private/tmp')
            self.assertEqual(wrapper.parent, Path(directory))
            self.assertIn("'/Volumes/Test Drive/kit/scripts/eject_offline.sh' --keep-ai-helpers", wrapper.read_text())
            self.assertEqual(wrapper.stat().st_mode & 0o777, 0o700)

    def test_non_volume_rejected(self):
        with self.assertRaises(ValueError):
            open_eject_terminal(Path('/private/tmp'))

    def test_route_requires_csrf_confirmation_and_preserves_session_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            app = create_app(Path(directory), login_password='fixture-only')
            endpoints = {r.path: r.endpoint for r in app.routes if hasattr(r, 'endpoint')}
            token = endpoints['/api/session']()['csrf_token']
            def request(token):
                return Request({'type':'http', 'scheme':'http', 'path':'/api/drive/eject', 'headers':[(b'host',b'127.0.0.1'),(b'origin',b'http://127.0.0.1'),(b'x-csrf-token',token.encode())]})
            endpoint = endpoints['/api/drive/eject']
            with patch('offline_kit.drive_eject.open_eject_terminal') as handoff, patch('offline_kit.browser_session.BrowserLogin.revoke') as revoke:
                for req, payload, status in [(request('bad'), {'confirm':True},403),(request(token),{},400)]:
                    with self.assertRaises(HTTPException) as error:
                        endpoint(req,payload)
                    self.assertEqual(error.exception.status_code,status)
                handoff.assert_not_called()
                handoff.side_effect = OSError('Terminal unavailable')
                with self.assertRaises(HTTPException):
                    endpoint(request(token),{'confirm':True})
                revoke.assert_not_called()
                handoff.side_effect = None
                self.assertEqual(endpoint(request(token),{'confirm':True})['status'],'eject_requested')
                revoke.assert_called_once()

if __name__ == '__main__':
    unittest.main()
