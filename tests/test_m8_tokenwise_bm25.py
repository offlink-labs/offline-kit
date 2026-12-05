import unittest

from scripts import m8_tokenwise_bm25 as experiment


class TokenwiseBM25Tests(unittest.TestCase):
    def test_rrf_promotes_items_ranked_by_multiple_independent_terms(self):
        a = {"path": "a", "chunk_number": 0, "normalized_text": "shared evidence", "text": "shared evidence"}
        b = {"path": "b", "chunk_number": 0, "normalized_text": "single hit", "text": "single hit"}
        merged = experiment.rrf_merge([[a, b], [a]])
        self.assertEqual([item["path"] for item in merged], ["a", "b"])
        self.assertEqual(merged[0]["term_hits"], 2)

    def test_same_chunk_is_not_double_counted_within_one_term_list(self):
        item = {"path": "a", "chunk_number": 1, "normalized_text": "same", "text": "same"}
        merged = experiment.rrf_merge([[item, item]])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["term_hits"], 1)

    def test_per_term_fts_returns_only_chunks_containing_that_term(self):
        chunks = [
            {"path": "a", "source_id": "source-a", "chunk_number": 0, "text": "match pattern subject"},
            {"path": "b", "source_id": "source-b", "chunk_number": 0, "text": "mapping keys are ignored"},
        ]
        con = experiment.create_chunk_index(chunks)
        try:
            rankings, counts = experiment.rank_each_term(con, ["subject", "mapping"])
        finally:
            con.close()
        self.assertEqual([item["path"] for item in rankings[0]], ["a"])
        self.assertEqual([item["path"] for item in rankings[1]], ["b"])
        self.assertEqual([item["hits"] for item in counts], [1, 1])

    def test_context_selection_obeys_chunk_and_character_caps(self):
        candidates = [
            {"path": "a", "chunk_number": 0, "text": "x" * 20},
            {"path": "b", "chunk_number": 0, "text": "y" * 20},
        ]
        selected = experiment.select_context(candidates, limit_chars=42, max_chunks=4)
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["path"], "a")


if __name__ == "__main__":
    unittest.main()
