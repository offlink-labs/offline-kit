"""Bounded CI downloads and fail-closed media-tool installation, without network."""
import contextlib
import gzip
import hashlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

_SPEC = importlib.util.spec_from_file_location(
    'ci_media_tools', Path(__file__).resolve().parents[1] / '.github/scripts/install_media_tools.py')
media = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(media)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class CIMediaToolsTests(unittest.TestCase):
    def test_rate_limit_with_long_retry_after_has_bounded_attempts(self):
        calls = []
        def throttled(command, **kwargs):
            calls.append((command, kwargs))
            Path(command[command.index('-o') + 1]).write_bytes(b'partial')
            raise subprocess.CalledProcessError(
                22, command, stderr='HTTP 429\nRetry-After: 86400\n')
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'asset.gz'
            with mock.patch.object(media.subprocess, 'run', side_effect=throttled), \
                    mock.patch.object(media.time, 'sleep') as sleep:
                with self.assertRaises(subprocess.CalledProcessError):
                    media.download('https://example.invalid/asset', target, 7, digest(b'fixture'))
            self.assertFalse(target.exists())
        self.assertEqual(len(calls), 3)
        self.assertLessEqual(sum(call.args[0] for call in sleep.call_args_list), 3)
        for command, kwargs in calls:
            self.assertLessEqual(kwargs['timeout'], 65)
            self.assertEqual(command[command.index('--retry') + 1], '0')

    def test_download_retries_discard_partial_and_reject_wrong_hash(self):
        attempts = []
        payload = b'fixture'
        def transfer(command, **kwargs):
            target = Path(command[command.index('-o') + 1])
            self.assertFalse(target.exists())
            attempts.append(command)
            target.write_bytes(b'changed' if len(attempts) == 1 else payload)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'asset.gz'
            with mock.patch.object(media.subprocess, 'run', side_effect=transfer), \
                    mock.patch.object(media.time, 'sleep'):
                media.download('https://example.invalid/asset', target, len(payload), digest(payload))
            self.assertEqual(target.read_bytes(), payload)
        self.assertEqual(len(attempts), 2)

    def test_transfer_hang_uses_process_deadline_and_cleans_partial(self):
        def hung(command, **kwargs):
            Path(command[command.index('-o') + 1]).write_bytes(b'partial')
            raise subprocess.TimeoutExpired(command, kwargs['timeout'])
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'asset.gz'
            with mock.patch.object(media.subprocess, 'run', side_effect=hung) as run, \
                    mock.patch.object(media.time, 'sleep'):
                with self.assertRaises(subprocess.TimeoutExpired):
                    media.download('https://example.invalid/asset', target, 7, digest(b'fixture'))
            self.assertEqual(run.call_count, 3)
            self.assertFalse(target.exists())

    def test_download_rejects_oversize_even_if_transfer_reports_success(self):
        def oversized(command, **kwargs):
            Path(command[command.index('-o') + 1]).write_bytes(b'too many bytes')
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'asset.gz'
            with mock.patch.object(media.subprocess, 'run', side_effect=oversized), \
                    mock.patch.object(media.time, 'sleep'):
                with self.assertRaises(ValueError):
                    media.download('https://example.invalid/asset', target, 1, digest(b'x'))
            self.assertFalse(target.exists())

    def test_unpack_accepts_exact_payload(self):
        payload = b'fixture binary'
        with tempfile.TemporaryDirectory() as directory:
            archive, target = Path(directory) / 'asset.gz', Path(directory) / 'binary'
            archive.write_bytes(gzip.compress(payload))
            media.unpack(archive, target, len(payload), digest(payload))
            self.assertEqual(target.read_bytes(), payload)

    def test_unpack_preserves_preexisting_destination(self):
        payload = b'new binary'
        with tempfile.TemporaryDirectory() as directory:
            archive, target = Path(directory) / 'asset.gz', Path(directory) / 'binary'
            archive.write_bytes(gzip.compress(payload))
            target.write_bytes(b'existing unrelated file')
            with self.assertRaises(FileExistsError):
                media.unpack(archive, target, len(payload), digest(payload))
            self.assertEqual(target.read_bytes(), b'existing unrelated file')

    def test_unpack_rejects_corruption_oversize_and_hash_mismatch(self):
        payload = b'A' * (1024 * 1024 + 1)
        good = gzip.compress(payload)
        for label, compressed, size, sha in [
            ('crc', good[:-8] + b'\0' * 8, len(payload), digest(payload)),
            ('truncated', good[:-4], len(payload), digest(payload)),
            ('oversize', good, 128, digest(payload)),
            ('hash', good, len(payload), digest(b'wrong')),
        ]:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                archive, target = Path(directory) / 'asset.gz', Path(directory) / 'binary'
                archive.write_bytes(compressed)
                with self.assertRaises((ValueError, OSError, EOFError)):
                    media.unpack(archive, target, size, sha)
                self.assertFalse(target.exists())

    def test_install_validates_both_architectures_before_execution(self):
        self._install_pair()

    def test_install_architecture_failure_removes_pair_without_execution(self):
        self._install_pair(bad_arch=True)

    def test_install_version_mismatch_removes_pair(self):
        self._install_pair(mismatch=True)

    def _install_pair(self, bad_arch=False, mismatch=False):
        calls = []
        def download(url, target, size, sha):
            target.write_bytes(b'fixture archive')
        def unpack(archive, target, size, sha):
            target.write_bytes(b'fixture executable')
        def run(command, **kwargs):
            calls.append(command)
            if command[0] == 'lipo':
                if bad_arch and len(calls) == 2:
                    raise subprocess.CalledProcessError(1, command)
                return subprocess.CompletedProcess(command, 0)
            name = Path(command[0]).name
            version = 'different' if mismatch and name == 'ffprobe' else 'fixture'
            return subprocess.CompletedProcess(command, 0, stdout=f'{name} version {version}\n')
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(media, 'download', side_effect=download), \
                mock.patch.object(media, 'unpack', side_effect=unpack), \
                mock.patch.object(media.subprocess, 'run', side_effect=run), \
                contextlib.redirect_stdout(io.StringIO()):
            root = Path(directory)
            if bad_arch or mismatch:
                with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                    media.install(root)
                self.assertEqual(list(root.iterdir()), [])
            else:
                installed = media.install(root)
                self.assertEqual({p.name for p in installed.iterdir()}, {'ffmpeg', 'ffprobe'})
                self.assertTrue(all(p.stat().st_mode & 0o111 for p in installed.iterdir()))
        self.assertEqual([call[0] for call in calls[:2]], ['lipo', 'lipo'])
        if bad_arch:
            self.assertEqual(len(calls), 2)


if __name__ == '__main__':
    unittest.main()
