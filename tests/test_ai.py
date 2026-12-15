"""M5 adapters are local-only and remain optional to baseline FTS."""
import contextlib
import importlib.util
import io
import json
import sqlite3
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock


SRC = Path(__file__).resolve().parents[1] / "scripts" / "ai.py"
spec = importlib.util.spec_from_file_location("offline_kit_ai", SRC)
ai = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ai)


def config():
    return {
        "schema_version": 1,
        "translation": {"packages": [{"from": "en", "to": "es", "path": "models/argos/en_es.argosmodel"},
                                         {"from": "es", "to": "en", "path": "models/argos/es_en.argosmodel"}]},
        "semantic": {"enabled": True, "models": [], "chunk_chars": 40, "chunk_overlap": 5,
                     "max_chunks": 20, "max_index_mb": 1},
        "rag": {"ollama_host": "127.0.0.1:11435", "default_model": "local-test",
                "max_context_chars": 240, "max_context_chunks": 2, "max_tokens": 32,
                "max_num_ctx": 256, "max_source_age_days": 365},
        "graphify": {"enabled": False, "max_documents": 100, "max_memory_mb": 64,
                     "min_recall_improvement": 0.05},
    }


class FakeEmbedder:
    def encode(self, texts, normalize_embeddings=True):
        return [[float(len(text) % 11), float("offline" in text.lower()), 1.0] for text in texts]


class AITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old_root, self.old_db, self.old_vectors = ai.ROOT, ai.DB, ai.VECTORS
        ai.ROOT, ai.DB, ai.VECTORS = self.root, self.root / "index" / "catalog.sqlite", self.root / "index" / "semantic-vectors.json"
        ai.DB.parent.mkdir()
        con = sqlite3.connect(ai.DB)
        con.executescript("""
            CREATE TABLE files (id INTEGER PRIMARY KEY, path TEXT, name TEXT, body TEXT, source_url TEXT,
              source_version TEXT, license TEXT, indexed_at REAL, parse_status TEXT, duplicate_of INTEGER);
            CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);
        """)
        now = time.time()
        body = "offline catalog local source python guide safety search reference document emergency travel medical version"
        con.execute("INSERT INTO files VALUES(1,?,?,?,?,?,?,?,?,?)", ("knowledge/guide.txt", "guide.txt", body,
                    "https://example.invalid/guide", "v1", "fixture", now, "indexed", None))
        con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(1,?,?,?)", ("guide.txt", "knowledge/guide.txt", body))
        con.execute("INSERT INTO files VALUES(2,?,?,?,?,?,?,?,?,?)", ("knowledge/stale.txt", "stale.txt", "stale emergency number expired travel warning",
                    "https://example.invalid/stale", "old", "fixture", 1.0, "indexed", None))
        con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(2,?,?,?)", ("stale.txt", "knowledge/stale.txt", "stale emergency number expired travel warning"))
        con.commit(); con.close()

    def tearDown(self):
        ai.ROOT, ai.DB, ai.VECTORS = self.old_root, self.old_db, self.old_vectors
        self.tmp.cleanup()

    def test_weekday_questions_retrieve_the_cited_schedule(self):
        body = ("Brindlehaven Observatory field guide\n\n"
                "The Brindlehaven Observatory stores its calibration lens in a cobalt cabinet. "
                "The cabinet is in the main observatory. The calibration lens is checked every Tuesday.")
        with sqlite3.connect(ai.DB) as con:
            con.execute("UPDATE files SET body=? WHERE id=1", (body,))
            con.execute("UPDATE files_fts SET body=? WHERE rowid=1", (body,))
        settings = config()
        settings["rag"]["max_context_chars"] = 2048
        for question in ("Which weekday is the calibration lens checked at Brindlehaven Observatory?",
                         "What day is the calibration lens checked every week?",
                         "When is the calibration lens checked?"):
            with self.subTest(question=question):
                def opener(request, timeout):
                    prompt = json.loads(request.data)['prompt']
                    self.assertIn(question, prompt)
                    self.assertIn("checked every Tuesday", prompt)
                    return io.BytesIO(json.dumps({"response": json.dumps({"answer": "Tuesday"})}).encode())
                answer, sources = ai.ask(question, config=settings, opener=opener)
                self.assertEqual(answer, "Tuesday")
                self.assertIn("knowledge/guide.txt", sources[0])

    def test_storage_inflections_retrieve_the_original_usb_fixture(self):
        body = ("Brindlehaven Observatory maintenance record. The calibration lens is checked every Tuesday. "
                "The calibration lens is stored in the cobalt cabinet. The recurring weekly check happens on Tuesday.\n")
        with sqlite3.connect(ai.DB) as con:
            con.execute("UPDATE files SET body=? WHERE id=1", (body,))
            con.execute("UPDATE files_fts SET body=? WHERE rowid=1", (body,))
        settings = config()
        settings["rag"]["max_context_chars"] = 2048
        question = "What color is the cabinet that stores the calibration lens at Brindlehaven Observatory?"
        evidence = []
        def opener(request, timeout):
            prompt = json.loads(request.data)["prompt"]
            self.assertIn(question, prompt)
            self.assertIn("is stored in the cobalt cabinet", prompt)
            return io.BytesIO(json.dumps({"response": json.dumps({"answer": "cobalt"})}).encode())
        answer, sources = ai.ask(question, config=settings, opener=opener, evidence_sink=evidence)
        self.assertEqual(answer, "cobalt")
        self.assertIn("knowledge/guide.txt", sources[0])
        self.assertEqual(len(evidence), 1)
        self.assertIn("is stored in the cobalt cabinet", evidence[0]["excerpt"])

    def test_storage_inflections_match_in_both_directions(self):
        for source_word in ("store", "stores", "stored", "storing"):
            body = f"Brindlehaven cabinet {source_word} calibration lens"
            with sqlite3.connect(ai.DB) as con:
                con.execute("UPDATE files SET body=? WHERE id=1", (body,))
                con.execute("UPDATE files_fts SET body=? WHERE rowid=1", (body,))
            for query_word in ("store", "stores", "stored", "storing"):
                with self.subTest(source=source_word, query=query_word):
                    rows = ai.fts_retrieve(f"Brindlehaven cabinet {query_word} calibration lens", config())
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(rows[0][0], "knowledge/guide.txt")

    def test_storage_inflections_keep_qualifiers_and_negation_required(self):
        body = "Brindlehaven cabinet stored calibration lens"
        with sqlite3.connect(ai.DB) as con:
            con.execute("UPDATE files SET body=? WHERE id=1", (body,))
            con.execute("UPDATE files_fts SET body=? WHERE rowid=1", (body,))
        for question in ("Brindlehaven northern cabinet stores calibration lens",
                         "Brindlehaven cabinet not stored calibration lens",
                         "Zyrnovexa cabinet stores calibration lens"):
            with self.subTest(question=question), self.assertRaises(ai.NoMatchingContent):
                ai.ask(question, config=config(), opener=lambda *a, **kw: self.fail("model called"))

    def test_storage_inflections_do_not_match_similar_unrelated_words(self):
        for word in ("storehouse", "restored", "storage"):
            body = f"Brindlehaven cabinet {word} calibration lens"
            with sqlite3.connect(ai.DB) as con:
                con.execute("UPDATE files SET body=? WHERE id=1", (body,))
                con.execute("UPDATE files_fts SET body=? WHERE rowid=1", (body,))
            with self.subTest(word=word), self.assertRaises(ai.NoMatchingContent):
                ai.ask("Brindlehaven cabinet stores calibration lens", config=config(),
                       opener=lambda *a, **kw: self.fail("model called"))

    def test_day_questions_preserve_constraints_and_require_schedule_evidence(self):
        for question in ("Which weekday is the offline guide updated?",
                         "What day is the offline guide available every week?",
                         "Which weekday is the offline guide?"):
            with self.assertRaises(ai.NoMatchingContent):
                ai.ask(question, config=config(), opener=lambda *a, **kw: self.fail("model called"))
        self.assertEqual(ai.query_terms("Which weekday is the lens not checked at North Station?"),
                         ["lens", "not", "checked", "north", "station"])
        self.assertEqual(ai.query_terms("How does the weekday sensor work?"), ["weekday", "sensor", "work"])
        self.assertEqual(ai.query_terms("What weekday is it?"), [])
        with sqlite3.connect(ai.DB) as con:
            con.execute("UPDATE files SET body='The offline guide was updated last Tuesday.' WHERE id=1")
            con.execute("UPDATE files_fts SET body='The offline guide was updated last Tuesday.' WHERE rowid=1")
        with self.assertRaises(ai.NoMatchingContent):
            ai.ask("What day was the offline guide updated every week?", config=config(),
                   opener=lambda *a, **kw: self.fail("one date does not establish recurrence"))

    def test_color_questions_retrieve_by_the_qualified_subject(self):
        self.assertEqual(ai.query_terms("What color is the Marigold beacon?"), ["marigold", "beacon"])
        self.assertEqual(ai.query_terms("Which colour are the northern beacons?"), ["northern", "beacons"])
        self.assertEqual(ai.query_terms("How does the color sensor work?"), ["color", "sensor", "work"])

    def test_translation_uses_only_an_installed_registered_local_pair(self):
        class Translation:
            def __init__(self, prefix): self.prefix = prefix
            def translate(self, text): return self.prefix + text
        class Language:
            def __init__(self, code): self.code = code
            def get_translation(self, target):
                return Translation("hola ") if (self.code, target.code) == ("en", "es") else Translation("hello ") if (self.code, target.code) == ("es", "en") else None
        source, target = Language("en"), Language("es")
        module = types.ModuleType("argostranslate.translate")
        module.get_installed_languages = lambda: [source, target]
        package = types.ModuleType("argostranslate"); package.translate = module
        with mock.patch.dict(sys.modules, {"argostranslate": package, "argostranslate.translate": module}):
            self.assertEqual(ai.translate_text("world", "en", "es", config()), "hola world")
            self.assertEqual(ai.translate_text("mundo", "es", "en", config()), "hello mundo")
            self.assertTrue(all(item["installed"] for item in ai.translation_status(config())))
        with self.assertRaisesRegex(ai.AIError, "not in the local registry"):
            ai.translate_text("world", "en", "it", config())

    def test_translation_glossary_is_pair_scoped_and_confined(self):
        path = self.root / "glossary.json"
        path.write_text(json.dumps({"schema_version": 1, "pairs": {
            "es-en": [{"source": "banco", "target": "bank"}],
            "en-es": [{"source": "bank", "target": "banco"}],
        }}), encoding="utf-8")
        self.assertEqual(ai.load_translation_glossary("glossary.json", "es", "en"),
                         [{"source": "banco", "target": "bank"}])
        self.assertEqual(ai.load_translation_glossary("glossary.json", "es", "fr"), [])
        with self.assertRaisesRegex(ai.AIError, "escapes"):
            ai.load_translation_glossary("../outside.json", "es", "en")
        path.write_text(json.dumps({"schema_version": 1, "pairs": {
            "es-en": [{"source": "banco", "target": "bank"}, {"source": "BANCO", "target": "lender"}]
        }}), encoding="utf-8")
        with self.assertRaisesRegex(ai.AIError, "duplicate source"):
            ai.load_translation_glossary("glossary.json", "es", "en")

    def test_reviewed_translation_glossary_fixture_is_valid(self):
        fixture = Path(__file__).resolve().parent / "fixtures" / "m5-translation-glossary.json"
        entries = json.loads(fixture.read_text(encoding="utf-8"))["pairs"]["es-en"]
        staged = self.root / "reviewed-glossary.json"
        staged.write_text(fixture.read_text(encoding="utf-8"), encoding="utf-8")
        self.assertEqual(ai.load_translation_glossary("reviewed-glossary.json", "es", "en"), entries)

    def test_ambiguity_context_fixture_glossaries_are_valid(self):
        fixture = Path(__file__).resolve().parent / "fixtures" / "m5-translation-ambiguity-contexts.json"
        payload = json.loads(fixture.read_text(encoding="utf-8"))
        glossary_path = self.root / "ambiguity-glossary.json"
        for item in payload["items"]:
            glossary_path.write_text(json.dumps({"schema_version": 1, "pairs": {"es-en": item["glossary"]}}), encoding="utf-8")
            self.assertEqual(ai.load_translation_glossary("ambiguity-glossary.json", "es", "en"), item["glossary"], item["id"])

    def test_argos_rejects_bergamot_only_glossary_control(self):
        path = self.root / "glossary.json"
        path.write_text('{"schema_version":1,"pairs":{"en-es":[]}}', encoding="utf-8")
        with self.assertRaisesRegex(ai.AIError, "only by the Bergamot"):
            ai.translate_text("hello", "en", "es", config(), glossary="glossary.json")

    def test_translation_glossary_size_is_bounded(self):
        path = self.root / "large-glossary.json"
        path.write_text(" " * 1_000_001, encoding="utf-8")
        with self.assertRaisesRegex(ai.AIError, "1 MB"):
            ai.load_translation_glossary("large-glossary.json", "es", "en")

    def test_semantic_index_is_opt_in_and_fts_is_unchanged(self):
        count = ai.semantic_build("fixture", config(), FakeEmbedder())
        self.assertGreater(count, 0)
        hits = ai.semantic_search("offline guide", "fixture", config=config(), embedder=FakeEmbedder())
        self.assertEqual(hits[0]["path"], "knowledge/guide.txt")
        self.assertTrue(ai.VECTORS.is_file())
        disabled = config(); disabled["semantic"]["enabled"] = False
        with self.assertRaisesRegex(ai.AIError, "disabled"):
            ai.load_embedder("fixture", disabled)
        con = sqlite3.connect(ai.DB)
        self.assertEqual(con.execute("SELECT count(*) FROM files").fetchone()[0], 2)
        con.close()

    def test_semantic_search_rejects_deleted_catalog_content(self):
        ai.semantic_build('fixture', config(), FakeEmbedder())
        with sqlite3.connect(ai.DB) as con:
            con.execute('DELETE FROM files')
        with self.assertRaisesRegex(ai.AIError, 'stale'):
            ai.semantic_search('offline', 'fixture', config=config(), embedder=FakeEmbedder())

    def test_map_package_rows_are_excluded_from_ai_content(self):
        fingerprint = ai.catalog_fingerprint()
        with sqlite3.connect(ai.DB) as con:
            now = time.time()
            con.execute('INSERT INTO files VALUES(3,?,?,?,?,?,?,?,?,?)',
                        ('maps/packages/global-overview/internal.txt', 'internal.txt', 'packagesecretmarker',
                         None, None, None, now, 'indexed', None))
            con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(3,'internal.txt','maps/packages/global-overview/internal.txt','packagesecretmarker')")
        self.assertEqual(ai.catalog_fingerprint(), fingerprint)
        self.assertNotIn('maps/packages/global-overview/internal.txt', [row[0] for row in ai.catalog_rows()])
        self.assertEqual(ai.fts_retrieve('packagesecretmarker', config()), [])
        ai.semantic_build('fixture', config(), FakeEmbedder())
        self.assertNotIn('maps/packages/global-overview/internal.txt',
                         [entry['path'] for entry in json.loads(ai.VECTORS.read_text())['entries']])

    def test_repository_chat_retrieval_enforces_path_scope(self):
        body = 'offline catalog repository-only explanation'
        with sqlite3.connect(ai.DB) as con:
            now = time.time()
            con.execute('INSERT INTO files VALUES(3,?,?,?,?,?,?,?,?,?)',
                        ('knowledge/repos/alpha/README.md', 'README.md', body,
                         None, None, None, now, 'indexed', None))
            con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(3,'README.md','knowledge/repos/alpha/README.md',?)", (body,))
        scoped = ai.fts_retrieve('offline catalog', config(), path_scope='knowledge/repos/alpha/')
        self.assertEqual([row[0] for row in scoped], ['knowledge/repos/alpha/README.md'])
        self.assertEqual(ai.fts_retrieve('offline catalog', config(), path_scope='knowledge/repos/other/'), [])

    def test_ask_cites_the_page_containing_the_matched_excerpt(self):
        body = '[page 1]\n' + 'introduction ' * 100 + '[page 9]\nneedleproof definitive answer' + '[page 10]\nunrelated next page'
        with sqlite3.connect(ai.DB) as con:
            con.execute('UPDATE files SET body=? WHERE id=1', (body,))
            con.execute('UPDATE files_fts SET body=? WHERE rowid=1', (body,))
        seen = {}
        class Response:
            def read(self): return json.dumps({'response': json.dumps({'answer':'A local answer'})}).encode()
        def opener(req, timeout):
            seen.update(json.loads(req.data))
            return Response()
        _answer, sources = ai.ask('needleproof', config=config(), opener=opener)
        self.assertIn('definitive answer', seen['prompt'])
        self.assertIn('page 9', sources[0])
        self.assertNotIn('unrelated next page', seen['prompt'])

    def test_source_verification_date_controls_rag_freshness(self):
        with sqlite3.connect(ai.DB) as con:
            con.execute('ALTER TABLE files ADD COLUMN source_verified_at REAL')
            con.execute('ALTER TABLE files ADD COLUMN source_published_at TEXT')
            con.execute('UPDATE files SET source_verified_at=? WHERE id=1', (1.0,))
        with self.assertRaisesRegex(ai.AIError, 'cannot answer'):
            ai.ask('offline guide', config=config(), opener=lambda *_args, **_kwargs: self.fail('model called'))

    def test_ask_uses_loopback_bounded_context_and_returns_citations(self):
        seen = {}
        class Response:
            def read(self): return json.dumps({'response': json.dumps({'answer':'A local answer'})}).encode()
        def opener(req, timeout):
            seen["url"], seen["timeout"], seen["payload"] = req.full_url, timeout, json.loads(req.data)
            return Response()
        answer, sources = ai.ask("offline guide", config=config(), opener=opener)
        self.assertEqual(answer, "A local answer")
        self.assertEqual(seen["url"], "http://127.0.0.1:11435/api/generate")
        self.assertLessEqual(seen["payload"]["options"]["num_predict"], 32)
        self.assertLessEqual(seen["payload"]["options"]["num_ctx"], 256)
        self.assertIn("knowledge/guide.txt", sources[0])
        bad = config(); bad["rag"]["ollama_host"] = "api.example.invalid"
        with self.assertRaisesRegex(ai.AIError, "forbidden"):
            ai.ask("offline guide", config=bad, opener=opener)

    def test_default_model_opener_refuses_redirects(self):
        class Response:
            def read(self): return json.dumps({'response': json.dumps({'answer':'A local answer'})}).encode()
        fake_opener = mock.Mock()
        fake_opener.open.return_value = Response()
        with mock.patch.object(ai.request, 'build_opener', return_value=fake_opener) as build:
            answer, _sources = ai.ask('offline guide', config=config())
        self.assertEqual(answer, 'A local answer')
        handler = build.call_args.args[0]
        self.assertIsInstance(handler, ai.request.HTTPRedirectHandler)
        with self.assertRaisesRegex(ai.AIError, 'refusing non-local fallback'):
            handler.redirect_request(None, None, 302, 'redirect', {}, 'https://example.invalid/')
        self.assertEqual(fake_opener.open.call_args.args[0].full_url,
                         'http://127.0.0.1:11435/api/generate')

    def test_no_current_source_refuses_without_inference(self):
        called = False
        def opener(*_args, **_kwargs):
            nonlocal called; called = True
        with self.assertRaisesRegex(ai.AIError, "cannot answer"):
            ai.ask("stale emergency", config=config(), opener=opener)
        self.assertFalse(called)

    def test_twenty_case_offline_evaluation(self):
        fixture = self.root / "evaluation.json"
        fixture.write_text((Path(__file__).parent / "fixtures" / "m5-evaluation.json").read_text())
        old = ai.EVALUATION; ai.EVALUATION = fixture
        try:
            with io.StringIO() as output, contextlib.redirect_stdout(output):
                self.assertEqual(ai.evaluate(config()), 0)
                self.assertIn("20/20 passed", output.getvalue())
        finally:
            ai.EVALUATION = old

    def test_graphify_requires_a_selective_measurable_win(self):
        report = self.root / "graph.json"
        report.write_text(json.dumps({"scope": "selective", "documents": 10, "fts_recall": 0.60,
                                      "graph_recall": 0.70, "peak_memory_mb": 50}))
        self.assertEqual(ai.graph_benchmark(report, config()), 0)
        report.write_text(json.dumps({"scope": "all-content", "documents": 10, "fts_recall": 0.60,
                                      "graph_recall": 0.90, "peak_memory_mb": 50}))
        self.assertEqual(ai.graph_benchmark(report, config()), 1)


if __name__ == "__main__":
    unittest.main()
