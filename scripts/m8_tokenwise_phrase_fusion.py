#!/usr/bin/env python3
"""Evaluation-only tokenwise BM25, adjacent phrase, and local vector RRF."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai
import m8_retrieval_diagnostic as diagnostic
from m8_tokenwise_bm25 import (create_chunk_index, digest,
                               rank_each_term, select_context, verify_sources)
from storage import WorkspaceGuard

ROOT = Path(__file__).resolve().parents[1]
TOP_PER_LANE = 50
RRF_K = 60
MODEL = "all-minilm:l6-v2"
CHUNK_CHARS = 200
CHUNK_OVERLAP = 40
TOP_PER_PHRASE = 50
MAX_PHRASE_WINDOWS = 16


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


def embed(texts, endpoint, model):
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/api/embed",
        data=json.dumps({"model": model, "input": texts, "truncate": False}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.load(response)
    vectors = result.get("embeddings")
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise RuntimeError("Embedding service returned an unexpected response")
    return [[float(value) for value in vector] for vector in vectors]


def phrase_windows(question):
    """Return bounded 2- or 3-word query phrases with two meaningful terms."""
    tokens = re.findall(r"[a-z0-9_]+", question.casefold())
    candidates = []
    seen = set()
    for width in (2, 3):
        for start in range(max(0, len(tokens) - width + 1)):
            words = tokens[start:start + width]
            phrase = " ".join(words)
            if phrase in seen:
                continue
            meaningful = ai.query_terms(phrase)
            if len(set(meaningful)) < 2:
                continue
            seen.add(phrase)
            candidates.append({"phrase": phrase, "start": start,
                               "width": width, "meaningful_terms": len(set(meaningful))})
    candidates.sort(key=lambda x: (-x["meaningful_terms"], -x["width"], x["start"], x["phrase"]))
    return [item["phrase"] for item in candidates[:MAX_PHRASE_WINDOWS]]


def rank_each_phrase(con, question, limit=TOP_PER_PHRASE):
    rankings = []
    for phrase in phrase_windows(question):
        match = '"' + phrase.replace('"', '""') + '"'
        rows = con.execute("""SELECT path,source_id,chunk_number,content,bm25(chunk_fts)
            FROM chunk_fts WHERE chunk_fts MATCH ? ORDER BY bm25(chunk_fts) LIMIT ?""",
                           (match, limit)).fetchall()
        ranking = []
        for path, source_id, number, content, _score in rows:
            normalized = " ".join(content.casefold().split())
            ranking.append({"path": path, "source_id": source_id, "chunk_number": int(number),
                            "text": content, "normalized_text": normalized})
        rankings.append(ranking)
    return rankings


def dot_cosine(a, b):
    if len(a) != len(b) or not a:
        raise ValueError("Embedding dimensions do not match")
    # Ollama embeddings are normalized, but calculate cosine explicitly.
    import math
    denom = math.sqrt(sum(x*x for x in a) * sum(y*y for y in b))
    return sum(x*y for x, y in zip(a, b)) / denom if denom else 0.0


def merge_rrf(rankings):
    scores = {}
    for ranking in rankings:
        seen = set()
        for rank, item in enumerate(ranking, 1):
            key = (item["path"], item["chunk_number"], item["normalized_text"])
            if key in seen:
                continue
            seen.add(key)
            if key not in scores:
                scores[key] = {**item, "rrf_score": 0.0}
            scores[key]["rrf_score"] += 1.0 / (RRF_K + rank)
    return sorted(scores.values(), key=lambda x: (-x["rrf_score"], x["path"], x["chunk_number"]))


def vector_rank(question, chunks, vectors, endpoint):
    qvec = embed([question], endpoint, MODEL)[0]
    ranked = sorted(zip(chunks, vectors), key=lambda pair: -dot_cosine(qvec, pair[1]))[:TOP_PER_LANE]
    return [{**item, "normalized_text": " ".join(item["text"].casefold().split())}
            for item, _ in ranked]


def evaluate_case(case, con, chunks, vectors, config, source_paths, endpoint):
    terms = ai.query_terms(case["question"])
    strict = ai.context_passages(ai.fts_retrieve(case["question"], config), case["question"],
                                 config["rag"]["max_context_chars"])
    strict_ok, strict_anchors, _ = diagnostic.supporting_passages(strict, case, source_paths)
    term_lists, _ = rank_each_term(con, terms)
    lexical = merge_rrf(term_lists)
    phrase_lists = rank_each_phrase(con, case["question"])
    phrase = merge_rrf(phrase_lists)
    vector = vector_rank(case["question"], chunks, vectors, endpoint)
    fused = merge_rrf([*term_lists, *phrase_lists, vector])
    lanes = {}
    for name, candidates in (("lexical", lexical), ("phrase", phrase),
                             ("vector", vector), ("fused", fused)):
        context = select_context(candidates, config["rag"]["max_context_chars"])
        supported, anchors, sources = diagnostic.supporting_passages(context, case, source_paths)
        lanes[name] = {"support": supported, "max_anchor_count": anchors,
                       "source_ids": sources,
                       "related_source_ids": sorted({source_paths[p["path"]] for p in context
                                                      if p["path"] in source_paths})}
    return {"id": case["id"], "expect_refusal": bool(case.get("expect_refusal")),
            "meaningful_query_terms": len(terms),
            "strict_fts_support": strict_ok, "strict_fts_max_anchor_count": strict_anchors,
            **lanes}


def run(workspace, holdout_path, endpoint):
    workspace = Path(os.path.abspath(workspace))
    holdout_path = diagnostic.plain_file(holdout_path, ROOT)
    if workspace.is_symlink() or not workspace.is_dir() or (workspace != ROOT and ROOT not in workspace.parents):
        raise ValueError("Unsafe or missing workspace")
    diagnostic.plain_file(workspace / "config/ai.json", workspace)
    diagnostic.plain_file(workspace / "index/catalog.sqlite", workspace)
    guard = WorkspaceGuard(workspace, require_mount=False)
    config = json.loads((workspace / "config/ai.json").read_text())
    holdout = json.loads(holdout_path.read_text())
    if digest(holdout_path) != "285cb915c53ba5f0f3f97c3fd6e9c8536fe0c0ab045275514994a38466bf0319":
        raise ValueError("Frozen holdout hash mismatch")
    if digest(workspace / "index/catalog.sqlite") != "986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064":
        raise ValueError("Frozen catalog hash mismatch")
    chunks, source_files = build_chunks(workspace)
    verify_sources(workspace, holdout, source_files)
    source_paths = {entry["path"]: source_id for source_id, entry in source_files.items()}
    # Embed local catalog chunks in bounded batches, retaining vectors only in memory.
    vectors = []
    for offset in range(0, len(chunks), 64):
        vectors.extend(embed([x["text"] for x in chunks[offset:offset + 64]], endpoint, MODEL))
        if offset % 640 == 0:
            print(f"embedded {min(offset + 64, len(chunks))}/{len(chunks)} chunks", flush=True)
    con = create_chunk_index(chunks)
    old_root, old_db = ai.ROOT, ai.DB
    ai.ROOT, ai.DB = workspace, workspace / "index/catalog.sqlite"
    try:
        results = []
        for case in holdout["cases"]:
            results.append(evaluate_case(case, con, chunks, vectors, config, source_paths, endpoint))
            print(results[-1]["id"], "evaluated", flush=True)
        guard.check()
        answerable = [x for x in results if not x["expect_refusal"]]
        controls = [x for x in results if x["expect_refusal"]]
        return {"schema_version": 1, "recorded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "holdout_sha256": digest(holdout_path), "catalog_sha256": digest(workspace / "index/catalog.sqlite"),
                "model": MODEL, "endpoint": endpoint, "source_text_sent": True,
                "model_calls": len(holdout["cases"]) + (len(chunks) + 63) // 64,
                "network_calls": len(holdout["cases"]) + (len(chunks) + 63) // 64,
                "answers_generated": 0,
                "method": {"chunk_chars": CHUNK_CHARS, "chunk_overlap": CHUNK_OVERLAP,
                           "top_per_term": TOP_PER_LANE, "top_per_phrase": TOP_PER_PHRASE,
                           "max_phrase_windows_per_query": MAX_PHRASE_WINDOWS,
                           "top_vector": TOP_PER_LANE, "rrf_k": RRF_K, "top_context": 4,
                           "context_char_limit": config["rag"]["max_context_chars"]},
                "catalog_chunks": len(chunks), "answerable_cases": len(answerable), "controls": len(controls),
                "strict_fts_support": sum(x["strict_fts_support"] for x in answerable),
                "lexical_support": sum(x["lexical"]["support"] for x in answerable),
                "phrase_support": sum(x["phrase"]["support"] for x in answerable),
                "vector_support": sum(x["vector"]["support"] for x in answerable),
                "fused_support": sum(x["fused"]["support"] for x in answerable),
                "control_related_source_hits": sum(bool(x["fused"]["related_source_ids"]) for x in controls),
                "control_false_supports": sum(x["fused"]["support"] for x in controls), "results": results}
    finally:
        con.close()
        ai.ROOT, ai.DB = old_root, old_db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--holdout", type=Path, required=True)
    parser.add_argument("--endpoint", default="http://127.0.0.1:11435")
    args = parser.parse_args()
    os.umask(0o077)
    report = run(args.workspace, args.holdout, args.endpoint)
    runtime = Path(os.path.abspath(args.workspace)) / "runtime"
    runtime.mkdir(exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="m8-tokenwise-phrase-fusion-", dir=runtime))
    path = destination / "report.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(f"Fused support: {report['fused_support']}/{report['answerable_cases']}")
    print(f"Control related-source hits: {report['control_related_source_hits']}/{report['controls']}")
    print(f"Private report: {path}")
    return int(report["fused_support"] != report["answerable_cases"] or report["control_false_supports"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
