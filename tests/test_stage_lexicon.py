import hashlib
import io
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import lexicon
import stage_lexicon
from storage import WorkspaceGuard

class StageLexiconTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name).resolve()
        self.archive=self.root/'data.tar.gz';files={'index.noun':b'index fixture\n','data.noun':b'data fixture\n'}
        with tarfile.open(self.archive,'w:gz') as tar:
            for name,data in files.items():
                member=tarfile.TarInfo('dict/'+name);member.size=len(data);tar.addfile(member,io.BytesIO(data))
        pins={n:(hashlib.sha256(b).hexdigest(),len(b)) for n,b in files.items()}
        self.patches=[mock.patch.object(lexicon,'FILES',pins),mock.patch.object(stage_lexicon,'FILES',pins),mock.patch.object(stage_lexicon,'ARCHIVE_SHA256',hashlib.sha256(self.archive.read_bytes()).hexdigest())]
        for patch in self.patches:patch.start()
        self.guard=WorkspaceGuard(self.root,require_mount=False)

    def tearDown(self):
        for patch in self.patches:patch.stop()
        self.tmp.cleanup()

    def test_stage_repeat_and_corruption_preservation(self):
        self.assertEqual(stage_lexicon.stage(self.archive,self.root,self.guard)['status'],'staged and verified')
        self.assertEqual(stage_lexicon.stage(self.archive,self.root,self.guard)['status'],'already verified')
        p=self.root/'models/lexical/wordnet-3.0/data.noun';p.write_text('user changed data')
        with self.assertRaises(ValueError):stage_lexicon.stage(self.archive,self.root,self.guard)
        self.assertEqual(p.read_text(),'user changed data')

    def test_bad_archive_is_rejected_before_writing(self):
        self.archive.write_bytes(b'bad')
        with self.assertRaises(ValueError):stage_lexicon.stage(self.archive,self.root,self.guard)
        self.assertFalse((self.root/'models').exists())

    def test_symlink_destination_is_refused(self):
        outside=self.root/'outside';outside.mkdir();(self.root/'models').symlink_to(outside)
        with self.assertRaises(OSError):stage_lexicon.stage(self.archive,self.root,self.guard)
        self.assertEqual(list(outside.iterdir()),[])

if __name__=='__main__':unittest.main()
