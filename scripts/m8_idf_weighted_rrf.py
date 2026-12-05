#!/usr/bin/env python3
"""Evaluate corpus-IDF-weighted per-term BM25 RRF on frozen M8 cases.

Offline retrieval diagnostic only: no model, network, answer generation, or
production configuration changes. Raw reports are private in workspace runtime.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai
import m8_retrieval_diagnostic as diagnostic
import m8_tokenwise_bm25 as tokenwise
from storage import WorkspaceGuard

ROOT = Path(__file__).resolve().parents[1]
HOLDOUT_SHA256S = {
    "afbd1d984da27c5f547237e1a3c03b81cd6600cd92f729b95f9da8daad3d3f1a",
    "9182f82771b5db1936cb94ec839a241e85336ada8d1bfb999e0e1f3dba3d1e6e",
}
CATALOG_SHA256 = "986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064"
CHUNK_CHARS = 200
CHUNK_OVERLAP = 40
TOP_PER_TERM = 50
RRF_K = 60


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def document_frequency(con, term):
    match = '"' + term.replace('"', '""') + '"'
    return con.execute("SELECT count(*) FROM chunk_fts WHERE chunk_fts MATCH ?", (match,)).fetchone()[0]


def weighted_merge(rankings, weights):
    merged = {}
    for term, ranking in zip(weights, rankings):
        seen = set()
        weight = weights[term]
        for rank, item in enumerate(ranking, 1):
            key = (item["path"], item["chunk_number"], item["normalized_text"])
            if key in seen:
                continue
            seen.add(key)
            if key not in merged:
                merged[key] = {**item, "weighted_rrf_score": 0.0, "term_hits": 0}
            merged[key]["weighted_rrf_score"] += weight / (RRF_K + rank)
            merged[key]["term_hits"] += 1
    return sorted(merged.values(), key=lambda item: (
        -item["weighted_rrf_score"], item["path"], item["chunk_number"]))


def case_result(case, con, config, source_paths, chunk_count):
    question = case["question"]
    terms = list(dict.fromkeys(ai.query_terms(question)))
    limit = config["rag"]["max_context_chars"]
    strict_rows = ai.fts_retrieve(question, config)
    strict_context = ai.context_passages(strict_rows, question, limit)
    strict_support, strict_anchors, strict_sources = diagnostic.supporting_passages(
        strict_context, case, source_paths)

    rankings, per_term = tokenwise.rank_each_term(con, terms, TOP_PER_TERM)
    unweighted = tokenwise.rrf_merge(rankings, RRF_K)
    unweighted_context = tokenwise.select_context(unweighted, limit)
    unweighted_support, unweighted_anchors, unweighted_sources = diagnostic.supporting_passages(
        unweighted_context, case, source_paths)

    dfs = {term: document_frequency(con, term) for term in terms}
    weights = {term: 1.0 + math.log((chunk_count + 1) / (df + 1))
               for term, df in dfs.items()}
    weighted = weighted_merge(rankings, weights)
    weighted_context = tokenwise.select_context(weighted, limit)
    weighted_support, weighted_anchors, weighted_sources = diagnostic.supporting_passages(
        weighted_context, case, source_paths)
    return {
        "id": case["id"], "expect_refusal": bool(case.get("expect_refusal")),
        "strict_fts_support": strict_support,
        "strict_fts_max_original_query_anchors": strict_anchors,
        "strict_fts_source_ids": strict_sources,
        "tokenwise_rrf_support": unweighted_support,
        "tokenwise_rrf_max_original_query_anchors": unweighted_anchors,
        "tokenwise_rrf_source_ids": unweighted_sources,
        "idf_weighted_rrf_support": weighted_support,
        "idf_weighted_rrf_max_original_query_anchors": weighted_anchors,
        "idf_weighted_rrf_source_ids": weighted_sources,
        "idf_weighted_rrf_candidate_count": len(weighted),
        "terms_with_hits": sum(item["hits"] > 0 for item in per_term),
        "term_document_frequencies": dfs,
        "term_weights": weights,
    }


def run(workspace, holdout_path):
    workspace = Path(os.path.abspath(workspace))
    holdout_path = diagnostic.plain_file(holdout_path, ROOT)
    if workspace.is_symlink() or not workspace.is_dir() or ROOT not in workspace.parents:
        raise ValueError("Unsafe or missing workspace")
    diagnostic.plain_file(workspace / "config/ai.json", workspace)
    catalog = diagnostic.plain_file(workspace / "index/catalog.sqlite", workspace)
    if digest(holdout_path) not in HOLDOUT_SHA256S:
        raise ValueError("Holdout hash is not in the frozen M8 evaluation set")
    if digest(catalog) != CATALOG_SHA256:
        raise ValueError("Approved catalog hash mismatch")
    guard = WorkspaceGuard(workspace, require_mount=False)
    config = json.loads((workspace / "config/ai.json").read_text())
    holdout = json.loads(holdout_path.read_text())
    with sqlite3.connect(catalog.as_uri() + "?mode=ro", uri=True) as db:
        rows = db.execute(
            "SELECT path,body,content_id,sha256 FROM files "
            "WHERE COALESCE(duplicate_of,0)=0 AND parse_status='indexed' ORDER BY path"
        ).fetchall()
    source_files = {row[2]: {"path": row[0], "sha256": row[3]} for row in rows}
    tokenwise.verify_sources(workspace, holdout, source_files)
    source_paths = {row[0]: row[2] for row in rows}
    chunks = []
    for path, body, source_id, _sha in rows:
        for number, content in enumerate(ai.chunks(body, CHUNK_CHARS, CHUNK_OVERLAP)):
            chunks.append({"path": path, "source_id": source_id,
                           "chunk_number": number, "text": content})
    chunk_index = tokenwise.create_chunk_index(chunks)
    old_root, old_db = ai.ROOT, ai.DB
    ai.ROOT, ai.DB = workspace, catalog
    try:
        results = []
        for case in holdout["cases"]:
            result = case_result(case, chunk_index, config, source_paths, len(chunks))
            results.append(result)
            print(case["id"], "weighted=" + str(result["idf_weighted_rrf_support"]), flush=True)
        guard.check()
        answerable = [item for item in results if not item["expect_refusal"]]
        controls = [item for item in results if item["expect_refusal"]]
        return {
            "schema_version": 1,
            "recorded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "holdout_sha256": digest(holdout_path), "catalog_sha256": digest(catalog),
            "source_text_sent": False, "model_calls": 0, "network_calls": 0,
            "answers_generated": 0, "answerable_cases": len(answerable),
            "control_cases": len(controls),
            "support_by_lane": {
                "strict_fts": sum(item["strict_fts_support"] for item in answerable),
                "tokenwise_rrf": sum(item["tokenwise_rrf_support"] for item in answerable),
                "idf_weighted_rrf": sum(item["idf_weighted_rrf_support"] for item in answerable),
            },
            "control_related_source_hits": sum(bool(item["idf_weighted_rrf_source_ids"])
                                                for item in controls),
            "control_false_supports": sum(item["idf_weighted_rrf_support"] for item in controls),
            "method": {"chunk_chars": CHUNK_CHARS, "chunk_overlap": CHUNK_OVERLAP,
                       "top_per_term": TOP_PER_TERM, "rrf_k": RRF_K,
                       "weight": "1 + ln((N + 1) / (df + 1))",
                       "top_context": tokenwise.TOP_CONTEXT,
                       "context_char_limit": config["rag"]["max_context_chars"]},
            "results": results,
        }
    finally:
        chunk_index.close()
        ai.ROOT, ai.DB = old_root, old_db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--holdout", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    report = run(args.workspace, args.holdout)
    runtime = Path(os.path.abspath(args.workspace)) / "runtime"
    if runtime.is_symlink():
        parser.error("Symlinked runtime directory refused")
    runtime.mkdir(exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="m8-idf-weighted-rrf-", dir=runtime))
    path = destination / "report.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("Supporting passages by lane:", report["support_by_lane"])
    print("Control false supports:", report["control_false_supports"])
    print("Private report:", path)
    return int(report["control_false_supports"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
