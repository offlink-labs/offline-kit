#!/usr/bin/env python3
"""Run a private, query-only M8 retrieval diagnostic against a frozen holdout.

Only synthetic questions are sent to the configured loopback Ollama service.
The private report contains accepted rewrite terms and sanitized failure
categories, never raw model responses, source excerpts, or full questions.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import sys
import tempfile
import time
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai
from storage import WorkspaceGuard

ROOT = Path(__file__).resolve().parents[1]
TERM_SCHEMA = {
    "type": "object",
    "properties": {"terms": {"type": "array", "items": {
        "type": "string", "pattern": "^[A-Za-z][A-Za-z0-9_]{0,63}$"
    }, "minItems": 2, "maxItems": 4}},
    "required": ["terms"],
    "additionalProperties": False,
}
TERM_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
NEGATION_RE = re.compile(r"\b(?:not|no|never|without|except|neither|nor)\b", re.I)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def plain_file(path, base):
    base = Path(os.path.abspath(base))
    path = Path(os.path.abspath(path))
    if base.is_symlink() or path == base or base not in path.parents:
        raise ValueError("Unsafe diagnostic path")
    current = base
    for part in path.relative_to(base).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Symlinked diagnostic input refused")
    if not path.is_file():
        raise ValueError("Missing diagnostic input")
    return path


def validate_terms(value):
    """Return (terms, safe reason); don't include raw output in diagnostics."""
    if not isinstance(value, dict) or set(value) != {"terms"}:
        return None, "invalid_object_shape"
    terms = value["terms"]
    if not isinstance(terms, list):
        return None, "terms_not_array"
    if not 2 <= len(terms) <= 4:
        return None, "term_count_out_of_range"
    if any(not isinstance(term, str) for term in terms):
        return None, "term_not_string"
    for term in terms:
        if not term:
            return None, "term_empty"
        if len(term) > 64:
            return None, "term_too_long"
        if any(character.isspace() for character in term):
            return None, "term_contains_whitespace"
        if not term.isascii():
            return None, "term_non_ascii"
        if not term[0].isalpha():
            return None, "term_must_start_with_letter"
        if not TERM_RE.fullmatch(term):
            return None, "term_contains_disallowed_character"
    normalized = [term.casefold() for term in terms]
    if len(set(normalized)) != len(normalized):
        return None, "duplicate_terms"
    return terms, None


def decode_rewrite(raw):
    try:
        payload = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "invalid_json"
    if not isinstance(payload, dict) or not isinstance(payload.get("response"), str):
        return None, "missing_response_field"
    try:
        structured = json.loads(payload["response"])
    except json.JSONDecodeError:
        return None, "response_not_json"
    return validate_terms(structured)


def diagnostic_url(config):
    """Allow diagnostic-only alternate ports while requiring IPv4 loopback."""
    host = config.get("rag", {}).get("ollama_host", "")
    try:
        parsed = urlsplit("//" + host)
        port = parsed.port
    except (AttributeError, ValueError):
        raise ValueError("Diagnostic Ollama host must be IPv4 loopback with an explicit port") from None
    if (parsed.hostname != "127.0.0.1" or port is None or not 1 <= port <= 65535
            or parsed.username is not None or parsed.password is not None
            or parsed.path or parsed.query or parsed.fragment):
        raise ValueError("Diagnostic Ollama host must be IPv4 loopback with an explicit port")
    return f"http://127.0.0.1:{port}/api/generate"


def safe_request_error(exc):
    """Map request/parser exceptions to bounded categories; omit exception text."""
    if isinstance(exc, HTTPError):
        return "http_error", int(exc.code)
    if isinstance(exc, URLError):
        reason = exc.reason
        if isinstance(reason, TimeoutError):
            return "timeout", None
        if isinstance(reason, ConnectionRefusedError):
            return "connection_refused", None
        if isinstance(reason, ConnectionResetError):
            return "connection_reset", None
        if isinstance(reason, socket.gaierror):
            return "name_resolution_error", None
        return "url_error", None
    if isinstance(exc, TimeoutError):
        return "timeout", None
    if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError)):
        return "response_decode_error", None
    if isinstance(exc, OSError):
        if isinstance(exc, ConnectionRefusedError):
            return "connection_refused", None
        if isinstance(exc, ConnectionResetError):
            return "connection_reset", None
        return "io_error", None
    return "unexpected_error", None


