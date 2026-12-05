#!/usr/bin/env python3
"""Evaluate fixed distinct-query-term coverage reranking on frozen M8 cases.

Evaluation-only: local catalog reads and in-memory FTS5, with no network or
model calls. Private aggregate reports are saved under workspace runtime.
"""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai
import m8_retrieval_diagnostic as diagnostic
from m8_tokenwise_bm25 import (create_chunk_index, digest, rank_each_term,
                               rrf_merge, select_context, verify_sources)
from storage import WorkspaceGuard

ROOT = Path(__file__).resolve().parents[1]
HOLDOUT_SHA256 = "74cc6e58c42e4709d0fef99d53c1b8fc6e192a1c3563734d187d730e85d71bcd"
CATALOG_SHA256 = "986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064"
TOP_CONTEXT = 4
TOP_PER_TERM = 50
RRF_K = 60
CHUNK_CHARS = 200
CHUNK_OVERLAP = 40


def build_chunks(workspace):
    db = workspace / "index/catalog.sqlite"
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as con:
        rows = con.execute("""SELECT path,body,content_id,sha256 FROM files
            WHERE COALESCE(duplicate_of,0)=0 AND parse_status='indexed' ORDER BY path""").fetchall()
    chunks, source_files = [], {}
    for path, body, source_id, source_hash in rows:
        source_files[source_id] = {"path": path, "sha256": source_hash}
        for number, text in enumerate(ai.chunks(body, CHUNK_CHARS, CHUNK_OVERLAP)):
            chunks.append({"path": path, "source_id": source_id,
                           "chunk_number": number, "text": text})
    return chunks, source_files


def coverage_first(candidates, query_terms):
    """Rank by exact distinct query-term coverage, then fixed RRF score."""
    terms = set(query_terms)
    ranked = []
    for item in candidates:
        present = terms & set(ai.query_terms(item["text"]))
        ranked.append({**item, "query_term_coverage": len(present)})
    return sorted(ranked, key=lambda x: (-x["query_term_coverage"],
                                         -x["rrf_score"], x["path"], x["chunk_number"]))


def scored_context(passages, case, source_paths):
    supported, overlap, sources = diagnostic.supporting_passages(passages, case, source_paths)
    return {"support": supported, "max_anchor_count": overlap, "source_ids": sources,
            "related_source_ids": sorted({source_paths[p["path"]] for p in passages
                                           if p["path"] in source_paths})}


def evaluate_case(case, con, config, source_paths):
    terms = ai.query_terms(case["question"])
    strict_rows = ai.fts_retrieve(case["question"], config)
    strict_context = ai.context_passages(strict_rows, case["question"],
                                         config["rag"]["max_context_chars"])
    strict = scored_context(strict_context, case, source_paths)

    term_rankings, term_counts = rank_each_term(con, terms)
    baseline = rrf_merge(term_rankings, k=RRF_K)
    coverage = coverage_first(baseline, terms)
    baseline_context = select_context(baseline, config["rag"]["max_context_chars"])
    coverage_context = select_context(coverage, config["rag"]["max_context_chars"])
    baseline_score = scored_context(baseline_context, case, source_paths)
    coverage_score = scored_context(coverage_context, case, source_paths)
    return {"id": case["id"], "expect_refusal": bool(case.get("expect_refusal")),
            "meaningful_query_terms": len(terms),
            "strict_fts_support": strict["support"], "strict_fts_source_ids": strict["source_ids"],
            "tokenwise_support": baseline_score["support"],
            "tokenwise_source_ids": baseline_score["source_ids"],
            "tokenwise_related_source_ids": baseline_score["related_source_ids"],
            "coverage_support": coverage_score["support"],
            "coverage_source_ids": coverage_score["source_ids"],
            "coverage_related_source_ids": coverage_score["related_source_ids"],
            "coverage_top_chunk_terms": coverage[0]["query_term_coverage"] if coverage else 0,
            "tokenwise_term_lists_with_hits": sum(x["hits"] > 0 for x in term_counts)}


def run(workspace, holdout_path):
    workspace = Path(os.path.abspath(workspace))
    holdout_path = diagnostic.plain_file(holdout_path, ROOT)
    if workspace.is_symlink() or not workspace.is_dir() or ROOT not in workspace.parents:
        raise ValueError("Unsafe or missing workspace")
    diagnostic.plain_file(workspace / "config/ai.json", workspace)
    catalog = diagnostic.plain_file(workspace / "index/catalog.sqlite", workspace)
    if digest(catalog) != CATALOG_SHA256:
        raise ValueError("Frozen catalog hash mismatch")
    if digest(holdout_path) != HOLDOUT_SHA256:
        raise ValueError("Frozen holdout hash mismatch")
    guard = WorkspaceGuard(workspace, require_mount=False)
    config = json.loads((workspace / "config/ai.json").read_text())
    holdout = json.loads(holdout_path.read_text())
    cases = holdout.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Holdout has no cases")

    chunks, source_files = build_chunks(workspace)
    verify_sources(workspace, holdout, source_files)
    source_paths = {info["path"]: source_id for source_id, info in source_files.items()}
    con = create_chunk_index(chunks)
    old_root, old_db = ai.ROOT, ai.DB
    ai.ROOT, ai.DB = workspace, workspace / "index/catalog.sqlite"
    try:
        results = []
        for case in cases:
            result = evaluate_case(case, con, config, source_paths)
            results.append(result)
            print(case["id"], "coverage=" + str(result["coverage_top_chunk_terms"]), flush=True)
        guard.check()
        answerable = [x for x in results if not x["expect_refusal"]]
        controls = [x for x in results if x["expect_refusal"]]
        return {"schema_version": 1,
                "recorded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "holdout_sha256": digest(holdout_path), "catalog_sha256": digest(catalog),
                "source_text_sent": False, "model_calls": 0, "network_calls": 0,
                "answers_generated": 0,
                "method": {"name": "distinct-query-term coverage first, RRF tie-break",
                           "candidate_pool": "union of per-query-term top BM25 chunks",
                           "top_per_term": TOP_PER_TERM, "rrf_k": RRF_K,
                           "coverage": "count of distinct meaningful original-query terms present in chunk",
                           "chunk_chars": CHUNK_CHARS, "chunk_overlap": CHUNK_OVERLAP,
                           "top_context": TOP_CONTEXT,
                           "context_char_limit": config["rag"]["max_context_chars"]},
                "catalog_chunks": len(chunks), "answerable_cases": len(answerable),
                "controls": len(controls),
                "strict_fts_support": sum(x["strict_fts_support"] for x in answerable),
                "tokenwise_support": sum(x["tokenwise_support"] for x in answerable),
                "coverage_support": sum(x["coverage_support"] for x in answerable),
                "control_related_source_hits": sum(bool(x["coverage_related_source_ids"])
                                                    for x in controls),
                "control_false_supports": sum(x["coverage_support"] for x in controls),
                "results": results}
    finally:
        con.close()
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
    destination = Path(tempfile.mkdtemp(prefix="m8-term-coverage-rerank-", dir=runtime))
    path = destination / "report.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("Tokenwise baseline:", report["tokenwise_support"], "/", report["answerable_cases"])
    print("Coverage rerank:", report["coverage_support"], "/", report["answerable_cases"])
    print("Private report:", path)
    return int(report["coverage_support"] != report["answerable_cases"] or
               report["control_false_supports"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
