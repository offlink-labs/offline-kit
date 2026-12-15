"""M1 downloader acceptance cases against a local HTTP test server.

The test transport rewrites the manifest-style HTTPS fixture URL to loopback
HTTP, then maps the response URL back to its HTTPS identity. No external
network is used; these tests exercise urllib's HTTP parsing and the downloader
state/stream handling together.
"""
import hashlib
import http.server
import importlib.util
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen as real_urlopen
from unittest import mock


SRC = Path(__file__).resolve().parents[1] / "scripts" / "library.py"
spec = importlib.util.spec_from_file_location("offline_kit_library_http", SRC)
library = importlib.util.module_from_spec(spec)
spec.loader.exec_module(library)


class FixtureState:
    body = b"version-one"
    requests = []


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        pass

    def do_GET(self):
        FixtureState.requests.append((self.path, dict(self.headers.items())))
        if self.path == "/missing":
            self.send_error(404)
            return
        if self.path == "/not-modified" and self.headers.get("If-None-Match") == '"stable"':
            self.send_response(304)
            self.send_header("ETag", '"stable"')
            self.end_headers()
            return
        if self.path == "/range":
            body = b"range-response"
            start = int(self.headers.get("Range", "bytes=0-").split("=", 1)[1].split("-", 1)[0])
            self.send_response(206 if start else 200)
            if start:
                self.send_header("Content-Range", f"bytes {start}-{len(body)-1}/{len(body)}")
            self.send_header("ETag", '"range-v1"')
            self.send_header("Content-Length", str(len(body) - start))
            self.end_headers()
            self.wfile.write(body[start:])
            return
        if self.path == "/interrupt":
            self.send_response(200)
            self.send_header("Content-Length", "100")
            self.end_headers()
            self.wfile.write(b"short-body")
            self.wfile.flush()
            self.close_connection = True
            return
        if self.path == "/unknown-length":
            body = b"unknown-length-body"
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path in ("/asset", "/not-modified"):
            if self.path == "/asset" and self.headers.get("If-None-Match") == '"v2"':
                self.send_response(304)
                self.send_header("ETag", '"v2"')
                self.end_headers()
                return
            body = FixtureState.body if self.path == "/asset" else b"unchanged"
            etag = '"v2"' if self.path == "/asset" and body == b"version-two" else ('"v1"' if self.path == "/asset" else '"stable"')
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("ETag", etag)
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)


class LocalServer(http.server.ThreadingHTTPServer):
    daemon_threads = True


class ResponseURLProxy:
    def __init__(self, response, url, read_tracker):
        self.response = response
        self.url = url
        self.read_tracker = read_tracker

    def __getattr__(self, name):
        return getattr(self.response, name)

    def geturl(self):
        return self.url

    def read(self, size=-1):
        chunk = self.response.read(size)
        self.read_tracker.append(len(chunk))
        return chunk

    def __enter__(self):
        self.response.__enter__()
        return self

    def __exit__(self, *args):
        return self.response.__exit__(*args)


class LibraryHTTPAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        FixtureState.body = b"version-one"
        FixtureState.requests = []
        self.server = LocalServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.old_root, self.old_mount, self.old_state = library.ROOT, library.MOUNT_ROOT, library.STATEFILE
        library.ROOT = self.root
        library.MOUNT_ROOT = self.root
        library.STATEFILE = self.root / "index" / "library-state.json"
        self.response_read_sizes = []

    def tearDown(self):
        library.ROOT, library.MOUNT_ROOT, library.STATEFILE = self.old_root, self.old_mount, self.old_state
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def asset(self, endpoint, **overrides):
        item = {"id": "fixture", "url": f"https://example.invalid/{endpoint}",
                "path": "knowledge/http-fixture/data.bin", "max_mb": 1,
                "refresh_days": 90}
        item.update(overrides)
        return item

    def use_local_transport(self):
        """Keep _request/urllib behavior while routing its HTTPS URL to loopback."""
        local_root = f"http://127.0.0.1:{self.server.server_port}"

        def local_urlopen(request, timeout=None, context=None, mirror_urls=()):
            parsed = urlparse(request.full_url)
            local_request = Request(local_root + parsed.path, headers=dict(request.header_items()),
                                    method=request.get_method())
            response = real_urlopen(local_request, timeout=timeout)
            original_geturl = response.geturl

            def fixture_url():
                final = urlparse(original_geturl())
                return f"https://example.invalid{final.path}"

            return ResponseURLProxy(response, fixture_url(), self.response_read_sizes)

        return mock.patch.object(library, "open_https", side_effect=local_urlopen)

    def test_server_covers_200_and_unknown_content_length(self):
        asset = self.asset("unknown-length")
        with self.use_local_transport():
            library.download(asset, {"assets": {}})
        self.assertEqual(library.path_of(asset).read_bytes(), b"unknown-length-body")

    def test_server_covers_206_range_resume_with_validator(self):
        asset = self.asset("range")
        destination = library.path_of(asset)
        destination.parent.mkdir(parents=True)
        destination.with_name(destination.name + ".part").write_bytes(b"range-")
        state = {"assets": {"fixture": {"partial_etag": '"range-v1"', "bytes": 6}}}
        with self.use_local_transport():
            library.download(asset, state)
        self.assertEqual(destination.read_bytes(), b"range-response")
        self.assertEqual(state["assets"]["fixture"]["download_status"], "VERIFIED")
        self.assertEqual(FixtureState.requests[-1][1].get("Range"), "bytes=6-")

    def test_server_covers_304_conditional_refresh(self):
        asset = self.asset("not-modified", refresh_days=0)
        destination = library.path_of(asset)
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"unchanged")
        state = {"assets": {"fixture": {"etag": '"stable"', "checked_at": 0}}}
        with self.use_local_transport():
            library.download(asset, state, refresh=True)
        self.assertEqual(destination.read_bytes(), b"unchanged")
        self.assertEqual(FixtureState.requests[-1][1].get("If-None-Match"), '"stable"')

    def test_server_covers_404_and_interrupted_body_preservation(self):
        destination_asset = self.asset("missing")
        destination = library.path_of(destination_asset)
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"known-good")
        with self.use_local_transport():
            with self.assertRaises(HTTPError):
                library.download(destination_asset, {"assets": {}}, refresh=True, retries=0)
            with self.assertRaisesRegex(RuntimeError, "Incomplete download"):
                library.download(destination_asset | {"url": "https://example.invalid/interrupt"},
                                 {"assets": {}}, refresh=True, retries=0)
        self.assertEqual(destination.read_bytes(), b"known-good")

    def test_second_install_skips_repeat_transfer_and_refresh_replaces_atomically(self):
        asset = self.asset("asset")
        state = {"assets": {}}
        with self.use_local_transport():
            library.download(asset, state)
            first_count = len(FixtureState.requests)
            library.download(asset, state)
            self.assertEqual(len(FixtureState.requests), first_count)
            FixtureState.body = b"version-two"
            library.download(asset | {"refresh_days": 0}, state, refresh=True)
            library.download(asset | {"refresh_days": 0}, state, refresh=True)
        self.assertEqual(library.path_of(asset).read_bytes(), b"version-two")
        self.assertIn("If-None-Match", FixtureState.requests[-1][1])

    def test_pinned_stream_without_length_accepts_exact_budget_only_after_hash_check(self):
        body = b"unknown-length-body"
        for expected in (body+b"missing", b"x"*len(body), body):
            with self.subTest(expected=expected), self.use_local_transport():
                asset = self.asset("unknown-length", max_bytes=len(expected),
                                   expected_bytes=len(expected),
                                   expected_sha256=hashlib.sha256(expected).hexdigest())
                budget = {"remaining": len(expected)}
                if expected != body:
                    with self.assertRaisesRegex(RuntimeError, "SHA256 mismatch"):
                        library.download(asset, {"assets": {}}, budget=budget, retries=0)
                    self.assertFalse(library.path_of(asset).exists())
                else:
                    library.download(asset, {"assets": {}}, budget=budget, retries=0)
                    self.assertEqual(library.path_of(asset).read_bytes(), body)
                    self.assertEqual(budget["remaining"], 0)

    def test_unknown_length_budget_never_reads_or_publishes_over_budget(self):
        asset = self.asset("unknown-length")
        self.response_read_sizes = []
        with self.use_local_transport():
            with self.assertRaisesRegex(RuntimeError, "job transfer budget"):
                library.download(asset, {"assets": {}}, budget={"remaining": 4}, retries=0)
        self.assertLessEqual(sum(self.response_read_sizes), 4)
        self.assertFalse(library.path_of(asset).exists())

if __name__ == "__main__":
    unittest.main()
