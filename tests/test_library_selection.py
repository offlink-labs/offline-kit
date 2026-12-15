import json
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from offline_kit.library_selection import parse, resolve

class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.raw=json.dumps(dict(schema='offlinekit.library/1',name='Sample',platform='macOS',
            packs=[dict(id=f'item-{i}',revision=1,fingerprint='a'*64) for i in range(3)])).encode()
        self.obj=parse(self.raw)
        self.pack=self.obj['packs'][0]
        self.doc={'packs':[dict(x,name='Test',files=[{'territory':'United States only'}],bytes=1) for x in self.obj['packs']]}
        self.plans={'verified-'+x['id']:{'storage_bytes':2,'id':'test-plan'} for x in self.obj['packs']}

    def invalid(self):
        with self.assertRaises(ValueError):
            parse(json.dumps(self.obj).encode())

    def test_duplicate_pack(self):
        self.obj['packs'].append(self.pack)
        self.invalid()

    def test_duplicate_key(self):
        with self.assertRaises(ValueError):
            parse(self.raw.replace(b'"name":',b'"name":"Hidden","name":'))

    def test_untrusted_url(self):
        self.pack['url']='https://example.invalid/file'
        self.invalid()

    def test_oversize(self):
        with self.assertRaises(ValueError):
            parse(self.raw+b' '*65537)

    def test_changed_edition(self):
        self.pack['revision']+=1
        with self.assertRaises(ValueError):
            resolve(self.obj,self.doc,self.plans,True)

    def test_territory(self):
        with self.assertRaises(ValueError):
            resolve(self.obj,self.doc,self.plans,False)
        self.assertEqual(resolve(self.obj,self.doc,self.plans,True)['transfer_bytes'],3)

    def test_withdrawal(self):
        with self.assertRaises(ValueError):
            resolve(self.obj,self.doc,{},True)

    def test_fingerprint(self):
        self.pack['fingerprint']='untrusted'
        self.invalid()

if __name__=='__main__':
    unittest.main()
