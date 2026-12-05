import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest


MODULE = Path(__file__).resolve().parents[1] / "scripts" / "bergamot.py"
spec = importlib.util.spec_from_file_location("offline_kit_bergamot", MODULE)
bergamot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bergamot)


class BergamotClientTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.node = self.root / "bin" / "node"
        self.node.parent.mkdir()
        self.node.write_text(
            "#!/usr/bin/env python3\n"
            "import json,sys\n"
            "for line in sys.stdin:\n"
            " r=json.loads(line)\n"
            " if r.get('command') == 'close': break\n"
            " text=r['text']; applied=[]\n"
            " for term in r.get('terms', []):\n"
            "  count=text.count(term['source']); text=text.replace(term['source'], term['target'])\n"
            "  if count: applied.append({'source':term['source'],'target':term['target'],'count':count})\n"
            " print(json.dumps({'id':r['id'],'text':'translated: '+text,'applied_terms':applied}), flush=True)\n",
            encoding="utf-8",
        )
        self.node.chmod(0o755)
        self.sidecar = self.root / "sidecar.mjs"
        self.sidecar.touch()
        self.package = self.root / "package"
        self.package.mkdir()
        self.models = self.root / "models"
        self.models.mkdir()
        self.manifest = self.root / "manifest.json"
        self.manifest.write_text('{"pairs":{}}', encoding="utf-8")
        self.settings = {"node": "bin/node", "sidecar": "sidecar.mjs", "package": "package",
                         "models": "models", "manifest": "manifest.json", "pairs": ["en-es", "es-en"]}

    def tearDown(self):
        bergamot._close_client()
        self.temp.cleanup()

    def test_sidecar_sends_and_receives_json_lines(self):
        self.assertEqual(bergamot.translate("hola", "en", "es", self.root, self.settings), "translated: hola")
        self.assertEqual(bergamot.translate("world", "en", "es", self.root, self.settings), "translated: world")

    def test_unsupported_pair_fails_before_starting_sidecar(self):
        with self.assertRaisesRegex(bergamot.BergamotError, "not provisioned"):
            bergamot.translate("hello", "en", "it", self.root, self.settings)

    def test_explicit_glossary_is_forwarded_to_the_sidecar(self):
        result = bergamot.translate("junto al banco", "es", "en", self.root, self.settings,
                                    [{"source": "banco", "target": "bank"}])
        self.assertEqual(result, "translated: junto al bank")
        self.assertEqual(bergamot.last_applied_terms(), [{"source": "banco", "target": "bank", "count": 1}])

    def test_path_escape_is_rejected(self):
        unsafe = {**self.settings, "package": "../outside"}
        with self.assertRaisesRegex(bergamot.BergamotError, "escapes"):
            bergamot.Sidecar(self.root, unsafe)


if __name__ == "__main__":
    unittest.main()
