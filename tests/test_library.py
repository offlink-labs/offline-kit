"""Local, no-network safety tests for the legacy library downloader."""
import contextlib
import importlib.util
import io
import json
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError


SRC = Path(__file__).resolve().parents[1] / "scripts" / "library.py"
spec = importlib.util.spec_from_file_location("offline_kit_library", SRC)
library = importlib.util.module_from_spec(spec)
spec.loader.exec_module(library)


class LibrarySafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "config").mkdir()
        self.manifest = self.root / "config" / "library-packs.json"
        self.manifest.write_text(json.dumps({"schema_version": 1, "packs": [{
            "id": "safe", "description": "fixture", "files": [{
                "id": "asset", "url": "https://example.invalid/asset.txt",
                "path": "knowledge/fixture/asset.txt", "max_mb": 1,
                "license": "fixture", "format": "txt",
            }],
        }]}))
        self.old_root, self.old_mount, self.old_manifest, self.old_state = library.ROOT, library.MOUNT_ROOT, library.MANIFEST, library.STATEFILE
        library.ROOT = self.root
        library.MOUNT_ROOT = self.root
        library.MANIFEST = self.manifest
        library.STATEFILE = self.root / "index" / "library-state.json"

    def tearDown(self):
        library.ROOT, library.MOUNT_ROOT, library.MANIFEST, library.STATEFILE = self.old_root, self.old_mount, self.old_manifest, self.old_state
        self.tmp.cleanup()

    def asset(self, **overrides):
        item = {"id": "asset", "url": "https://example.invalid/asset.txt",
                "path": "knowledge/fixture/asset.txt", "max_mb": 1}
        item.update(overrides)
        return item

    def invoke(self, *args):
        with mock.patch("sys.argv", ["library.py", *args]), io.StringIO() as output:
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                return library.main(), output.getvalue()

    def test_standard_ebooks_follows_only_same_file_refresh(self):
        path = '/ebooks/author/book/downloads/author_book.epub'
        url = 'https://standardebooks.org' + path
        token = '123.' + 'a' * 64
        for target in (path, '/another-file', 'https://other.example' + path):
            html = f'<meta http-equiv="refresh" content="0; url={target}?download-token={token}" />'
            page = io.BytesIO(html.encode())
            page.headers = {'Content-Type': 'application/xhtml+xml'}
            payload = object()
            with self.subTest(target=target), mock.patch.object(library, 'open_https', side_effect=[page, payload]) as fetch:
                if target == path:
                    response = library._request(self.asset(url=url, expected_sha256='a' * 64), {})
                    self.assertIs(response, payload)
                    self.assertEqual(fetch.call_args.args[0].full_url, url + '?download-token=' + token)
                else:
                    with self.assertRaisesRegex(RuntimeError, 'Unrecognized'):
                        library._request(self.asset(url=url, expected_sha256='a' * 64), {})
                    self.assertEqual(fetch.call_count, 1)
                self.assertTrue(page.closed)

    def test_pro_git_release_cdn_requires_pinned_book(self):
        url = 'https://github.com/progit/progit2/releases/download/2.1.450/progit.pdf'
        for source, pin, allowed in ((url, None, False), (url, 'a' * 64, True),
                                     (url.replace('progit.pdf', 'other.pdf'), 'a' * 64, False)):
            with self.subTest(source=source, pin=pin), mock.patch.object(library, 'open_https') as fetch:
                library._request(self.asset(url=source, expected_sha256=pin), {})
                self.assertEqual(bool(fetch.call_args.kwargs['mirror_urls']), allowed)

    def test_cached_tampering_preserves_file_and_clears_authentication(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b'tampered')
        state = {'assets': {'asset': {'local_sha256': hashlib.sha256(b'original').hexdigest(),
                                      'publisher_sha256_verified': True}}}
        with mock.patch.object(library, 'open_https', side_effect=AssertionError('network attempted')):
            with self.assertRaisesRegex(RuntimeError, 'SHA256 mismatch'):
                library.download(self.asset(), state, retries=0)
        self.assertEqual(destination.read_bytes(), b'tampered')
        self.assertEqual(state['assets']['asset']['download_status'], 'ERROR')
        self.assertFalse(state['assets']['asset']['publisher_sha256_verified'])

    def test_cached_publisher_hash_is_rechecked(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b'cached')
        state = {'assets': {}}
        digest = hashlib.sha256(b'cached').hexdigest()
        with mock.patch.object(library, 'open_https', side_effect=AssertionError('network attempted')):
            library.download(self.asset(sha256=digest), state, retries=0)
            self.assertTrue(state['assets']['asset']['publisher_sha256_verified'])
            library.download(self.asset(), state, retries=0)
            self.assertFalse(state['assets']['asset']['publisher_sha256_verified'])
            with self.assertRaisesRegex(RuntimeError, 'SHA256 mismatch'):
                library.download(self.asset(sha256='0' * 64), state, retries=0)

    def test_offline_verify_enforces_reviewed_digest_after_registry_upgrade(self):
        from offline_kit.content_manifest_legacy import normalize

        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b'previously recorded')
        previous = hashlib.sha256(destination.read_bytes()).hexdigest()
        library.save({'assets': {'asset': {'local_sha256': previous}}})
        catalog = normalize(json.loads(self.manifest.read_text()))
        catalog['sources'][0]['reviewed_sha256'] = hashlib.sha256(b'reviewed edition').hexdigest()
        self.manifest.write_text(json.dumps(catalog))
        for cli_args in ((), ('--catalog', str(self.manifest))):
            code, output = self.invoke('verify', '--pack', 'safe', *cli_args)
            self.assertEqual(code, 1)
            self.assertIn('SHA256 mismatch', output)
        self.assertEqual(destination.read_bytes(), b'previously recorded')

    def test_304_does_not_revalidate_corrupt_cached_bytes(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b'tampered')
        state = {'assets': {'asset': {'local_sha256': hashlib.sha256(b'original').hexdigest(),
                                     'etag': 'v1', 'publisher_sha256_verified': True}}}
        error = HTTPError(self.asset()['url'], 304, 'Not Modified', {}, None)
        with mock.patch.object(library, 'open_https', side_effect=error):
            with self.assertRaisesRegex(RuntimeError, 'SHA256 mismatch'):
                library.download(self.asset(), state, refresh=True, retries=0)
        self.assertFalse(state['assets']['asset']['publisher_sha256_verified'])
        self.assertEqual(destination.read_bytes(), b'tampered')

    def test_network_parent_swap_cannot_redirect_download(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        outside = self.root / 'outside'
        outside.mkdir()
        sentinel = outside / destination.name
        sentinel.write_bytes(b'untouched')
        def swap(*args, **kwargs):
            destination.parent.rename(destination.parent.with_name('original'))
            destination.parent.symlink_to(outside, target_is_directory=True)
            return FakeResponse([b'new data'])
        with mock.patch.object(library, 'open_https', side_effect=swap):
            with self.assertRaisesRegex(RuntimeError, 'directory changed'):
                library.download(self.asset(), {'assets': {}}, retries=0)
        self.assertEqual(sentinel.read_bytes(), b'untouched')
        self.assertEqual(list(outside.iterdir()), [sentinel])

    def test_parent_swap_before_publication_cannot_replace_outside_file(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        outside = self.root / 'outside'
        outside.mkdir()
        sentinel = outside / destination.name
        sentinel.write_bytes(b'untouched')
        real_hash = library._hash_file
        def swap(directory, name):
            result = real_hash(directory, name)
            destination.parent.rename(destination.parent.with_name('original'))
            destination.parent.symlink_to(outside, target_is_directory=True)
            return result
        with mock.patch.object(library, 'open_https', return_value=FakeResponse([b'new data'])), \
             mock.patch.object(library, '_hash_file', side_effect=swap):
            with self.assertRaisesRegex(RuntimeError, 'directory changed'):
                library.download(self.asset(), {'assets': {}}, retries=0)
        self.assertEqual(sentinel.read_bytes(), b'untouched')

    def test_plan_is_read_only_and_does_not_open_network(self):
        with mock.patch.object(library, "open_https", side_effect=AssertionError("network attempted")):
            code, output = self.invoke("plan", "--pack", "safe")
        self.assertEqual(code, 0, output)
        self.assertIn("MISSING asset", output)
        self.assertFalse((self.root / "knowledge").exists())
        self.assertFalse(library.STATEFILE.exists())

    def test_rejects_unsafe_destinations(self):
        for unsafe in ("../escape.txt", "/tmp/escape.txt", "projects/escape.txt"):
            with self.subTest(unsafe=unsafe):
                with self.assertRaisesRegex(ValueError, "Unsafe destination"):
                    library.path_of({"path": unsafe})

    def test_rejects_content_operations_outside_expected_mount(self):
        library.MOUNT_ROOT = self.root / "other-volume"
        with self.assertRaisesRegex(RuntimeError, "outside mounted SSD"):
            library.path_of(self.asset())

    def test_state_symlinks_cannot_read_or_write_outside_workspace(self):
        outside = self.root / 'outside'
        outside.mkdir()
        sentinel = outside / 'library-state.json'
        sentinel.write_text('{"assets": {"outside": {"bytes": 10}}}')
        original = sentinel.read_bytes()
        library.STATEFILE.parent.symlink_to(outside, target_is_directory=True)
        for action in (library.load_state, lambda: library.save({'assets': {}})):
            with self.assertRaisesRegex(RuntimeError, 'Download state path is unsafe'):
                action()
        self.assertEqual(sentinel.read_bytes(), original)
        self.assertFalse((outside / 'library-state.tmp').exists())
        library.STATEFILE.parent.unlink()
        library.STATEFILE.parent.mkdir()
        library.STATEFILE.symlink_to(sentinel)
        for action in (library.load_state, lambda: library.save({'assets': {}})):
            with self.assertRaisesRegex(RuntimeError, 'Download state path is unsafe'):
                action()
        self.assertEqual(sentinel.read_bytes(), original)

    def test_rejects_symlinked_destination_parent(self):
        outside = self.root / "outside"
        outside.mkdir()
        (self.root / "knowledge").symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Refusing symlink"):
            library.path_of({"path": "knowledge/fixture/asset.txt"})

    def test_malformed_manifest_fails_without_network(self):
        self.manifest.write_text("{not json")
        with mock.patch.object(library, "open_https", side_effect=AssertionError("network attempted")):
            code, output = self.invoke("plan", "--pack", "safe")
        self.assertEqual(code, 1)
        self.assertIn("ERROR:", output)

    def test_kiwix_download_requires_explicit_opt_in_before_network(self):
        self.manifest.write_text(json.dumps({
            "schema_version": 2,
            "packs": [{"id": "kiwix", "description": "fixture"}],
            "sources": [{"id": "fixture-zim", "pack": "kiwix", "connector": "kiwix_zim",
                         "source_url": "https://example.invalid/fixture.zim", "destination": "knowledge/fixture.zim",
                         "format": "zim", "edition": "2026-10", "max_bytes": 1000,
                         "refresh_days": 90, "license": "fixture", "index_policy": "kiwix_native"}],
        }))
        with mock.patch.object(library, "open_https", side_effect=AssertionError("network attempted")):
            code, output = self.invoke("download", "--pack", "kiwix")
        self.assertEqual(code, 1)
        self.assertIn("require --enable-kiwix-download", output)

    def test_low_space_refuses_before_network(self):
        usage = mock.Mock(free=1)
        with mock.patch.object(library.shutil, "disk_usage", return_value=usage), \
             mock.patch.object(library, "open_https", side_effect=AssertionError("network attempted")):
            with self.assertRaisesRegex(RuntimeError, "Not enough free space"):
                library.download(self.asset(), {"assets": {}})

    def test_interruption_preserves_known_good_file(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"known good")
        with mock.patch.object(library, "open_https", return_value=FakeResponse([b"partial", OSError("interrupted")])):
            with self.assertRaisesRegex(OSError, "interrupted"):
                library.download(self.asset(refresh_days=1), {"assets": {}}, refresh=True, retries=0)
        self.assertEqual(destination.read_bytes(), b"known good")
        self.assertTrue(destination.with_name(destination.name + ".part").exists())

    def test_repeat_of_existing_kiwix_zim_skips_network_transfer(self):
        destination = library.path_of(self.asset(path="knowledge/kiwix/fixture.zim"))
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"known good zim")
        asset = self.asset(id="fixture-zim", path="knowledge/kiwix/fixture.zim",
                           connector="kiwix_zim", edition="2026-10", index_policy="kiwix_native")
        with mock.patch.object(library, "open_https", side_effect=AssertionError("network attempted")), \
             io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(library.download(asset, {"assets": {}}, retries=0), 0)
            text = output.getvalue()
        self.assertIn("KEEP: fixture-zim", text)

    def test_valid_range_resume_requires_and_uses_matching_validator(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        partial = destination.with_name(destination.name + ".part")
        partial.write_bytes(b"old-")
        payload = b"old-new"
        state = {"assets": {"asset": {"partial_etag": '"v1"', "bytes": 4}}}
        response = FakeResponse([b"new"], status=206, headers={
            "Content-Range": "bytes 4-6/7", "ETag": '"v1"', "Content-Length": "3"})
        with mock.patch.object(library, "open_https", return_value=response) as request:
            library.download(self.asset(), state, retries=0)
        self.assertEqual(destination.read_bytes(), payload)
        self.assertEqual(request.call_args.args[0].get_header("If-range"), '"v1"')
        self.assertEqual(state["assets"]["asset"]["download_status"], "VERIFIED")

    def test_incomplete_range_never_replaces_destination(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.with_name(destination.name + '.part').write_bytes(b'abc')
        state = {'assets': {'asset': {'partial_etag': '"v1"'}}}
        response = FakeResponse([b'def'], status=206, headers={
            'Content-Range': 'bytes 3-5/100', 'Content-Length': '3', 'ETag': '"v1"'})
        with mock.patch.object(library, 'open_https', return_value=response):
            with self.assertRaisesRegex(RuntimeError, 'Incomplete download'):
                library.download(self.asset(), state, retries=0)
        self.assertFalse(destination.exists())

    def test_staging_symlink_cannot_write_outside_destination(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        outside = self.root / 'unrelated.txt'
        outside.write_bytes(b'original')
        destination.with_name(destination.name + '.part').symlink_to(outside)
        with mock.patch.object(library, 'open_https', side_effect=AssertionError('network attempted')):
            with self.assertRaisesRegex(RuntimeError, 'symlinked'):
                library.download(self.asset(), {'assets': {}}, retries=0)
        self.assertEqual(outside.read_bytes(), b'original')

    def test_skipping_existing_file_does_not_reset_upstream_check_time(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b'cached')
        state = {'assets': {'asset': {'checked_at': 1000}}}
        with mock.patch.object(library.time, 'time', return_value=2000), mock.patch.object(library, 'open_https') as network:
            library.download(self.asset(), state, refresh=True, retries=0)
        self.assertEqual(network.call_count, 0)
        self.assertEqual(state['assets']['asset']['checked_at'], 1000)

    def test_validator_mismatch_discards_partial_and_restarts_full_download(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.with_name(destination.name + ".part").write_bytes(b"old-")
        state = {"assets": {"asset": {"partial_etag": '"v1"', "bytes": 4}}}
        mismatch = FakeResponse([], status=206, headers={"Content-Range": "bytes 4-4/7", "ETag": '"v2"'})
        replacement = FakeResponse([b"new-file"], headers={"Content-Length": "8", "ETag": '"v2"'})
        with mock.patch.object(library, "open_https", side_effect=[mismatch, replacement]):
            library.download(self.asset(), state, retries=0)
        self.assertEqual(destination.read_bytes(), b"new-file")

    def test_retry_recovers_from_transient_network_error(self):
        response = FakeResponse([b"recovered"], headers={"Content-Length": "9"})
        with mock.patch.object(library, "open_https", side_effect=[library.URLError("offline"), response]):
            library.download(self.asset(), {"assets": {}}, retries=1)
        self.assertEqual(library.path_of(self.asset()).read_bytes(), b"recovered")

    def test_request_uses_verified_tls_context_when_certifi_is_available(self):
        with mock.patch.object(library, "open_https") as open_url:
            library._request(self.asset(), {})
        self.assertIn("context", open_url.call_args.kwargs)

    def test_streaming_job_budget_preserves_known_good_destination(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"known good")
        response = FakeResponse([b"abc", b"def"], headers={})
        with mock.patch.object(library, "open_https", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "job transfer budget"):
                library.download(self.asset(refresh_days=1), {"assets": {}}, refresh=True,
                                 budget={"remaining": 4}, retries=0)
        self.assertEqual(destination.read_bytes(), b"known good")

    def test_truncated_content_length_preserves_known_good_destination(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"known good")
        response = FakeResponse([b"short"], headers={"Content-Length": "10"})
        with mock.patch.object(library, "open_https", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "Incomplete download"):
                library.download(self.asset(refresh_days=1), {"assets": {}}, refresh=True, retries=0)
        self.assertEqual(destination.read_bytes(), b"known good")

    def test_existing_file_skips_network_on_second_install(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"already present")
        with mock.patch.object(library, "open_https", side_effect=AssertionError("network attempted")), \
             io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(library.download(self.asset(), {"assets": {}}, retries=0), 0)
            result = output.getvalue()
        self.assertIn("KEEP: asset", result)

    def test_stale_status_is_reported_without_network(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"present")
        state = {"assets": {"asset": {"download_status": "VERIFIED", "checked_at": 0,
                                      "bytes": 7, "publisher_sha256_verified": False}}}
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            library.status(self.asset(refresh_days=1), state)
            result = output.getvalue()
        self.assertIn("STALE: asset", result)

    def test_state_write_failure_preserves_prior_state_file(self):
        library.STATEFILE.parent.mkdir(parents=True)
        library.STATEFILE.write_text('{"state_schema_version": 2, "assets": {}}\n')
        prior = library.STATEFILE.read_text()
        with mock.patch.object(library.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                library.save({"assets": {"asset": {"bytes": 1}}})
        self.assertEqual(library.STATEFILE.read_text(), prior)

    def test_http_redirect_is_rejected_without_replacing_existing_file(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"known good")
        redirected = FakeResponse([b"unsafe"], url="http://example.invalid/asset.txt")
        with mock.patch.object(library, "open_https", return_value=redirected):
            with self.assertRaisesRegex(RuntimeError, "Unsafe redirect"):
                library.download(self.asset(refresh_days=1), {"assets": {}}, refresh=True, retries=0)
        self.assertEqual(destination.read_bytes(), b"known good")

    def test_cancellation_records_error_without_replacing_existing_file(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"known good")
        state = {"assets": {}}
        response = FakeResponse([KeyboardInterrupt()])
        with mock.patch.object(library, "open_https", return_value=response):
            with self.assertRaises(KeyboardInterrupt):
                library.download(self.asset(refresh_days=1), state, refresh=True, retries=0)
        self.assertEqual(destination.read_bytes(), b"known good")
        self.assertEqual(state["assets"]["asset"]["error_text"], "Cancelled")

    def test_status_is_offline_and_reports_missing_asset(self):
        with mock.patch.object(library, "open_https", side_effect=AssertionError("network attempted")):
            with io.StringIO() as output, contextlib.redirect_stdout(output):
                library.status(self.asset(), {"assets": {}})
                result = output.getvalue()
        self.assertIn("PLANNED: asset (missing)", result)

    def test_invalid_range_response_restarts_instead_of_mixing_files(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        partial = destination.with_name(destination.name + ".part")
        partial.write_bytes(b"old")
        payload = b"replacement"
        asset = self.asset(sha256=hashlib.sha256(payload).hexdigest())
        # A 200 response to a Range request must discard the old partial bytes.
        response = FakeResponse([payload], status=200, headers={"Content-Length": str(len(payload))})
        with mock.patch.object(library, "open_https", return_value=response):
            library.download(asset, {"assets": {}})
        self.assertEqual(destination.read_bytes(), payload)
        self.assertFalse(partial.exists())

    def test_modified_remote_replaces_file_after_conditional_refresh(self):
        old, new = b"old version", b"new version"
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(old)
        state = {"assets": {"asset": {"etag": '"old"', "checked_at": 0}}}
        response = FakeResponse([new], headers={"Content-Length": str(len(new)), "ETag": '"new"'})
        with mock.patch.object(library, "open_https", return_value=response) as open_url:
            library.download(self.asset(refresh_days=1), state, refresh=True)
        self.assertEqual(destination.read_bytes(), new)
        self.assertEqual(state["assets"]["asset"]["etag"], '"new"')
        self.assertEqual(open_url.call_args.args[0].get_header("If-none-match"), '"old"')

    def test_not_modified_refresh_preserves_file_and_marks_it_checked(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"known good")
        state = {"assets": {"asset": {"etag": '"stable"', "checked_at": 0}}}
        unchanged = HTTPError("https://example.invalid/asset.txt", 304, "Not Modified", {}, None)
        with mock.patch.object(library, "open_https", side_effect=unchanged):
            library.download(self.asset(refresh_days=1), state, refresh=True, retries=0)
        self.assertEqual(destination.read_bytes(), b"known good")
        self.assertEqual(state["assets"]["asset"]["download_status"], "VERIFIED")

    def test_not_found_records_error_and_preserves_known_good_file(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"known good")
        state = {"assets": {}}
        missing = HTTPError("https://example.invalid/asset.txt", 404, "Not Found", {}, None)
        with mock.patch.object(library, "open_https", side_effect=missing):
            with self.assertRaises(HTTPError):
                library.download(self.asset(refresh_days=1), state, refresh=True, retries=0)
        self.assertEqual(destination.read_bytes(), b"known good")
        self.assertEqual(state["assets"]["asset"]["download_status"], "ERROR")

    def test_corrupt_archive_payload_with_bad_hash_keeps_known_good_file(self):
        destination = library.path_of(self.asset())
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"known good")
        with mock.patch.object(library, "open_https", return_value=FakeResponse([b"not a zip"])):
            with self.assertRaisesRegex(RuntimeError, "SHA256 mismatch"):
                library.download(self.asset(format="zip", sha256="0" * 64, refresh_days=1), {"assets": {}}, refresh=True)
        self.assertEqual(destination.read_bytes(), b"known good")


class FakeResponse:
    def __init__(self, chunks, status=200, headers=None, url="https://example.invalid/asset.txt"):
        self.chunks = iter(chunks)
        self.status = status
        self.headers = headers or {}
        self.url = url

    def read(self, _size):
        item = next(self.chunks, b"")
        if isinstance(item, BaseException):
            raise item
        return item

    def geturl(self):
        return self.url

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

