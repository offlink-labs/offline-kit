#!/usr/bin/env python3
"""Private M8 diagnostic: fuse original-query and local rewrite-term rankings.

Only synthetic questions are sent to the configured loopback Ollama service.
No source text is sent and no answers are generated. Raw reports stay private
under the selected workspace runtime directory.
"""
import argparse
import hashlib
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
import m8_tokenwise_bm25 as tokenwise
from storage import WorkspaceGuard

ROOT = Path(__file__).resolve().parents[1]
HOLDOUT_SHA256 = "9922f760a0214dba231aef621923e8ce20a60f474b3db7d483b4752d817a5418"
CATALOG_SHA256 = "986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064"
TOP_PER_TERM = 50
RRF_K = 60
CHUNK_CHARS = 200
CHUNK_OVERLAP = 40


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unique_terms(terms):
    result = []
    seen = set()
    for term in terms:
        key = term.casefold()
        if key not in seen:
            seen.add(key)
            result.append(term)
    return result


def case_result(case, con, config, source_paths):
    question = case["question"]
    limit = config["rag"]["max_context_chars"]
    strict_rows = ai.fts_retrieve(question, config)
    strict_context = ai.context_passages(strict_rows, question, limit)
    strict_support, strict_anchors, strict_sources = diagnostic.supporting_passages(
        strict_context, case, source_paths)

    original_terms = ai.query_terms(question)
    original_rankings, original_counts = tokenwise.rank_each_term(
        con, original_terms, TOP_PER_TERM)
    original_fused = tokenwise.rrf_merge(original_rankings, RRF_K)
    original_context = tokenwise.select_context(original_fused, limit)
    original_support, original_anchors, original_sources = diagnostic.supporting_passages(
        original_context, case, source_paths)

    result = {
        "id": case["id"], "expect_refusal": bool(case.get("expect_refusal")),
        "strict_fts_candidate_count": len(strict_rows),
        "strict_fts_support": strict_support,
        "strict_fts_max_original_query_anchors": strict_anchors,
        "strict_fts_source_ids": strict_sources,
        "original_query_tokenwise_support": original_support,
        "original_query_tokenwise_max_anchors": original_anchors,
        "original_query_tokenwise_source_ids": original_sources,
        "rewrite_called": False, "rewrite_valid": None, "rewrite_terms": None,
        "rewrite_error_stage": None, "rewrite_error_category": None,
        "rewrite_http_status": None, "rewrite_response_bytes": None,
        "rewrite_only_fts_support": False, "rewrite_only_fts_source_ids": [],
        "hybrid_support": False, "hybrid_max_original_query_anchors": 0,
        "hybrid_source_ids": [], "rewrite_block_reason": None,
        "original_terms_with_hits": sum(entry["hits"] > 0 for entry in original_counts),
        "hybrid_candidate_count": 0,
    }
    blocked = diagnostic.query_guard(case)
    if blocked:
        result["rewrite_block_reason"] = blocked
        return result

    result["rewrite_called"] = True
    try:
        terms, error = diagnostic.rewrite_terms(question, config)
    except Exception as exc:
        category, status = diagnostic.safe_request_error(exc)
        result.update(rewrite_valid=False, rewrite_error_stage="request",
                      rewrite_error_category=category, rewrite_http_status=status)
        return result
    if error:
        result.update(rewrite_valid=False, rewrite_error_stage=error["stage"],
                      rewrite_error_category=error["error"],
                      rewrite_response_bytes=error.get("response_bytes"))
        return result
    result.update(rewrite_valid=True, rewrite_terms=terms)

    rewrite_query = " ".join(terms)
    rewrite_rows = ai.fts_retrieve(rewrite_query, config)
    rewrite_context = ai.context_passages(rewrite_rows, rewrite_query, limit)
    rewrite_support, _rewrite_anchors, rewrite_sources = diagnostic.supporting_passages(
        rewrite_context, case, source_paths)
    result["rewrite_only_fts_support"] = rewrite_support
    result["rewrite_only_fts_source_ids"] = rewrite_sources

    combined_terms = unique_terms([*original_terms, *terms])
    hybrid_rankings, hybrid_counts = tokenwise.rank_each_term(
        con, combined_terms, TOP_PER_TERM)
    hybrid = tokenwise.rrf_merge(hybrid_rankings, RRF_K)
    hybrid_context = tokenwise.select_context(hybrid, limit)
    hybrid_support, hybrid_anchors, hybrid_sources = diagnostic.supporting_passages(
        hybrid_context, case, source_paths)
    result.update(
        hybrid_candidate_count=len(hybrid),
        hybrid_terms_with_hits=sum(entry["hits"] > 0 for entry in hybrid_counts),
        hybrid_support=hybrid_support,
        hybrid_max_original_query_anchors=hybrid_anchors,
        hybrid_source_ids=hybrid_sources,
    )
    return result


