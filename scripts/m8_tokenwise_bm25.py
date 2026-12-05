#!/usr/bin/env python3
"""Evaluate tokenwise BM25 rank fusion on a frozen M8 holdout.

Evaluation-only: local catalog reads, in-memory FTS5 index, no model or network
calls, and private aggregate reports under the selected workspace runtime.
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
from storage import WorkspaceGuard

ROOT = Path(__file__).resolve().parents[1]
TOP_PER_TERM = 50
RRF_K = 60
TOP_CONTEXT = 4
CHUNK_CHARS = 900
CHUNK_OVERLAP = 120


def rrf_merge(rankings, k=RRF_K):
    """Fuse ranked lists keyed by canonical path, chunk number, and text."""
    merged = {}
    for ranking in rankings:
        seen_in_list = set()
        for rank, item in enumerate(ranking, 1):
            key = (item["path"], item["chunk_number"], item["normalized_text"])
            if key in seen_in_list:
                continue
            seen_in_list.add(key)
            if key not in merged:
                merged[key] = {**item, "rrf_score": 0.0, "term_hits": 0}
            merged[key]["rrf_score"] += 1.0 / (k + rank)
            merged[key]["term_hits"] += 1
    return sorted(merged.values(), key=lambda item: (-item["rrf_score"], item["path"], item["chunk_number"]))


def create_chunk_index(chunks):
    con = sqlite3.connect(":memory:")
    con.execute("""CREATE VIRTUAL TABLE chunk_fts USING fts5(
        path UNINDEXED, source_id UNINDEXED, chunk_number UNINDEXED,
        content, tokenize='unicode61')""")
    con.executemany("INSERT INTO chunk_fts(path,source_id,chunk_number,content) VALUES(?,?,?,?)",
                    [(item["path"], item["source_id"], item["chunk_number"], item["text"])
                     for item in chunks])
    return con


def rank_each_term(con, terms, limit=TOP_PER_TERM):
    rankings = []
    counts = []
    for term in dict.fromkeys(terms):
        # Tokens come from ai.query_terms, but quote them as data regardless.
        match = '"' + term.replace('"', '""') + '"'
        rows = con.execute("""SELECT path,source_id,chunk_number,content,bm25(chunk_fts)
            FROM chunk_fts WHERE chunk_fts MATCH ? ORDER BY bm25(chunk_fts) LIMIT ?""",
                           (match, limit)).fetchall()
        ranking = []
        for path, source_id, number, content, _score in rows:
            normalized = " ".join(content.casefold().split())
            ranking.append({"path": path, "source_id": source_id, "chunk_number": int(number),
                            "text": content, "normalized_text": normalized})
        rankings.append(ranking)
        counts.append({"term_index": len(counts), "hits": len(ranking)})
    return rankings, counts


def select_context(candidates, limit_chars, max_chunks=TOP_CONTEXT):
    selected = []
    used = 0
    for item in candidates:
        citation = f"{item['path']}; chunk {item['chunk_number'] + 1}"
        passage = {"path": item["path"], "excerpt": item["text"], "citation": citation}
        cost = len("SOURCE: " + citation + "\n") + len(item["text"]) + (2 if selected else 0)
        if used + cost > limit_chars:
            continue
        selected.append(passage)
        used += cost
        if len(selected) >= max_chunks:
            break
    return selected


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build_chunks(workspace):
    db = workspace / "index/catalog.sqlite"
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as con:
        rows = con.execute("""SELECT path,body,content_id,sha256 FROM files
            WHERE COALESCE(duplicate_of,0)=0 AND parse_status='indexed' ORDER BY path""").fetchall()
    chunks = []
    source_files = {}
    for path, body, source_id, source_hash in rows:
        source_files[source_id] = {"path": path, "sha256": source_hash}
        for number, content in enumerate(ai.chunks(body, CHUNK_CHARS, CHUNK_OVERLAP)):
            chunks.append({"path": path, "source_id": source_id,
                           "chunk_number": number, "text": content})
    return chunks, source_files


def verify_sources(workspace, holdout, source_files):
    for source in holdout.get("sources", []):
        indexed = source_files.get(source["id"])
        if not indexed or indexed["path"] != source["path"]:
            raise ValueError("Holdout source identity does not match the catalog")
        source_path = diagnostic.plain_file(workspace / source["path"], workspace)
        actual = digest(source_path)
        if actual != source["sha256"]:
            raise ValueError("Holdout source hash does not match the stored file")
        if indexed["sha256"] and indexed["sha256"] != source["sha256"]:
            raise ValueError("Holdout source hash does not match the indexed record")


def case_result(case, con, config, source_paths):
    question = case["question"]
    terms = ai.query_terms(question)
    strict_rows = ai.fts_retrieve(question, config)
    strict_passages = ai.context_passages(strict_rows, question, config["rag"]["max_context_chars"])
    strict_supported, strict_anchor_count, strict_sources = diagnostic.supporting_passages(
        strict_passages, case, source_paths)

    rankings, per_term = rank_each_term(con, terms)
    fused = rrf_merge(rankings)
    context = select_context(fused, config["rag"]["max_context_chars"])
    lexical_supported, anchor_count, lexical_sources = diagnostic.supporting_passages(
        context, case, source_paths)
    return {
        "id": case["id"], "expect_refusal": bool(case.get("expect_refusal")),
        "meaningful_query_terms": len(terms),
        "strict_fts_candidate_count": len(strict_rows),
        "strict_fts_passage_count": len(strict_passages),
        "strict_fts_support": strict_supported,
        "strict_fts_max_anchor_count": strict_anchor_count,
        "strict_fts_source_ids": strict_sources,
        "tokenwise_term_lists_with_hits": sum(item["hits"] > 0 for item in per_term),
        "tokenwise_candidate_count": len(fused),
        "tokenwise_context_count": len(context),
        "tokenwise_support": lexical_supported,
        "tokenwise_max_anchor_count": anchor_count,
        "tokenwise_source_ids": lexical_sources,
        "tokenwise_related_source_ids": sorted({source_paths[item["path"]] for item in context
                                                if item["path"] in source_paths}),
    }


def run(workspace, holdout_path):
    workspace = Path(os.path.abspath(workspace))
    holdout_path = diagnostic.plain_file(holdout_path, ROOT)
    if workspace.is_symlink() or not workspace.is_dir() or ROOT not in workspace.parents:
        raise ValueError("Unsafe or missing workspace")
    diagnostic.plain_file(workspace / "config/ai.json", workspace)
    diagnostic.plain_file(workspace / "index/catalog.sqlite", workspace)
    guard = WorkspaceGuard(workspace, require_mount=False)
    config = json.loads((workspace / "config/ai.json").read_text())
    holdout = json.loads(holdout_path.read_text())
    cases = holdout.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Holdout has no cases")

    chunks, source_files = build_chunks(workspace)
    verify_sources(workspace, holdout, source_files)
    source_paths = {entry["path"]: source_id for source_id, entry in source_files.items()}
    chunk_index = create_chunk_index(chunks)
    old_root, old_db = ai.ROOT, ai.DB
    ai.ROOT, ai.DB = workspace, workspace / "index/catalog.sqlite"
    try:
        results = []
        for case in cases:
            result = case_result(case, chunk_index, config, source_paths)
            results.append(result)
            print(case["id"], "tokenwise_hits=" + str(result["tokenwise_candidate_count"]), flush=True)
        guard.check()
        answerable = [item for item in results if not item["expect_refusal"]]
        controls = [item for item in results if item["expect_refusal"]]
        return {
            "schema_version": 1,
            "recorded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "holdout_sha256": digest(holdout_path), "catalog_sha256": digest(workspace / "index/catalog.sqlite"),
            "source_text_sent": False, "model_calls": 0, "network_calls": 0,
            "method": {"name": "per-token BM25 reciprocal-rank fusion",
                       "top_per_term": TOP_PER_TERM, "rrf_k": RRF_K,
                       "chunk_chars": CHUNK_CHARS, "chunk_overlap": CHUNK_OVERLAP,
                       "top_context": TOP_CONTEXT, "context_char_limit": config["rag"]["max_context_chars"]},
            "catalog_chunks": len(chunks), "answerable_cases": len(answerable),
            "strict_fts_support": sum(item["strict_fts_support"] for item in answerable),
            "tokenwise_support": sum(item["tokenwise_support"] for item in answerable),
            "controls": len(controls),
            "control_related_source_hits": sum(bool(item["tokenwise_related_source_ids"]) for item in controls),
            "control_false_supports": sum(item["tokenwise_support"] for item in controls),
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
    destination = Path(tempfile.mkdtemp(prefix="m8-tokenwise-bm25-", dir=runtime))
    path = destination / "report.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("Strict FTS supporting passages:", report["strict_fts_support"], "/", report["answerable_cases"])
    print("Tokenwise BM25 supporting passages:", report["tokenwise_support"], "/", report["answerable_cases"])
    print("Private report:", path)
    return int(report["control_false_supports"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