def rewrite_terms(question, config, *, opener=None):
    prompt = (
        "Convert this question into 2 to 4 distinctive single-word search terms. "
        "Every term must be one alphabetic token with no spaces or punctuation. "
        "Keep key concepts and constraints. Do not answer the question. "
        "Return only the required JSON object.\nQuestion: " + question
    )
    body = json.dumps({
        "model": config["rag"]["default_model"], "prompt": prompt,
        "stream": False, "format": TERM_SCHEMA,
        "options": {"num_predict": 96, "num_ctx": config["rag"]["max_num_ctx"]},
    }).encode()
    request = ai.request.Request(diagnostic_url(config), data=body,
                                 headers={"Content-Type": "application/json"})
    response = (opener or ai._local_urlopen)(request, timeout=90)
    raw = response.read()
    terms, validation_error = decode_rewrite(raw)
    if validation_error:
        # For invalid content, record only byte count and the reason category.
        return None, {"stage": "validation", "error": validation_error,
                      "response_bytes": len(raw)}
    return terms, None


def query_guard(case):
    if case.get("expect_refusal"):
        return "unsupported_control"
    if NEGATION_RE.search(case["question"]):
        return "negation_constraint"
    if re.search(r"\b\d+(?:\.\d+)*\b", case["question"]):
        return "numeric_or_version_constraint"
    if re.search(r"\b(?:today|currently|latest|current)\b", case["question"], re.I):
        return "currentness_constraint"
    return None


def supporting_passages(passages, case, source_paths):
    expected = " ".join(case.get("expected_passage", "").casefold().split())
    source_ids = set(case.get("source_ids", []))
    query_tokens = set(ai.query_terms(case["question"]))
    max_anchors = 0
    supporting_ids = set()
    for passage in passages:
        source_id = source_paths.get(passage["path"])
        text = " ".join(passage["excerpt"].casefold().split())
        anchors = query_tokens & set(re.findall(r"[a-z0-9_]+", text))
        max_anchors = max(max_anchors, len(anchors))
        if expected and expected in text and source_id in source_ids and len(anchors) >= 2:
            supporting_ids.add(source_id)
    return bool(supporting_ids), max_anchors, sorted(supporting_ids)


def case_result(case, source_paths, config):
    question = case["question"]
    baseline_rows = ai.fts_retrieve(question, config)
    baseline_passages = ai.context_passages(baseline_rows, question, config["rag"]["max_context_chars"])
    baseline_supported, baseline_anchors, baseline_source_ids = supporting_passages(
        baseline_passages, case, source_paths)
    result = {
        "id": case["id"], "expect_refusal": bool(case.get("expect_refusal")),
        "baseline_candidate_count": len(baseline_rows),
        "baseline_passage_count": len(baseline_passages),
        "baseline_supported": baseline_supported,
        "baseline_max_original_query_anchors": baseline_anchors,
        "baseline_source_ids": baseline_source_ids,
        "rewrite_called": False, "rewrite_terms": None, "rewrite_valid": None,
        "rewrite_error_stage": None, "rewrite_error_category": None,
        "rewrite_http_status": None, "rewrite_response_bytes": None,
        "candidate_candidate_count": 0, "candidate_passage_count": 0,
        "supporting": False, "max_original_query_anchors": 0,
        "supporting_source_ids": [],
    }
    blocked = query_guard(case)
    if blocked:
        result["rewrite_block_reason"] = blocked
        return result

    result["rewrite_called"] = True
    try:
        terms, error = rewrite_terms(question, config)
    except Exception as exc:  # Keep failures actionable without persisting payloads.
        category, status = safe_request_error(exc)
        result.update(rewrite_valid=False, rewrite_error_stage="request", rewrite_error_category=category,
                      rewrite_http_status=status)
        return result
    if error:
        result.update(rewrite_valid=False, rewrite_error_stage=error["stage"],
                      rewrite_error_category=error["error"],
                      rewrite_response_bytes=error.get("response_bytes"))
        return result
    result.update(rewrite_valid=True, rewrite_terms=terms)
    candidate_question = " ".join(terms)
    rows = ai.fts_retrieve(candidate_question, config)
    # Select the candidate context with the rewritten query, then score it
    # against original-question anchors below. Requiring every original term
    # here would erase the paraphrase recovery this diagnostic measures.
    passages = ai.context_passages(rows, candidate_question, config["rag"]["max_context_chars"])
    result["candidate_candidate_count"] = len(rows)
    result["candidate_passage_count"] = len(passages)
    result["supporting"], result["max_original_query_anchors"], result["supporting_source_ids"] = (
        supporting_passages(passages, case, source_paths))
    return result