def run(workspace, holdout_path):
    workspace = Path(os.path.abspath(workspace))
    holdout_path = diagnostic.plain_file(holdout_path, ROOT)
    if workspace.is_symlink() or not workspace.is_dir() or ROOT not in workspace.parents:
        raise ValueError("Unsafe or missing workspace")
    diagnostic.plain_file(workspace / "config/ai.json", workspace)
    catalog = diagnostic.plain_file(workspace / "index/catalog.sqlite", workspace)
    if digest(holdout_path) != HOLDOUT_SHA256:
        raise ValueError("Frozen holdout hash mismatch")
    if digest(catalog) != CATALOG_SHA256:
        raise ValueError("Approved catalog hash mismatch")
    guard = WorkspaceGuard(workspace, require_mount=False)
    config = json.loads((workspace / "config/ai.json").read_text())
    # Keep this diagnostic off the application's ordinary local model port.
    # The dedicated service must be started explicitly on this loopback port.
    config["rag"]["ollama_host"] = "127.0.0.1:11435"
    holdout = json.loads(holdout_path.read_text())
    with sqlite3.connect(catalog.as_uri() + "?mode=ro", uri=True) as db:
        catalog_rows = db.execute(
            "SELECT path,body,content_id,sha256 FROM files "
            "WHERE COALESCE(duplicate_of,0)=0 AND parse_status='indexed' ORDER BY path"
        ).fetchall()
    source_files = {row[2]: {"path": row[0], "sha256": row[3]} for row in catalog_rows}
    tokenwise.verify_sources(workspace, holdout, source_files)
    source_paths = {row[0]: row[2] for row in catalog_rows}
    chunks = []
    for path, body, source_id, _source_hash in catalog_rows:
        for number, content in enumerate(ai.chunks(body, CHUNK_CHARS, CHUNK_OVERLAP)):
            chunks.append({"path": path, "source_id": source_id,
                           "chunk_number": number, "text": content})
    chunk_index = tokenwise.create_chunk_index(chunks)
    original_root, original_db = ai.ROOT, ai.DB
    ai.ROOT, ai.DB = workspace, catalog
    try:
        results = []
        for case in holdout["cases"]:
            result = case_result(case, chunk_index, config, source_paths)
            results.append(result)
            print(case["id"], "hybrid=" + str(result["hybrid_support"]),
                  "rewrite=" + str(result["rewrite_valid"]), flush=True)
        guard.check()
        answerable = [item for item in results if not item["expect_refusal"]]
        controls = [item for item in results if item["expect_refusal"]]
        metrics = {
            lane: sum(bool(item[key]) for item in answerable)
            for lane, key in (("strict_fts", "strict_fts_support"),
                              ("original_query_tokenwise", "original_query_tokenwise_support"),
                              ("rewrite_only_fts", "rewrite_only_fts_support"),
                              ("hybrid_rrf", "hybrid_support"))
        }
        return {
            "schema_version": 1,
            "recorded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "holdout_sha256": digest(holdout_path), "catalog_sha256": digest(catalog),
            "model": config["rag"]["default_model"], "source_text_sent": False,
            "answers_generated": 0, "answerable_cases": len(answerable),
            "control_cases": len(controls), "support_by_lane": metrics,
            "rewrite_attempts": sum(item["rewrite_called"] for item in results),
            "valid_rewrites": sum(item["rewrite_valid"] is True for item in results),
            "invalid_rewrites": sum(item["rewrite_valid"] is False for item in results),
            "control_rewrite_calls": sum(item["rewrite_called"] for item in controls),
            "control_false_supports": sum(item["hybrid_support"] for item in controls),
            "method": {"top_per_term": TOP_PER_TERM, "rrf_k": RRF_K,
                       "chunk_chars": CHUNK_CHARS, "chunk_overlap": CHUNK_OVERLAP,
                       "top_context": tokenwise.TOP_CONTEXT,
                       "context_char_limit": config["rag"]["max_context_chars"]},
            "results": results,
        }
    finally:
        chunk_index.close()
        ai.ROOT, ai.DB = original_root, original_db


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
    destination = Path(tempfile.mkdtemp(prefix="m8-original-rewrite-fusion-", dir=runtime))
    report_path = destination / "report.json"
    fd = os.open(report_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("Supporting passages by lane:", report["support_by_lane"])
    print("Control rewrite calls / false supports:",
          report["control_rewrite_calls"], "/", report["control_false_supports"])
    print("Private report:", report_path)
    print("Development diagnostic only; M8 acceptance and M1 trial gates remain open.")
    return int(report["invalid_rewrites"] > 0 or report["control_false_supports"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
