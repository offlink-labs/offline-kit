import asyncio
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / 'src'), str(Path(__file__).resolve().parents[1])]
from scripts.storage import path_identity
from offline_kit.music_import import copy_upload, music_subfolder


class MusicFolderImportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.identity = path_identity(self.root)

    def copy(self, parts=(b'music',), size=5):
        class Request:
            async def stream(self):
                for chunk in parts:
                    if isinstance(chunk, BaseException):
                        raise chunk
                    yield chunk
        return asyncio.run(copy_upload(self.root, self.identity, 'knowledge/music/Artist/Album',
                                       '01.wav', Request(), size, 1000))

    def test_copy_and_collision(self):
        self.assertEqual(music_subfolder('Artist%2FAlbum'), '/Artist/Album')
        result = self.copy()
        target = self.root / result['path']
        self.assertEqual(target.read_bytes(), b'music')
        with self.assertRaises(HTTPException) as error:
            self.copy((b'other',))
        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(target.read_bytes(), b'music')

    def test_interruption_and_low_space_clean_up(self):
        with self.assertRaises(asyncio.CancelledError):
            self.copy((b'm', asyncio.CancelledError()))
        directory = self.root / 'knowledge/music/Artist/Album'
        self.assertEqual(list(directory.iterdir()), [])
        with patch('os.fstatvfs') as space:
            space.return_value.f_bavail = 0
            space.return_value.f_frsize = 1024
            with self.assertRaises(HTTPException) as error:
                self.copy()
            self.assertEqual(error.exception.status_code, 507)
        self.assertEqual(list(directory.iterdir()), [])

    def test_rejects_unsafe_folder_and_changed_drive(self):
        for folder in ('../Album', '%2Ftmp', 'foo/%2E%2E', 'foo%5Ctmp', 'foo//bar', '.hidden', 'x%00y'):
            with self.subTest(folder=folder), self.assertRaises(HTTPException):
                music_subfolder(folder)
        self.identity = (1, 1)
        with self.assertRaises(HTTPException):
            self.copy()
        self.assertEqual(list(self.root.iterdir()), [])
