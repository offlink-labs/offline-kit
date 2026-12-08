import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from scripts import m8_retrieval_diagnostic as diagnostic


class RetrievalDiagnosticOutputTests(unittest.TestCase):
    def test_diagnostic_url_accepts_only_explicit_ipv4_loopback(self):
        self.assertEqual(diagnostic.diagnostic_url({"rag": {"ollama_host": "127.0.0.1:11435"}}),
                         "http://127.0.0.1:11435/api/generate")
        for host in ("localhost:11435", "192.168.1.20:11435", "127.0.0.1", "127.0.0.1:11435/path"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                diagnostic.diagnostic_url({"rag": {"ollama_host": host}})

    def test_accepts_schema_shaped_term_response(self):
        raw = json.dumps({"response": json.dumps({"terms": ["function", "defaults"]})}).encode()
        terms, error = diagnostic.decode_rewrite(raw)
        self.assertEqual(terms, ["function", "defaults"])
        self.assertIsNone(error)

    def test_invalid_term_output_returns_category_without_raw_text(self):
        raw = json.dumps({"response": json.dumps({"terms": ["valid", "bad term"]})}).encode()
        terms, error = diagnostic.decode_rewrite(raw)
        self.assertIsNone(terms)
        self.assertEqual(error, "term_contains_whitespace")
        self.assertNotIn("bad term", error)

    def test_rejects_missing_field_and_malformed_json(self):
        self.assertEqual(diagnostic.decode_rewrite(b'{"done":true}'), (None, "missing_response_field"))
        self.assertEqual(diagnostic.decode_rewrite(b"not json"), (None, "invalid_json"))

    def test_rewrite_records_only_validation_category_and_byte_count(self):
        raw = json.dumps({"response": "untrusted raw output"}).encode()

        class Response:
            def read(self):
                return raw

        terms, error = diagnostic.rewrite_terms(
            "How are defaults evaluated?", {"rag": {"default_model": "local", "max_num_ctx": 256,
                                                        "ollama_host": "127.0.0.1:11435"}},
            opener=lambda _request, timeout: Response())
        self.assertIsNone(terms)
        self.assertEqual(error["stage"], "validation")
        self.assertEqual(error["error"], "response_not_json")
        self.assertEqual(error["response_bytes"], len(raw))
        self.assertNotIn("untrusted raw output", json.dumps(error))

    def test_request_errors_are_sanitized(self):
        self.assertEqual(diagnostic.safe_request_error(TimeoutError("private payload")), ("timeout", None))
        self.assertEqual(diagnostic.safe_request_error(URLError(ConnectionRefusedError("private payload"))),
                         ("connection_refused", None))
        self.assertEqual(diagnostic.safe_request_error(HTTPError("local", 503, "private", {}, None)),
                         ("http_error", 503))
        self.assertEqual(diagnostic.safe_request_error(URLError("private payload")), ("url_error", None))

    def test_case_result_persists_request_error_without_exception_text(self):
        case = {"id": "M8-ERR-01", "question": "What does a flashlight need?",
                "source_ids": ["fema-emergency-supply-list"],
                "expected_passage": "extra batteries", "expect_refusal": False}
        with patch.object(diagnostic.ai, "fts_retrieve", return_value=[]), \
             patch.object(diagnostic.ai, "context_passages", return_value=[]), \
             patch.object(diagnostic, "rewrite_terms",
                          side_effect=TimeoutError("private response body")):
            result = diagnostic.case_result(case, {}, {"rag": {"max_context_chars": 100}})

        self.assertEqual(result["rewrite_error_stage"], "request")
        self.assertEqual(result["rewrite_error_category"], "timeout")
        self.assertIsNone(result["rewrite_http_status"])
        self.assertNotIn("private response body", json.dumps(result))

    def test_case_result_persists_validation_reason_without_invalid_output(self):
        case = {"id": "M8-ERR-02", "question": "What does a flashlight need?",
                "source_ids": ["fema-emergency-supply-list"],
                "expected_passage": "extra batteries", "expect_refusal": False}
        error = {"stage": "validation", "error": "term_contains_whitespace",
                 "response_bytes": 84}
        with patch.object(diagnostic.ai, "fts_retrieve", return_value=[]), \
             patch.object(diagnostic.ai, "context_passages", return_value=[]), \
             patch.object(diagnostic, "rewrite_terms", return_value=(None, error)):
            result = diagnostic.case_result(case, {}, {"rag": {"max_context_chars": 100}})

        self.assertEqual(result["rewrite_error_stage"], "validation")
        self.assertEqual(result["rewrite_error_category"], "term_contains_whitespace")
        self.assertEqual(result["rewrite_response_bytes"], 84)
        self.assertNotIn("terms", result["rewrite_terms"] or [])

    def test_candidate_context_uses_rewrite_then_scores_original_anchors(self):
        case = {"id": "M8-CTX-01", "question": "What can signal for help?",
                "source_ids": ["fema-emergency-supply-list"],
                "expected_passage": "Whistle to signal for help", "expect_refusal": False}
        passage = {"path": "knowledge/survival/fema-emergency-supply-list.pdf",
                   "excerpt": "Whistle to signal for help"}
        config = {"rag": {"max_context_chars": 100}}
        with patch.object(diagnostic.ai, "fts_retrieve", side_effect=[[], ["row"]]), \
             patch.object(diagnostic.ai, "context_passages", side_effect=[[], [passage]]) as contexts, \
             patch.object(diagnostic, "rewrite_terms", return_value=(["whistle", "signal"], None)):
            result = diagnostic.case_result(case, {passage["path"]: "fema-emergency-supply-list"}, config)

        self.assertTrue(result["supporting"])
        self.assertEqual(result["max_original_query_anchors"], 2)
        self.assertEqual(contexts.call_args_list[1].args[1], "whistle signal")

    def test_guard_reports_negation_and_refusal_before_model_call(self):
        self.assertEqual(diagnostic.query_guard({"question": "What is kept when not both sets contain it?",
                                                 "expect_refusal": False}), "negation_constraint")
        self.assertEqual(diagnostic.query_guard({"question": "How many bytes are guaranteed?",
                                                 "expect_refusal": True}), "unsupported_control")
        self.assertIsNone(diagnostic.query_guard({"question": "How do positional-only parameters work?",
                                                  "expect_refusal": False}))


if __name__ == "__main__":
    unittest.main()