def run(workspace, holdout_path):
    workspace = Path(os.path.abspath(workspace))
    holdout_path = Path(os.path.abspath(holdout_path))
    if workspace.is_symlink() or not workspace.is_dir() or ROOT not in workspace.parents:
        raise ValueError("Unsafe or missing workspace")
    plain_file(workspace / "config/ai.json", workspace)
    plain_file(workspace / "index/catalog.sqlite", workspace)
    plain_file(holdout_path, ROOT)
    guard = WorkspaceGuard(workspace, require_mount=False)
    config = json.loads((workspace / "config/ai.json").read_text())
    data = json.loads(holdout_path.read_text())
    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Holdout has no cases")
    old_root, old_db = ai.ROOT, ai.DB
    ai.ROOT, ai.DB = workspace, workspace / "index/catalog.sqlite"
    try:
        with sqlite3.connect(ai.DB.as_uri() + "?mode=ro", uri=True) as con:
            source_paths = {row[0]: row[1] for row in con.execute("SELECT path,content_id FROM files")}
        results = []
        for case in cases:
            result = case_result(case, source_paths, config)
            results.append(result)
            print(case["id"], "rewrite=" + str(result["rewrite_valid"]), flush=True)
        guard.check()
        answerable = [r for r in results if not r["expect_refusal"]]
        controls = [r for r in results if r["expect_refusal"]]
        return {
            "schema_version": 1, "recorded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "holdout_sha256": digest(holdout_path), "catalog_sha256": digest(ai.DB),
            "model": config["rag"]["default_model"], "source_text_sent": False,
            "answerable_cases": len(answerable),
            "baseline_support": sum(r["baseline_supported"] for r in answerable),
            "candidate_support": sum(r["supporting"] for r in answerable),
            "rewrite_attempts": sum(r["rewrite_called"] for r in results),
            "valid_rewrites": sum(r["rewrite_valid"] is True for r in results),
            "invalid_rewrites": sum(r["rewrite_valid"] is False for r in results),
            "controls": len(controls),
            "control_rewrite_calls": sum(r["rewrite_called"] for r in controls),
            "results": results,
        }
    finally:
        ai.ROOT, ai.DB = old_root, old_db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--holdout", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    report = run(args.workspace, args.holdout)
    workspace = Path(os.path.abspath(args.workspace))
    runtime = workspace / "runtime"
    if runtime.is_symlink():
        parser.error("Symlinked runtime directory refused")
    runtime.mkdir(exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="m8-retrieval-diagnostic-", dir=runtime))
    report_path = destination / "report.json"
    fd = os.open(report_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(f"Answerable candidate support: {report['candidate_support']}/{report['answerable_cases']}")
    print(f"Rewrite validation: {report['valid_rewrites']} valid, {report['invalid_rewrites']} invalid")
    print("Human review and M8 acceptance are not implied by this diagnostic.")
    print("Private report:", report_path)
    return int(report["invalid_rewrites"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
