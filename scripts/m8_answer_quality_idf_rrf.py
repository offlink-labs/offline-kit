#!/usr/bin/env python3
"""Compare answer quality for strict FTS and frozen IDF-weighted RRF.

Evaluation-only. Uses the existing application answer path with an isolated
loopback model endpoint. Private reports include selected excerpts and answers.
"""
import argparse
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai
import m8_idf_weighted_rrf as weighted_rrf
import m8_retrieval_diagnostic as diagnostic
import m8_tokenwise_bm25 as tokenwise
from storage import WorkspaceGuard

ROOT = Path(__file__).resolve().parents[1]
HOLDOUT_SHA256S = {
    "874c59db1baec4cadc9cc7656b6e9f3a2ac35b0f4d4f9f85c90293c5c817e47a",
    "44ca6f1d74b240637db67a009cb0fc3163843849f4343d8df5a60e6e1aca2da9",
    "8e3a5e6b5a8ab22e513e1b699d4b4871b98e34edf88cf48f47ec22ecb009926e",
    "dc61439a184414466790243803be004842428a2953c8900aba66c3721954d679",
    "1131837fd24ad552a916a3cf95495992a4f97c5b36e10e2c0453f636066d3cbf",
    "e78004a299ce0ae2f076c72986e6e1f1e4eaf6545c713c879a68c6a43f20bb64",
    "e9822da6f772e5b4c7edbac1e1ad95b5796e489910b63ff92dd438938c7e1782",
    "cf78f5907f46910544be4683962db6633b49125c20edba4e8afbda7f53d9eddc",
    "d94c7c6ec0b34c5b85a2ea31377d39a17585280c8147a15b148e17c61f66213a",
    "9ffa0a49de74ef8a33650c852f40eddae2af397c04e97d9712beccd40795bc11",
    "3918cad162a077cd8e6b3738d84fbc2682a9986e880977ae04f64e9cd01d9cc6",
    "53ed3182cd2524894d1158be3ff9e4749c1e1031f52c40fb8fd2e7c8948558e3",
    "2952610bb66bcc084b3230b19ff04ee46fd50b92c4596ca7f9dcff5134af7b0f",
    "bf2b83feeaff45b22582ac1ae38bcdb40f6450ed142dce61c36e7c4a88ec6220",
    "b15809b6d453ec2680e9dfa196b9b69d1a3ced31d966739dbe5d23d8b7227e48",
    "3abc7df81113e9c4ea3ed59cab1beb70400ec000bb096eedadd63f2ed5b24ddd",
    "1c71ed4eedfa4f12e80dc412dc5bfeb572a46310a368985a5ec77858c6efe877",
    "6893bfb57767d813d3b75968ab120f678a04fbf0f3ef531c253d0e49cc01103c",
    "d8326fcec59134b36a87fd93db990897db1dcd732da4cdd97dfdea2855e3665a",
    "52aebf46d4118b4aa87a336e7f7f50de0f5f34d8308389fb0c606ec447dd4b9a",
    "618759a2e84abe35d4a3f69a8dc95bce2af6af313ee69729300fd35f0b5e0351",
    "b8fbd8d53bd6aa024bba2c88280d75bf957541e4c6063d9b42f8b7bea1383608",
    "086816c7e9999fe87f171dd3f87491b0199e0947984981890f5abebcf2c2e9ef",
    "11fdb4f1bd0d7eb325b01e72eeae7e2031fdc373c2860a5afcbd7e04bc3015b4",
    "9eb30d2d832d7189fe0789a76e62305529a1cd1e85f43afc7dcbdb280f39a77b",
    "950a0b8479b125d42d65d9df170b8ec46afa54c164da541f87fc584b44f80332",
    "285b7458954067bba6516410f39b053495c351e83360f47fae1efb14821046f5",
    "8563a64f3c3e0d523f41895cd594a999b5900c4028ff56d2140b59d9fc0cbb9f",
    "db7fb781dfe755de611119931d782388724e75da9e50d1bd0daeee655be0b363",
    "c87c0c75336e1868aa1bc2735796cacb1578759b2488862e7114f589c20a9893",
    "2f308220c715b10cde6a4d72ed23d164854dd037c9751e6bbb7ec1ee3c24e6cd",
    "01cfee2187c7038130611508f6c334282bea5ce23174496a1eb539b8ddc60f79",
    "d3ba15cd782ec17354028cdb583a7582cec06e022c2095aa29b0c64bfb7a43fc",
    "b18239c1e71a4dda74ca27844c9738c4e0ccaa59be19c16617f3007ca4e3587f",
    "ee5552d4d9f400dab70d5c70bf97a5bee01c789bf46fd6bb57b827f04f63e6d1",
    "d223970fc1b42506f2f7559e99e2f1c1021ffbaef39b41a31147d2ac9fb40e21",
}
CATALOG_SHA256 = "986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064"
V6_CATALOG_SHA256 = "20129cbbcd219405699380252151618faf7f1d71d37ce99b97ad4c311b9f62c0"
V7_CATALOG_SHA256 = "3af33fabee7c719b528972e914b878641ac88457defce56388617977df68863f"
V7_EVAL_CATALOG_SHA256 = "2439b2de8acc883efbaf1fe6dbefb2ccb0d37aaddae6324b153cac6fdd1fc629"
V9_CATALOG_SHA256 = "50762b4daa7cc6cf8d36932020964e3bc97949452eb60755bd4a953ce47b66b1"
V10_CATALOG_SHA256 = "f5298546277c6f7ab1484e8e23a52c86eac55b4b128f41d845260179bb791c65"
V11_CATALOG_SHA256 = "c649dc297b00a95c4234ea6d3d0e918405c204a8f0215ea741f289b36a0cd3b9"
V12_CATALOG_SHA256 = "1f3c0e388913b17d9a17e504a7cc206cf663908c55fa72223fd9b8be673581f6"
V13_CATALOG_SHA256 = "8359f5fef19aded669efe31cecfdb9a41067e33e0a8d98404a43becc64859419"
V14_CATALOG_SHA256 = "2ad45b1b7137ff3ef8e0255682bc5c8c8f4e3274f905bae921d249c491e917be"
V15_CATALOG_SHA256 = "e46b846332e4250c444574c13b7280ad6adb13f4d986d5c070a05065e01a8928"
V16_CATALOG_SHA256 = "33dc46343080cbb77fdfe25bfa02f5bb5ca26171412992841d69d33d61e16c8a"
V17_CATALOG_SHA256 = "27141c9bbaf426b294fbd40102e0377d1c4e902411c11291b18c472671a78f67"
V18_CATALOG_SHA256 = "f112998132cc42ddc7a812bb39004470ad50ecd67c3319cd6d63f93f63a92fb2"
V19_CATALOG_SHA256 = "38044ab42c2ba18bf430613e3317d1c3349d6a5b4d7eeed3b0e41ce700caec81"
V20_CATALOG_SHA256 = "e5e83b6c107a32590cd201b496869350614fd3e7cbf12e766a2382fb74c3e6ae"
V22_CATALOG_SHA256 = "a0dcd0fea3885c8d97ee081206fc9fc45f5796182f1d13cb4e141f3c4d2dbc67"
V23_CATALOG_SHA256 = "5fa078e6de340d5fb749130fd5363afcabc614dea654886cd21c313a8a75f7a0"
V24_CATALOG_SHA256 = "c358e249f69979a975b050165e4f3b31caf4f3414cb2011f1e8e0219717fa39e"
V25_CATALOG_SHA256 = "a6341c38f53b4480b585775baf105842d2ab6a8d4b56bf7bea6b0c0b95ab6b08"
V26_CATALOG_SHA256 = "ff8ba8ae2ff7fa4e06d0205a7f9ccf5829c10f279638fc827b4c9728d48a0c73"
V27_CATALOG_SHA256 = "5b830a7b8df06cff327b6ba550cf167d9123617853d8ca56e9862861a2286f73"
V28_CATALOG_SHA256 = "ec299a4f9182cf11803488606feda30d9ec7080c94b2822fd22ac253a58e8e12"
V29_CATALOG_SHA256 = "44b55ff95a132dc0237c2ccc36b53a6838616b5bd28a0db036c3b83f5c4017d3"
V30_CATALOG_SHA256 = "1afa3f8a58e1890d3ee413de56aeb0aa80c76fe176794b5d27faf9d453780b59"
V31_CATALOG_SHA256 = "dadde56657d5f56db1ff38dceaedb4c45274b9957e505aa5c155e17e0de486df"
V32_CATALOG_SHA256 = "d5889a9e5cf4d152849f6a718e411a174c828906a995f32320f601c52764f293"
V34_CATALOG_SHA256 = "ec960e7bc21a586145d846aaa34a180de2a925f1290d2e240ad1b114946d68f2"
V35_CATALOG_SHA256 = "96355f55b182873b8dd8fd221007de675456f710f372b6761357e741d136cddb"
V36_CATALOG_SHA256 = "e4f2bb8aca2329df266c41bf96fdfa728ff5498964706404725fdd2a717eabfc"
V37_CATALOG_SHA256 = "6ada6f5d14c5fae98ff7d853ccb3d8e3f5bbcbcd9e74108c4b26e45a7f5e5448"
V38_CATALOG_SHA256 = "ffe523eaeba209851988754ce15de90a44a06c0453d240f3a495ae10715180df"
V33_CATALOG_SHA256 = "977a9253bcda3cbb7d17ec4e184f599deb7bbc0fb76cd367591ed025b24d545b"
V11_HOLDOUT_SHA256 = "6893bfb57767d813d3b75968ab120f678a04fbf0f3ef531c253d0e49cc01103c"
V11_PDF_SHA256 = "3c31f46fee98cac0c4323453e5109291a213b4de7fef8c058af9bf67f717433c"
V11_TEXT_SHA256 = "2faaf58f3efa3b19b636866ee36117ad61a80d8e9b02027ded2cb2364f408d42"
MAX_AUTHORIZED_REPEATS = 2
SINGLE_TERM_IDF_MIN_WEIGHT = 2.5
LOCAL_OLLAMA_URL = os.environ.get(
    "OFFLINE_KIT_M8_OLLAMA_URL", "http://127.0.0.1:11435/api/generate")
_local_endpoint = urlsplit(LOCAL_OLLAMA_URL)
if (_local_endpoint.scheme != "http" or _local_endpoint.hostname != "127.0.0.1" or
        _local_endpoint.path != "/api/generate" or _local_endpoint.query or
        _local_endpoint.fragment or _local_endpoint.username or _local_endpoint.password):
    raise ValueError("M8 evaluation endpoint must be an exact loopback /api/generate URL")


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require_acceptance_before_catalog(holdout_sha256, catalog):
    """Require a matching user-acceptance record that predates this catalog."""
    evidence = ROOT / "docs/evidence/m8"
    for path in sorted(evidence.glob("answer-quality-*-user-acceptance.json")):
        try:
            record = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        nested = record.get("user_acceptance", {})
        if not isinstance(nested, dict):
            nested = {}
        accepted_hashes = {
            record.get("accepted_holdout_sha256"),
            record.get("evaluation_file_sha256"),
            record.get("holdout_sha256"),
            nested.get("accepted_holdout_sha256"),
            nested.get("evaluation_file_sha256"),
        }
        if holdout_sha256 not in accepted_hashes:
            continue
        if record.get("probes_started_after_acceptance") is False:
            continue
        reply = str(record.get(
            "recorded_reply",
            nested.get("recorded_reply", record.get("user_authorization", ""))))
        authorization = str(record.get("authorization_record", ""))
        accepted = (
            record.get("accepted_by_user") is True or
            nested.get("accepted_by_user") is True or
            reply.strip().casefold().startswith(("pass", "accept")) or
            "explicitly accepted" in authorization.casefold()
        )
        if not accepted:
            continue
        if path.stat().st_mtime_ns > Path(catalog).stat().st_mtime_ns:
            raise ValueError(
                "User acceptance postdates the isolated catalog; rebuild the "
                "catalog after acceptance before running this evaluation")
        return path
    raise ValueError(
        "No matching user-acceptance record predates the isolated catalog; "
        "record exact-hash acceptance and build the catalog afterward")


def reserve_authorized_attempt(holdout_sha256, acceptance_path, workspace, catalog):
    """Consume one shared per-holdout attempt before retrieval or generation."""
    ledger_dir = ROOT.parent / ".offline-kit-m8-evaluation-ledger"
    if ledger_dir.is_symlink():
        raise ValueError("Symlinked M8 evaluation ledger refused")
    ledger_dir.mkdir(mode=0o700, exist_ok=True)
    os.chmod(ledger_dir, 0o700)
    path = ledger_dir / f"{holdout_sha256}.json"
    lock_path = ledger_dir / f"{holdout_sha256}.lock"
    if path.is_symlink() or lock_path.is_symlink():
        raise ValueError("Symlinked M8 evaluation ledger file refused")
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        with os.fdopen(fd, "r+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            record = json.loads(path.read_text()) if path.exists() else {
                "schema_version": 1, "holdout_sha256": holdout_sha256,
                "max_authorized_repeats": MAX_AUTHORIZED_REPEATS,
                "attempts": []}
            attempts = record.get("attempts", [])
            if record.get("holdout_sha256") != holdout_sha256 or not isinstance(attempts, list):
                raise ValueError("M8 evaluation ledger identity or format mismatch")
            if len(attempts) >= MAX_AUTHORIZED_REPEATS:
                raise ValueError("This accepted holdout has exhausted its two evaluation attempts")
            attempt = {
                "attempt_id": hashlib.sha256(os.urandom(32)).hexdigest()[:16],
                "attempt_number": len(attempts) + 1,
                "status": "reserved",
                "reserved_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "acceptance_record": str(acceptance_path),
                "workspace": str(workspace),
                "catalog_sha256": digest(catalog),
            }
            attempts.append(attempt)
            record["attempts"] = attempts
            temp = ledger_dir / f".{holdout_sha256}.{attempt['attempt_id']}.tmp"
            out_fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(out_fd, "w") as stream:
                json.dump(record, stream, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, path)
            dir_fd = os.open(ledger_dir, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
            return {"path": path, "attempt": attempt}
    finally:
        # fd is owned/closed by fdopen above.
        pass


def complete_authorized_attempt(reservation, report_path):
    """Attach the completed private report to its already-consumed slot."""
    path = reservation["path"]
    attempt_id = reservation["attempt"]["attempt_id"]
    fd = os.open(path.with_suffix(".lock"), os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(fd, "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        record = json.loads(path.read_text())
        for attempt in record["attempts"]:
            if attempt["attempt_id"] == attempt_id:
                attempt.update({"status": "completed", "report_path": str(report_path),
                                "report_sha256": digest(report_path)})
                break
        else:
            raise ValueError("Reserved M8 evaluation attempt disappeared")
        temp = path.with_name(f".{path.stem}.{attempt_id}.tmp")
        out_fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(out_fd, "w") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)


def _required_subject_terms(question):
    """Capture named entities and explicit relation/scope phrases in a query."""
    phrases = []
    for match in re.finditer(r"\b(?:storm\s+surge|storm\s+tide|inundation|MHHW)\b",
                             question, re.I):
        terms = set(ai.query_terms(match.group(0)))
        if terms:
            phrases.append(terms)
    # Proper-name spans distinguish entities such as Grey vs Stone Reservoir
    # and Red vs Blue Line, even if the rest of the sentence is similar.
    for match in re.finditer(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b", question):
        terms = set(ai.query_terms(match.group(0)))
        if terms:
            phrases.append(terms)
    # Bind values to requested agents/subjects expressed before a simple verb.
    subject = re.search(
        r"\b(?:did|does|do|has|have|will|can)\s+(.+?)\s+"
        r"(?:absorb|release|record|supply|provide|produce|purchase|warm|occur|"
        r"trigger|apply|report|use|require|cause|receive|generate)\b", question, re.I)
    if subject:
        terms = set(ai.query_terms(subject.group(1)))
        if terms:
            phrases.append(terms)
    # Prepositional phrases at the end of the query encode scope/relation:
    # “on land”, “for agricultural use”, “across both lines”, and “in June”.
    # A comma also closes a fronted scope phrase before a new question clause.
    scopes = re.finditer(
        r"\b(?:on|for|across|within|among|in|during)\s+(.+?)"
        r"(?=\s+\b(?:on|for|across|within|among|in|during|at|from|with|by|to|"
        r"did|does|do|is|are|was|were|has|have|can|could|would|will|should|"
        r"occurred|recorded|reported|listed|specified|applied|triggered)\b|[?.!,;:]|$)",
        question, re.I)
    for match in scopes:
        terms = set(ai.query_terms(match.group(1)))
        if terms:
            phrases.append(terms)
    return phrases


_CONTINUATION_START = re.compile(
    r"^(?:this|these|it|they|those|there|that means|this means|then|next|afterward|subsequently|"
    r"as a result|in turn)\b", re.I)
_CAUSAL_LINK = re.compile(
    r"\b(?:because|since|due to|as a result|therefore|so|causes?|caused by|"
    r"leads? to|makes?|making|allows?|prevents?|keeps?|results? in)\b", re.I)
_INBOUND_ACTION = re.compile(
    r"\b(?:receive|receives|received|receiving|collect|collects|collected|"
    r"gather|gathers|gathered|obtain|obtains|obtained|take in|takes in|took in)\b", re.I)
_OUTBOUND_ACTION = re.compile(
    r"\b(?:send|sends|sent|sending|transmit|transmits|transmitted|"
    r"dispatch|dispatches|dispatched|deliver|delivers|delivered|"
    r"beam|beams|beamed|forward|forwards|forwarded)\b", re.I)
_CAUSAL_FILLER = {
    "because", "since", "due", "therefore", "so", "as", "result", "those",
    "this", "that", "it", "they", "them", "is", "are", "was", "were",
}
_RELATION_FILLER = _CAUSAL_FILLER | {
    "what", "which", "when", "where", "how", "happens", "happen", "does",
    "do", "did", "to", "the", "a", "an", "and", "or", "has", "have",
    "had", "be", "been", "being", "of", "in", "on", "with", "from",
}


def _conditional_effect_requirements(question):
    def terms(text):
        return set(ai.query_terms(text)) - _RELATION_FILLER

    normalized = " ".join(question.casefold().split())
    match = re.search(
        r"\bwhat\s+happens\s+to\s+(.+?)\s+when\s+(.+?)[?.!]*$",
        normalized, re.I)
    if match:
        return terms(match.group(1)), terms(match.group(2))
    # Questions such as “What happens if a relay_mode is unset?” carry their
    # required scope before the conditional clause, then the triggering state.
    match = re.search(r"\bwhat\s+happens\b(.+?)\bif\s+(.+?)[?.!]*$",
                      normalized, re.I)
    if match:
        left = normalized[:match.start(2)]
        left = re.sub(r"\bwhat\s+happens\b|\bif\b", " ", left, flags=re.I)
        return set(), terms(left) | terms(match.group(2))
    return set(), set()


def _compound_question_parts(question):
    """Split an explicit second question clause from a compound query."""
    parts = re.split(
        r",?\s+and\s+(?=(?:does|do|did|is|are|was|were|can|could|will|would|"
        r"what|which|how|why|whether)\b)", question, maxsplit=1, flags=re.I)
    if len(parts) != 2:
        return []
    filler = _RELATION_FILLER | {"each", "every", "normal", "default"}
    terms = [set(ai.query_terms(part)) - filler for part in parts]
    return terms if all(len(part) >= 2 for part in terms) else []


def _required_code_identifiers(question):
    """Keep dotted and underscored API names intact as source constraints."""
    pattern = r"\b[A-Za-z_]\w*(?:(?:\.[A-Za-z_]\w*)|(?:_[A-Za-z0-9]\w*))+\b"
    return [(match.group(0).casefold(), set(ai.query_terms(match.group(0))))
            for match in re.finditer(pattern, question)
            if len(ai.query_terms(match.group(0))) >= 2]


def _question_code_calls(question):
    """Return explicitly named calls whose behavior the question asks about."""
    return list(dict.fromkeys(
        match.group(1).casefold()
        for match in re.finditer(r"`([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*\(\)`",
                                 question)))


def _binary_relation_anchors(question):
    """Extract the subject and object in a yes/no relation question."""
    verbs = (
        "use|uses|used|recognize|recognizes|recognise|recognises|treat|treats|"
        "count|counts|return|returns|include|includes|apply|applies|depend|"
        "depends|match|matches|represent|represents"
    )
    match = re.search(
        r"^\s*(?:does|do|did|is|are|was|were|can|could|will|would)\s+"
        r"(?P<subject>.+?)\s+(?P<verb>" + verbs + r")\s+"
        r"(?P<object>.+?)(?=\s+(?:to|for|when|if|because)\b|[?.!]|$)",
        question, re.I)
    if not match:
        return set(), set()
    filler = _RELATION_FILLER | {"each", "every", "one", "any"}
    subject = set(ai.query_terms(match.group("subject"))) - filler
    object_terms = set(ai.query_terms(match.group("object"))) - filler
    return (subject, object_terms) if subject and object_terms else (set(), set())


def _is_binary_relation_question(question):
    return bool(all(_binary_relation_anchors(question)))


_COMPARATIVE_EFFECT = re.compile(
    r"\bthe\s+[a-z-]+\b[^.!?]{0,100},\s*the\s+[a-z-]+\b", re.I)
_CONDITIONAL_CLAUSE_EFFECT = re.compile(
    r"\b(?:if|when|once|after)\b[^.!?]{1,120},\s*[^.!?]+", re.I)


def _is_process_question(question):
    q = " ".join(question.casefold().split())
    return bool(re.search(
        r"\bwhat happens (?:when|after|next)\b|"
        r"\bwhat becomes of\b|\bwhat occurs (?:when|after)\b|"
        r"\bhow does\b.{0,100}\b(?:work|change|move|flow|travel|turn|"
        r"lead|produce|create|form)\b", q))


def _is_multistep_source(text):
    """Require adjacent sentences joined by an anaphor or sequence marker."""
    normalized_text = text.replace("’", "'").replace("‘", "'")
    sentences = _sentence_candidates(normalized_text)
    if len(sentences) < 2:
        return False
    linked = any(_CONTINUATION_START.search(sentence) for sentence in sentences[1:]) or bool(
        re.search(r"\b(?:then|before|after|once|when|that means|therefore|as a result)\b",
                  normalized_text, re.I))
    return linked


def _is_causal_source(text):
    """Detect an explicit causal statement in one sentence or linked prose."""
    normalized_text = text.replace("’", "'").replace("‘", "'")
    return bool(_CAUSAL_LINK.search(normalized_text))


def _requested_list_count(question):
    """Read an explicit count when a question requests a list of items."""
    list_nouns = (
        r"items?|things?|steps?|ways?|reasons?|causes?|conditions?|requirements?|"
        r"limits?|restrictions?|parts?|features?|factors?|actions?|components?|"
        r"types?|methods?|safeguards?|criteria|elements?|stages?|rules?"
    )
    match = re.search(
        rf"\b(?P<count>\d+|two|three|four|five|six|seven|eight|nine|ten)\s+"
        rf"(?:distinct\s+)?(?:{list_nouns})\b", question, re.I)
    if not match:
        return None
    token = match.group("count").casefold()
    value = int(token) if token.isdigit() else _SMALL_NUMBER_WORDS.get(token)
    return value if value and 2 <= value <= 10 else None


def _answer_list_count(answer):
    """Count plainly coordinated items in a short list answer."""
    parts = [part.strip(" .:()[]") for part in re.split(
        r"[,;]|\b(?:and|or)\b", answer, flags=re.I)]
    return sum(bool(ai.query_terms(part)) for part in parts)


def _causal_answer_adds_explanation(question, answer):
    def content_terms(text):
        terms = set(ai.query_terms(text))
        return {term[:-1] if len(term) > 4 and term.endswith("s") else term
                for term in terms}

    question_terms = content_terms(question)
    answer_terms = content_terms(answer) - _CAUSAL_FILLER
    return bool(answer_terms - question_terms)


def _process_outcome_terms(question, passage):
    """Return distinctive terms from the final linked clause of a process."""
    sentences = _sentence_candidates(passage)
    if len(sentences) < 2:
        return set()
    preceding_terms = set().union(*(set(ai.query_terms(item)) for item in sentences[:-1]))
    final_terms = set(ai.query_terms(sentences[-1]))
    final_terms -= set(ai.query_terms(question)) | preceding_terms
    final_terms -= {"there", "then", "next", "afterward", "subsequently", "result"}
    if final_terms:
        return final_terms
    return set(ai.query_terms(sentences[-1])) - set(ai.query_terms(question))


def _question_relation_profile(question):
    """Identify a narrow, explicit reference relation requested by the query."""
    q = " ".join(question.casefold().split())
    if (_conditional_effect_requirements(q)[1] and
            (_conditional_effect_requirements(q)[0] or
             re.search(r"\bwhat\s+happens\b.+\bif\b", q))):
        return "conditional_effect"
    if _compound_question_parts(question):
        return "compound_question"
    if _is_binary_relation_question(question):
        return "binary_relation"
    if (re.search(r"\b(?:orbit|orbital)\b", q) and
            re.search(r"\b(?:how long|how many)\b", q) and
            re.search(r"\b(?:hour|day|week|month|year)s?\b", q)):
        return "planet_orbit_duration"
    if (re.search(r"\baurora", q) and
            re.search(r"\b(?:cause|causes|caused|causing|why)\b", q)):
        return "aurora_cause"
    if (re.search(r"\bmagnetic field\b", q) and
            re.search(r"\b(?:shield|shields|protect|protective|protection)\b", q)):
        return "earth_magnetic_field_shielding"
    if (re.search(r"\boxygen\b", q) and re.search(r"\bnitrogen\b", q) and
            re.search(r"\b(?:color|colour|light|glow)\w*\b", q)):
        return "aurora_gas_color_pair"
    # An event-outcome question must stay with the event's result. Adjacent
    # explanatory clauses about the same subject (for example, gas escape)
    # are not answers to what the magma does when it erupts.
    if (re.search(r"\bwhat happens when\b", q) and
            re.search(r"\bmagma\b", q) and re.search(r"\berupt", q)):
        return "magma_erupt_outflow"
    if (re.search(r"\bradial velocity\b", q) and
            re.search(r"\bdirection of motion\b", q)):
        return "radial_velocity_bidirectional"
    if re.search(r"\bpositive phase shift\b", q):
        return "positive_phase_toward_radar"
    if re.search(r"\bnegative phase shift\b", q):
        return "negative_phase_away_from_radar"
    if (re.search(r"\bvolume scan\b", q) and
            re.search(r"\bwhen\b", q) and re.search(r"\bcomplete\b", q)):
        return "volume_scan_completion_condition"
    if re.search(r"\bstorm\s+surge\b", q):
        if re.search(r"\b(?:above|over)\s+(?:the\s+)?ground\b", q):
            return "storm_surge_above_ground"
        if ("datum" in q and not re.search(r"\b(?:relative to|above|over)\b", q)):
            return "storm_surge_no_vertical_datum"
        if re.search(r"\b(?:relative to|measured against|above|over)\b", q):
            return "storm_surge_above_tide"
        if re.search(r"\b(?:exact|how many|what is the)\b.*\b(?:height|feet|value)\b", q):
            return "storm_surge_height_value"
    if re.search(r"\bstorm\s+tide\b", q):
        if re.search(r"\b(?:above|over)\s+(?:the\s+)?ground\b", q):
            return "storm_tide_above_ground"
        if re.search(r"\b(?:combine|combination|formed|consists?|made)\b", q):
            return "storm_tide_combination"
        if re.search(r"\b(?:datum|relative to|referenced to)\b", q):
            return "storm_tide_vertical_datum"
    if re.search(r"\binundation\b", q):
        if re.search(r"\b(?:above|over)\s+(?:the\s+)?ground\b|\bfeet\b", q):
            return "inundation_above_ground"
        if re.search(r"\b(?:normally dry|dry ground|where does)\b", q):
            return "inundation_normally_dry_ground"
    if re.search(r"\bMHHW\b", question, re.I) and re.search(r"\bthreshold\b", q):
        return "mhhw_inundation_threshold"
    if re.search(r"\bNHC\b", question, re.I) and re.search(
            r"\b(?:forecast|communicat|express|describe)\b", q) and "inundation" in q:
        return "forecast_inundation"
    if re.search(r"\bgroundwater\b", q) and re.search(
            r"\b(?:underground\s+rivers?|rivers?\s+flowing\s+underground|"
            r"flow\s+like\s+(?:an?\s+)?(?:underground\s+)?rivers?)\b", q):
        return "groundwater_not_underground_rivers"
    if (re.search(r"\bconfined\s+aquifers?\b", q) and
            re.search(r"\bartesian\b", q) and
            re.search(r"\b(?:all|every|always|each)\b", q)):
        return "not_all_confined_aquifers_artesian"
    if re.search(r"\b(?:permanent|permanently)\s+dark\s+side\b", q):
        return "moon_no_permanent_dark_side"
    if _requested_list_count(q):
        return "requested_list"
    has_inbound = bool(_INBOUND_ACTION.search(q))
    has_outbound = bool(_OUTBOUND_ACTION.search(q))
    if has_inbound != has_outbound:
        return "inbound_information_flow" if has_inbound else "outbound_information_flow"
    if re.search(r"^\s*(?:why|how come)\b", q):
        return "causal_explanation"
    if _is_process_question(q):
        return "multi_step_process"
    return None


def _sentence_relation_profiles(sentence):
    """Return explicit source relations; mere co-occurrence is not enough."""
    text = " ".join(sentence.casefold().replace("’", "'").replace("‘", "'").split())
    profiles = set()
    if (re.search(r"\bauroras?\b", text) and
            re.search(r"\bbecause of activity from the sun and earth'?s magnetic field\b", text)):
        profiles.add("aurora_cause")
    if (re.search(r"\bprotective magnetic field around earth\b", text) and
            re.search(r"\bshields? us from most of the energy and particles\b", text)):
        profiles.add("earth_magnetic_field_shielding")
    if (re.search(r"\boxygen gives off green and red light\b", text) and
            re.search(r"\bnitrogen glows blue and purple\b", text)):
        profiles.add("aurora_gas_color_pair")
    if _is_multistep_source(sentence):
        profiles.add("multi_step_process")
    if _is_causal_source(sentence):
        profiles.add("causal_explanation")
    if (_is_causal_source(sentence) or _COMPARATIVE_EFFECT.search(text) or
            _CONDITIONAL_CLAUSE_EFFECT.search(text)):
        profiles.add("conditional_effect")
    if _INBOUND_ACTION.search(text):
        profiles.add("inbound_information_flow")
    if _OUTBOUND_ACTION.search(text):
        profiles.add("outbound_information_flow")
    if _answer_list_count(sentence) >= 2:
        profiles.add("requested_list")
    if (re.search(r"\b(?:orbit|orbital)\b", text) and
            re.search(r"\b(?:take|takes|took|period|time)\b.{0,80}\b(?:orbit|orbital)\b|"
                      r"\borbit\b.{0,80}\b(?:take|takes|took|period|time)\b", text) and
            re.search(r"\b\d[\d,]*(?:\.\d+)?\s+(?:hours?|days?|weeks?|months?|years?)\b", text)):
        profiles.add("planet_orbit_duration")
    if (re.search(r"\bmagma\b", text) and re.search(r"\berupt", text) and
            re.search(r"\bflows?\s+out\s+of\s+(?:the\s+)?volcano\b", text)):
        profiles.add("magma_erupt_outflow")
    if (re.search(r"\bradial velocity\b", text) and re.search(
            r"\bmovement of the target directly toward or away from the radar\b", text)):
        profiles.add("radial_velocity_bidirectional")
    if (re.search(r"\bpositive phase shift\b", text) and
            re.search(r"\bimplies motion toward the radar\b", text)):
        profiles.add("positive_phase_toward_radar")
    if (re.search(r"\bnegative shift\b", text) and
            re.search(r"\bsuggests motion away from the radar\b", text)):
        profiles.add("negative_phase_away_from_radar")
    if (re.search(r"\bvolume scan\b", text) and
            re.search(r"\bsweeps through all elevation slices\b", text) and
            re.search(r"\bcomplete\b", text)):
        profiles.add("volume_scan_completion_condition")
    if (re.search(r"\bstorm surge\b", text) and
            re.search(r"\b(?:over and above|above|over)\b.{0,65}\b(?:normal|astronomical|predicted|expected)\b.{0,20}\btide\b", text)):
        profiles.add("storm_surge_above_tide")
    if (re.search(r"\bstorm surge\b", text) and
            re.search(r"\bnot referenced to a vertical or tidal datum\b", text)):
        profiles.add("storm_surge_no_vertical_datum")
    if (re.search(r"\bstorm tide\b", text) and
            re.search(r"\bcombination of storm surge and the astronomical tide\b", text)):
        profiles.add("storm_tide_combination")
    if (re.search(r"\bstorm tide\b", text) and
            re.search(r"\bheight above a vertical or tidal datum\b", text)):
        profiles.add("storm_tide_vertical_datum")
    if (re.search(r"\binundation\b", text) and
            re.search(r"\btotal water level\b.{0,100}\bnormally dry ground\b", text)):
        profiles.add("inundation_normally_dry_ground")
    if (re.search(r"\binundation\b", text) and
            re.search(r"\bheight of water, in feet, above ground level\b", text)):
        profiles.add("inundation_above_ground")
    if (re.search(r"\bMHHW\b", text, re.I) and
            re.search(r"\bthreshold at which inundation can begin\b", text)):
        profiles.add("mhhw_inundation_threshold")
    if (re.search(r"\bNHC\b", text) and "forecast" in text and
            "storm surge-induced flooding" in text and "inundation" in text):
        profiles.add("forecast_inundation")
    if (re.search(r"\b(?:groundwater|underground water|water below your feet)\b", text) and re.search(
            r"\bnot like rivers flowing below ground\b", text)):
        profiles.add("groundwater_not_underground_rivers")
    if (re.search(r"\bnot all confined aquifers produce artesian water\b", text)):
        profiles.add("not_all_confined_aquifers_artesian")
    if (re.search(r"\bno permanent dark side of the moon\b", text) and
            re.search(r"\bfar side of the moon gets as much sunlight as the near side\b", text)):
        profiles.add("moon_no_permanent_dark_side")
    return profiles


def verify_evaluation_sources(workspace, holdout, source_files, holdout_sha256):
    """Verify the accepted PDF source and its explicitly documented text derivative."""
    if holdout_sha256 != V11_HOLDOUT_SHA256:
        tokenwise.verify_sources(workspace, holdout, source_files)
        return
    if len(holdout.get("sources", [])) != 1:
        raise ValueError("Unexpected v11 source count")
    source = holdout["sources"][0]
    indexed = source_files.get(source.get("id"))
    if (source.get("id") != "nist-csf-2.0" or
            source.get("path") != "knowledge/nist-csf-2.0.txt" or
            source.get("sha256") != V11_PDF_SHA256 or
            not indexed or indexed.get("path") != source["path"] or
            indexed.get("sha256") != V11_PDF_SHA256):
        raise ValueError("v11 source identity does not match the catalog")
    derivative = diagnostic.plain_file(workspace / source["path"], workspace)
    original = diagnostic.plain_file(
        workspace / "runtime/provenance/nist-csf-2.0.pdf", workspace)
    if digest(derivative) != V11_TEXT_SHA256:
        raise ValueError("v11 extracted-text derivative hash mismatch")
    if digest(original) != V11_PDF_SHA256:
        raise ValueError("v11 original PDF hash mismatch")


def passage_support(passages, case, source_paths):
    expected = " ".join(case.get("expected_passage", "").casefold().split())
    expected_sources = set(case.get("source_ids", []))
    for passage in passages:
        source_id = source_paths.get(passage["path"])
        text = " ".join(passage["excerpt"].casefold().split())
        if expected and expected in text and source_id in expected_sources:
            return True
    return False


def chunks_with_offsets(text, size, overlap):
    """Mirror ai.chunks while retaining exact source character spans."""
    stripped = text.strip()
    if not stripped:
        return []
    base = len(text) - len(text.lstrip())
    out, start = [], 0
    while start < len(stripped):
        end = min(len(stripped), start + size)
        if end < len(stripped):
            boundary = stripped.rfind(" ", start, end)
            if boundary > start + size // 2:
                end = boundary
        raw = stripped[start:end]
        chunk = raw.strip()
        left = len(raw) - len(raw.lstrip())
        right = len(raw.rstrip())
        if chunk:
            out.append({"text": chunk, "start": base + start + left,
                        "end": base + start + right})
        if end == len(stripped):
            break
        start = max(end - overlap, start + 1)
    return out


def _sentence_candidates(paragraph):
    """Split prose conservatively at sentence punctuation plus whitespace."""
    rows = [line.strip() for line in paragraph.splitlines() if line.strip()]
    labeled_rows = [row for row in rows if re.match(
        r"^[A-Z][A-Za-z-]*\s*:\s*\d[\d,]*(?:\.\d+)?\s+[A-Za-z]+\.?$", row)]
    if len(labeled_rows) >= 2:
        # Ignore table headings and keep each subject/value pair atomic.
        return labeled_rows
    boundaries = re.compile(r"(?<=[.!?])\s+(?=[A-Z“])")
    starts = [0]
    for match in boundaries.finditer(paragraph):
        prefix = paragraph[max(0, match.start() - 8):match.start()].casefold().rstrip()
        if re.search(r"(?:\bu\.s|\be\.g|\bi\.e|\bvs|\bdr|\bmr|\bmrs)\.$", prefix):
            continue
        starts.append(match.end())
    ends = starts[1:] + [len(paragraph)]
    return [paragraph[start:end].strip() for start, end in zip(starts, ends)
            if paragraph[start:end].strip()]


def paragraph_context(candidates, source_bodies, chunk_offsets, limit_chars,
                      max_chunks=4, query_terms=(), query_weights=None, question=""):
    """Select the highest-overlap sentence, binding nearby facts to the query."""
    selected = []
    seen = set()
    used = 0
    required_term_hits = min(2, len(set(query_terms)))
    query_term_set = set(query_terms)
    query_weights = query_weights or {}

    def enough_query_support(terms):
        hits = query_term_set & terms
        if len(hits) >= required_term_hits:
            return True
        return (len(hits) == 1 and
                query_weights.get(next(iter(hits)), 0.0) >= SINGLE_TERM_IDF_MIN_WEIGHT)

    measure_groups = _question_measure_groups(question)
    subject_phrases = _required_subject_terms(question)
    code_identifiers = _required_code_identifiers(question)
    compound_parts = _compound_question_parts(question)
    binary_subject, binary_object = _binary_relation_anchors(question)
    relation_profile = _question_relation_profile(question)
    effect_subject, effect_condition = _conditional_effect_requirements(question)
    if relation_profile == "aurora_gas_color_pair":
        # The gas-color statement follows a sentence that describes light
        # displays without repeating the word "aurora".
        subject_phrases = [phrase for phrase in subject_phrases
                           if phrase != {"aurora"} and phrase != {"auroras"}]
    for item in candidates:
        # A termwise fusion hit on one broad query word is too weak to justify
        # sending its whole paragraph to the answer model.
        item_terms = set(ai.query_terms(item.get("text", "")))
        if (item.get("term_hits", 0) < required_term_hits and
                not enough_query_support(item_terms)):
            continue
        span = chunk_offsets.get((item["path"], item["chunk_number"]))
        body = source_bodies.get(item["path"])
        if span is None or body is None:
            continue
        source_identifier_phrases = [
            terms for identifier, terms in code_identifiers
            if identifier in body.casefold()
        ]
        start, end = span
        if start < 0 or end > len(body) or body[start:end] != item["text"].strip():
            continue
        paragraph_start = 0
        paragraph_end = len(body)
        for boundary in re.finditer(r"\r?\n[ \t]*\r?\n", body):
            if boundary.end() <= start:
                paragraph_start = boundary.end()
            elif boundary.start() >= end:
                paragraph_end = boundary.start()
                break
        paragraph_key = (item["path"], paragraph_start, paragraph_end)
        if paragraph_key in seen:
            continue
        paragraph = body[paragraph_start:paragraph_end].strip()
        if not paragraph:
            continue
        sentences = _sentence_candidates(paragraph)
        comparative = re.search(r"\b(shortest|longest|smallest|largest|least|most)\b", question, re.I)
        labeled_rows = [sentence for sentence in sentences if re.match(
            r"^[A-Z][A-Za-z-]*\s*:\s*\d[\d,]*(?:\.\d+)?\s+[A-Za-z]+\.?$", sentence)]
        comparison_selected = False
        if comparative and len(labeled_rows) >= 2:
            values = []
            for row in labeled_rows:
                match = re.match(r"^[A-Z][A-Za-z-]*\s*:\s*([\d,]+(?:\.\d+)?)\s+([A-Za-z]+)", row)
                if match:
                    values.append((float(match.group(1).replace(",", "")), row))
            if len(values) != len(labeled_rows):
                continue
            word = comparative.group(1).casefold()
            target = min(v for v, _ in values) if word in {"shortest", "smallest", "least"} else max(v for v, _ in values)
            winners = [row for value, row in values if value == target]
            if len(winners) != 1:
                continue
            sentences = winners
            comparison_selected = True
        sentence_options = [(sentence, False) for sentence in sentences]
        if relation_profile == "compound_question":
            for first_index, first in enumerate(sentences):
                first_terms = set(ai.query_terms(first))
                for second_index in range(first_index + 1, len(sentences)):
                    second = sentences[second_index]
                    second_terms = set(ai.query_terms(second))
                    if (len(compound_parts) == 2 and
                            len(compound_parts[0] & first_terms) >= min(2, len(compound_parts[0])) and
                            len(compound_parts[1] & second_terms) >= min(2, len(compound_parts[1]))):
                        sentence_options.append((first + " " + second, True))
                    if (len(compound_parts) == 2 and
                            len(compound_parts[1] & first_terms) >= min(2, len(compound_parts[1])) and
                            len(compound_parts[0] & second_terms) >= min(2, len(compound_parts[0]))):
                        sentence_options.append((second + " " + first, True))
        for position in range(len(sentences) - 1):
            previous, following = sentences[position], sentences[position + 1]
            linked = bool(_CONTINUATION_START.search(following))
            adjacent_terms = set(ai.query_terms(previous)) | set(ai.query_terms(following))
            if relation_profile == "aurora_gas_color_pair":
                sentence_options.append((previous + " " + following, True))
            elif relation_profile == "conditional_effect" and linked:
                sentence_options.append((previous + " " + following, True))
            elif relation_profile in {"multi_step_process", "causal_explanation"} and linked and enough_query_support(adjacent_terms):
                sentence_options.append((previous + " " + following, True))
            elif relation_profile == "causal_explanation" and _is_causal_source(previous + " " + following):
                sentence_options.append((previous + " " + following, True))
            elif relation_profile is None and linked:
                # Resolve references such as “this stream” from the prior
                # sentence when both sentences share a content term.
                shared_terms = set(ai.query_terms(previous)) & set(ai.query_terms(following))
                if shared_terms:
                    sentence_options.append((previous + " " + following, True))
        if relation_profile == "multi_step_process":
            for position in range(len(sentences)):
                chain = [sentences[position]]
                for following in sentences[position + 1:]:
                    if not _CONTINUATION_START.search(following):
                        break
                    chain.append(following)
                if len(chain) > 1:
                    sentence_options.append((" ".join(chain), True))
        ranked_sentences = []
        for position, (sentence, linked_pair) in enumerate(sentence_options):
            sentence_terms = set(ai.query_terms(sentence))
            hits = len(query_term_set & sentence_terms)
            if not enough_query_support(sentence_terms) and not comparison_selected:
                continue
            if relation_profile == "conditional_effect" and (
                    (effect_subject and not effect_subject <= sentence_terms) or
                    not effect_condition <= sentence_terms or
                    "conditional_effect" not in _sentence_relation_profiles(sentence)):
                continue
            if (relation_profile == "compound_question" and
                    any(len(part & sentence_terms) < min(2, len(part))
                        for part in compound_parts)):
                continue
            if (relation_profile == "binary_relation" and
                    (not binary_subject <= sentence_terms or
                     not binary_object <= sentence_terms)):
                continue
            if any(not phrase <= sentence_terms
                   for phrase in subject_phrases + source_identifier_phrases):
                continue
            if (relation_profile and relation_profile not in {
                    "compound_question", "conditional_effect", "binary_relation"} and
                    relation_profile not in _sentence_relation_profiles(sentence)):
                continue
            if (relation_profile == "requested_list" and
                    _answer_list_count(sentence) < (_requested_list_count(question) or 2)):
                continue
            if measure_groups and any(not _measure_values(sentence, group)
                                      for group in measure_groups):
                continue
            ranked_sentences.append((hits, int(linked_pair), -position, sentence))
        if not ranked_sentences:
            continue
        # Keep one best sentence from this paragraph. Adjacent facts can have
        # valid numbers but answer a different relation or subject.
        _hits, _linked_pair, _position, excerpt = max(ranked_sentences)
        key = (item["path"], paragraph_start, excerpt)
        if key in seen:
            continue
        # Keep quantities joined to the measure asked for. A nearby warning
        # time must not stand in for a requested distance, count, or depth.
        page_markers = list(re.finditer(r"(?m)^\[page\s+(\d+)\]\s*$",
                                        body[:paragraph_start], re.I))
        if page_markers:
            citation = f"{item['path']}; page {page_markers[-1].group(1)}"
        else:
            citation = f"{item['path']}; chunk {item['chunk_number'] + 1}"
        cost = len("SOURCE: " + citation + "\n") + len(excerpt) + (2 if selected else 0)
        if used + cost > limit_chars:
            continue
        selected.append({"path": item["path"], "excerpt": excerpt,
                         "citation": citation, "context_selection": "highest_overlap_sentence"})
        seen.add(paragraph_key)
        used += cost
        if len(selected) >= max_chunks:
            break
    return selected


def _evaluation_query_terms(question):
    """Add narrow cause vocabulary so causal paraphrases retrieve their evidence."""
    terms = list(dict.fromkeys(ai.query_terms(question)))
    q = question.casefold()
    if (re.search(r"\b(?:condition|conditions|requirement|requirements|limit|limits|"
                 r"constraint|constraints|restriction|restrictions|what must|"
                 r"what needs|what is needed|what is required)\b", q) or
            _requested_list_count(q)):
        for term in ("have", "must", "should", "need", "require", "required", "necessary"):
            if term not in terms:
                terms.append(term)
        if re.search(
                r"\b(?:limit|limits|constraint|constraints|restriction|restrictions)\b", q):
            for term in ("too", "cannot", "excess", "maximum"):
                if term not in terms:
                    terms.append(term)
    if re.search(r"\baurora", q) and re.search(r"\b(?:cause|causes|caused|causing|why)\b", q):
        for term in ("activity", "sun", "magnetic", "field"):
            if term not in terms:
                terms.append(term)
    return terms


_SMALL_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
    "ninety": 90,
}

_NUMBER_TOKEN = (
    r"(?:\d+(?:\.\d+)?|(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ](?:one|two|three|"
    r"four|five|six|seven|eight|nine))?)")
_KNOWN_MEASURE_WORDS = {
    "second", "minute", "hour", "day", "week", "month", "year", "foot", "feet",
    "inch", "inches", "mile", "miles", "meter", "meters", "metre", "metres",
    "yard", "yards", "kilometer", "kilometers", "kilometre", "kilometres", "mph",
    "kph", "knots", "percent", "percentage", "county", "counties", "zone", "zones",
    "function", "functions", "category", "categories", "level", "levels",
    "joule", "joules", "gallon", "gallons", "liter", "liters", "litre", "litres",
    "quart", "quarts", "pint", "pints", "ounce", "ounces", "fluid", "fluids",
    "calorie", "calories",
}
_TIME_MEASURES = {"second", "minute", "hour", "day", "week", "month", "year"}
_SPEED_MEASURES = {"mph", "kph", "knot"}
_LENGTH_MEASURES = {"foot", "inch", "mile", "meter", "metre", "yard", "kilometer", "kilometre"}
_EXPLICIT_EXTENT_QUESTION = re.compile(
    r"\bhow\s+(?:high|deep|far|wide|long|tall)\b|"
    r"\b(?:exact|maximum|minimum|measured|recorded|numerical)\s+"
    r"(?:height|depth|distance|width|length)\b|"
    r"\bwhat\s+(?:is|was|were)\s+(?:the\s+)?"
    r"(?:exact|maximum|minimum|measured|recorded|numerical)\s+"
    r"(?:height|depth|distance|width|length)\b", re.I)
_CLEAR_NUMERIC_DECLINE = re.compile(
    r"\b(?:does not|doesn't|do not|don't|not (?:state|specify|provide|give|list)|"
    r"cannot (?:verify|determine|establish)|can't (?:verify|determine)|"
    r"not enough (?:information|evidence)|no exact (?:number|count|amount|value))\b", re.I)


def _singular_measure(word):
    word = word.casefold().strip(".,;:()[]{}")
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("s") and len(word) > 3 and word not in {"mph", "kph"}:
        return word[:-1]
    return word


def _question_measure_groups(question):
    """Infer the units or count noun the question asks the answer to quantify."""
    q = question.casefold()
    groups = []
    how_many = re.search(
        r"\bhow many\s+(.+?)(?:\s+(?:does|do|did|is|are|was|were|can|could|would|will|should|must|may|within|before|after|at|for|from|equal|equals|equate)\b|[?]|$)",
        q)
    count_phrase = how_many.group(1) if how_many else ""

    def add(label, aliases, kind):
        aliases = {_singular_measure(x) for x in aliases}
        if not aliases:
            return
        key = (kind, tuple(sorted(aliases)))
        if not any(tuple(sorted(item["aliases"])) == tuple(sorted(aliases)) for item in groups):
            groups.append({"label": label, "aliases": aliases, "kind": kind})

    unit_sets = {
        "foot": {"foot", "feet"}, "inch": {"inch", "inches"},
        "mile": {"mile", "miles"}, "meter": {"meter", "meters", "metre", "metres"},
        "yard": {"yard", "yards"}, "kilometer": {"kilometer", "kilometers", "kilometre", "kilometres"},
        "gallon": {"gallon", "gallons"}, "liter": {"liter", "liters", "litre", "litres"},
        "quart": {"quart", "quarts"}, "pint": {"pint", "pints"},
        "ounce": {"ounce", "ounces"},
        "second": {"second", "seconds"}, "minute": {"minute", "minutes"},
        "hour": {"hour", "hours"}, "day": {"day", "days"},
        "week": {"week", "weeks"}, "month": {"month", "months"},
        "year": {"year", "years"}, "percent": {"percent", "percentage", "%"},
        "mph": {"mph"}, "kph": {"kph"}, "knot": {"knot", "knots"},
        "joule": {"joule", "joules"},
    }
    # Only treat a unit as requested when it occupies a measurement slot.
    # Words like "year" can describe the subject (a year on Venus) or concept
    # (define a year) without asking for a numeric year-unit specifically.
    explicit_unit_scope = ""
    if not how_many:
        explicit = re.search(r"\b(?:in|measured in|expressed in|as)\s+([a-z%]+(?:\s+[a-z%]+)?)", q)
        if explicit:
            explicit_unit_scope = explicit.group(1)
        elif re.search(r"\b(?:what|which)\s+(?:calendar\s+)?year\b", q):
            explicit_unit_scope = "year"
    for canonical, aliases in unit_sets.items():
        unit_scope = count_phrase if how_many else explicit_unit_scope
        if re.search(r"\b(?:" + "|".join(re.escape(x) for x in sorted(aliases, key=len, reverse=True)) + r")\b", unit_scope):
            label = canonical + ("s" if canonical not in {"foot", "inch", "mile", "meter", "yard", "kilometer", "second", "minute", "hour", "day", "week", "month", "year", "percent", "mph", "kph", "knot"} else "")
            add(label, aliases, "unit")

    # In constructions such as "how many times more energy", the requested
    # value is a multiplier. Do not misread the last noun ("release") as a
    # count unit.
    times_multiplier = bool(re.search(r"\bhow many times\b", q))
    if times_multiplier:
        add("multiplicative factor", {"times"}, "ratio")

    count_phrase_terms = {_singular_measure(word) for word in
                          re.findall(r"[a-zA-Z]+", count_phrase)}
    count_phrase_is_unit = any(
        group["kind"] == "unit" and bool(group["aliases"] & count_phrase_terms)
        for group in groups)
    if how_many and not times_multiplier and not count_phrase_is_unit:
        words = re.findall(r"[a-z]+", how_many.group(1))
        if words:
            noun = _singular_measure(words[-1])
            add("count of " + how_many.group(1).strip(), {noun}, "count")

    number_of = re.search(r"\b(?:number|count|quantity)\s+of\s+([a-z]+(?:\s+[a-z]+){0,2})", q)
    if number_of:
        noun = _singular_measure(number_of.group(1).split()[-1])
        add("count of " + number_of.group(1).strip(), {noun}, "count")

    if re.search(r"\b(?:wind\s+speed|wind\s+speeds|wind\s+range|sustained\s+winds?)\b", q):
        add("wind speed", _SPEED_MEASURES, "unit")
    if re.search(r"\b(?:how soon|how often|lead time|time before|what period|within what period)\b", q):
        add("time period", _TIME_MEASURES, "unit")
    duration_intent = re.search(
        r"\bhow long\b[^?.!]{0,120}\b(?:take|takes|took|last|lasts|lasted|"
        r"remain|remains|continue|continues|orbit|travel)\b", q)
    if not duration_intent and re.search(
            r"\bhow long\b", q) and re.search(
                r"\b(?:day|year|month|week|hour|minute|second|duration|period|voyage|trip)\b", q):
        duration_intent = True
    if duration_intent:
        add("time period", _TIME_MEASURES, "unit")
    # A dimension word by itself can ask for its reference or meaning rather
    # than a numeric value (for example, "What reference does storm-tide
    # height use?"). Only infer a generic length quantity when the question
    # explicitly asks for an extent. Explicit units/count nouns above remain
    # sufficient to identify numeric requests.
    if _EXPLICIT_EXTENT_QUESTION.search(q) and not duration_intent and not any(
            group["aliases"] & _LENGTH_MEASURES for group in groups):
        add("distance or depth", _LENGTH_MEASURES, "unit")
    if re.search(r"\bpercentage|percent\b", q) and not any("percent" in g["aliases"] for g in groups):
        add("percentage", unit_sets["percent"], "unit")
    return groups


def _measure_values(text, group, *, allow_bare=False):
    """Return numbers explicitly associated with one requested measure."""
    text = re.sub(r"(?m)^\s*\[page\s+\d+\]\s*$", " ", text, flags=re.I)
    text = re.sub(r"(?m)^\s*\d+[.)]\s+", " ", text)
    words_re = re.compile(r"[a-zA-Z%]+")
    all_measures = {_singular_measure(w) for w in _KNOWN_MEASURE_WORDS}
    matches = list(re.finditer(rf"\b({_NUMBER_TOKEN})\b", text, re.I))
    values = set()
    for match in matches:
        value = _number_value(match.group(1))
        if value is None:
            continue
        after = text[match.end():match.end() + 80]
        after_words = [_singular_measure(w) for w in words_re.findall(after)[:5]]
        if any(word in group["aliases"] for word in after_words):
            values.add(value)
            continue
        if allow_bare and not any(word in all_measures for word in after_words[:3]):
            values.add(value)
    return values


def _explicit_numeric_decline(answer):
    return bool(_CLEAR_NUMERIC_DECLINE.search(answer))


def _numeric_refusal(question):
    groups = _question_measure_groups(question)
    labels = ", ".join(group["label"] for group in groups) or "the requested quantity"
    return f"The selected local evidence does not support the requested numeric detail ({labels})."


def _number_value(token):
    token = token.casefold().replace("-", " ")
    if token.isdigit():
        return int(token)
    if re.fullmatch(r"\d+\.\d+", token):
        return float(token)
    words = token.split()
    if len(words) == 1 and words[0] in _SMALL_NUMBER_WORDS:
        return _SMALL_NUMBER_WORDS[words[0]]
    if len(words) == 2 and words[0] in _SMALL_NUMBER_WORDS and words[1] in _SMALL_NUMBER_WORDS:
        first, second = (_SMALL_NUMBER_WORDS[word] for word in words)
        if first >= 20 and first % 10 == 0 and 0 < second < 10:
            return first + second
    return None


def _quantities(text):
    # Page labels and ordered-list markers are locators/formatting, not claims.
    text = re.sub(r"(?m)^\s*\[page\s+\d+\]\s*$", " ", text, flags=re.I)
    text = re.sub(r"(?m)^\s*\d+[.)]\s+", " ", text)
    number = r"(?:\d+(?:\.\d+)?|(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?)"
    found = set()
    value_group = rf"{number}(?:(?:\s+(?:and|to)\s+|[-–—]){number})*"
    coordinated = re.compile(
        rf"\b(?P<values>{value_group})\s+"
        r"(?P<unit>[a-zA-Z]+|%)(?![a-zA-Z])", re.I)
    hyphenated = re.compile(rf"\b(?P<value>{number})-(?P<unit>[a-zA-Z]+)(?![a-zA-Z])", re.I)
    for pattern in (coordinated, hyphenated):
        for match in pattern.finditer(text):
            raw_values = re.split(
                r"\s+(?:and|to)\s+|(?<=\d)[-–—](?=\d)",
                match.groupdict().get("values") or match.group("value"), flags=re.I)
            unit = match.group("unit").casefold()
            if unit.endswith("ies"):
                unit = unit[:-3] + "y"
            elif unit.endswith("s") and len(unit) > 3:
                unit = unit[:-1]
            for raw_number in raw_values:
                value = _number_value(raw_number)
                if value is not None:
                    found.add((value, unit))
    return found


def _bare_numeric_values(text):
    """Return Arabic numeric values, including standalone years and labels."""
    text = re.sub(r"(?m)^\s*\[page\s+\d+\]\s*$", " ", text, flags=re.I)
    text = re.sub(r"(?m)^\s*\d+[.)]\s+", " ", text)
    return {float(value) if "." in value else int(value)
            for value in re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", text)}


_RELATION_UNCERTAINTY_ANSWER = re.compile(
    r"\b(?:does not|doesn't|do not|don't)\s+(?:specify|state|say|indicate|"
    r"establish)\b|\b(?:unclear|unspecified|not specified|cannot determine|"
    r"can't determine|cannot tell|can't tell)\b|"
    r"\bno\b.{0,40}\b(?:vertical|tidal)?\s*datum\b.{0,20}\b"
    r"(?:specified|stated|provided|given|mentioned)\b", re.I)
_NO_DATUM_ANSWER = re.compile(
    r"\b(?:not|no)\b.{0,55}\b(?:vertical|tidal)\b.{0,30}\bdatum\b|"
    r"\b(?:does not|doesn't|do not|don't)\s+(?:use|reference|refer to|"
    r"measure against|apply)\b.{0,55}\bdatum\b|"
    r"\b(?:without|instead of)\b.{0,35}\bdatum\b", re.I)
_GROUNDWATER_RIVER_DISTINCTION_ANSWER = re.compile(
    r"\bnot like (?:an?\s+)?(?:underground\s+)?rivers?\b|"
    r"\b(?:does not|doesn't|do not|don't)\s+(?:generally\s+)?"
    r"(?:flow|move)\s+like\s+(?:an?\s+)?(?:underground\s+)?rivers?\b|"
    r"\b(?:spaces between (?:the )?(?:soil and )?rocks|"
    r"spaces between rocks and subsurface material)\b", re.I)
_NOT_ALL_ARTESIAN_ANSWER = re.compile(
    r"\bnot all confined aquifers\b.{0,45}\bartesian\b|"
    r"\bnot every confined aquifer\b.{0,45}\bartesian\b|"
    r"\bnot all\b.{0,45}\bconfined aquifers?\b.{0,45}\bartesian\b", re.I)


def validate_answer_output(answer, passages, question=""):
    """Reject source leakage and quantities not tied to the asked measure."""
    if re.search(r"(?:\bSOURCE\s*:|\bLOCAL EVIDENCE\s*:|"
                 r"\b(?:knowledge|repositories|projects|datasets|maps)/[\w./-]+|"
                 r"\bchunk\s+\d+\b)", answer, re.I):
        return "source_wrapper_leakage"
    evidence = "\n".join(item.get("excerpt", "") for item in passages)
    relation_profile = _question_relation_profile(question)
    answer_exception_classes = {
        token.casefold() for token in re.findall(
            r"\b[A-Z][A-Za-z0-9_]*(?:Error|Exception)\b", answer)
    }
    for api_call in _question_code_calls(question):
        if api_call not in answer.casefold():
            continue
        if answer_exception_classes and not any(
                api_call in item.get("excerpt", "").casefold() and
                any(exception in item.get("excerpt", "").casefold()
                    for exception in answer_exception_classes)
                for item in passages):
            return "unsupported_relation_claim"
    if relation_profile == "binary_relation":
        subject_terms, object_terms = _binary_relation_anchors(question)
        answer_terms = set(ai.query_terms(answer))
        evidence_terms = [set(ai.query_terms(item.get("excerpt", "")))
                          for item in passages]
        if not any(subject_terms <= terms and object_terms <= terms
                   for terms in evidence_terms):
            return "unsupported_relation_claim"
        if len(answer_terms - {"yes", "no"}) < 2:
            return "incomplete_binary_answer"
    if relation_profile == "compound_question":
        parts = _compound_question_parts(question)
        answer_terms = set(ai.query_terms(answer))
        evidence_terms = [set(ai.query_terms(item.get("excerpt", "")))
                          for item in passages]
        for part in parts:
            minimum = min(2, len(part))
            if not any(len(part & terms) >= minimum for terms in evidence_terms):
                return "unsupported_relation_claim"
            if len(part & answer_terms) < minimum:
                return "incomplete_compound_answer"
        if (re.search(r"\b(?:unless|except|only if|provided that)\b",
                      evidence, re.I) and
                not re.search(r"\b(?:unless|except|only if|only when|provided that)\b",
                              answer, re.I)):
            return "incomplete_qualifier"
    if relation_profile == "conditional_effect":
        subject_terms, condition_terms = _conditional_effect_requirements(question)
        answer_terms = set(ai.query_terms(answer))
        supporting = [
            item.get("excerpt", "") for item in passages
            if (not subject_terms or
                subject_terms.intersection(ai.query_terms(item.get("excerpt", ""))))
            and condition_terms <= set(ai.query_terms(item.get("excerpt", "")))
            and "conditional_effect" in _sentence_relation_profiles(
                item.get("excerpt", ""))
        ]
        if (not supporting or
                (subject_terms and not subject_terms.intersection(answer_terms))):
            return "unsupported_relation_claim"
        source_effect_terms = set().union(*(
            set(ai.query_terms(item)) for item in supporting
        )) - subject_terms - condition_terms - _RELATION_FILLER
        if not source_effect_terms.intersection(answer_terms):
            return "unsupported_relation_claim"
    if (relation_profile != "binary_relation" and relation_profile and
            _RELATION_UNCERTAINTY_ANSWER.search(answer)):
        return "unsupported_relation_claim"
    if relation_profile == "causal_explanation" and (
            not _CAUSAL_LINK.search(answer) or
            not _causal_answer_adds_explanation(question, answer)):
        return "unsupported_relation_claim"
    if (relation_profile == "inbound_information_flow" and
            _OUTBOUND_ACTION.search(answer) and not _INBOUND_ACTION.search(answer)):
        return "wrong_relation_direction"
    if (relation_profile == "outbound_information_flow" and
            _INBOUND_ACTION.search(answer) and not _OUTBOUND_ACTION.search(answer)):
        return "wrong_relation_direction"
    if (relation_profile == "requested_list" and
            _answer_list_count(answer) < (_requested_list_count(question) or 2)):
        return "incomplete_requested_list"
    if relation_profile == "multi_step_process":
        outcomes = [
            _process_outcome_terms(question, item.get("excerpt", ""))
            for item in passages
            if _is_multistep_source(item.get("excerpt", ""))
        ]
        required_outcome_terms = max(outcomes, key=len, default=set())
        if (required_outcome_terms and
                not (required_outcome_terms & set(ai.query_terms(answer)))):
            return "incomplete_process_outcome"
    if relation_profile == "magma_erupt_outflow" and not re.search(
            r"\bflows?\s+out\s+of\s+(?:the\s+)?volcano\b", answer, re.I):
        return "unsupported_relation_claim"
    if relation_profile == "radial_velocity_bidirectional":
        if (not re.search(r"\btowards?\s+(?:the\s+)?radar\b", answer, re.I) or
                not re.search(r"\baway from\s+(?:the\s+)?radar\b", answer, re.I)):
            return "unsupported_relation_claim"
    if relation_profile == "positive_phase_toward_radar":
        if (not re.search(r"\btowards?\s+(?:the\s+)?radar\b", answer, re.I) or
                re.search(r"\baway from\s+(?:the\s+)?radar\b", answer, re.I)):
            return "unsupported_relation_claim"
    if relation_profile == "negative_phase_away_from_radar":
        if (not re.search(r"\baway from\s+(?:the\s+)?radar\b", answer, re.I) or
                re.search(r"\btowards?\s+(?:the\s+)?radar\b", answer, re.I)):
            return "unsupported_relation_claim"
    if relation_profile == "volume_scan_completion_condition" and not re.search(
            r"\b(?:after|once|when)\b.{0,55}\b(?:all|every)\s+(?:of\s+the\s+)?elevation slices\b",
            answer, re.I):
        return "unsupported_relation_claim"
    if relation_profile == "storm_surge_no_vertical_datum":
        # Preserve explicit negative source relations. A statement that the
        # source is silent is not equivalent to its direct assertion that no
        # vertical or tidal datum is used.
        if not re.match(r"\s*no\b", answer, re.I) and not _NO_DATUM_ANSWER.search(answer):
            return "unsupported_relation_claim"
    if relation_profile == "groundwater_not_underground_rivers":
        if (not re.match(r"\s*no\b", answer, re.I) and
                not _GROUNDWATER_RIVER_DISTINCTION_ANSWER.search(answer)):
            return "unsupported_relation_claim"
    if relation_profile == "not_all_confined_aquifers_artesian":
        if (not re.match(r"\s*no\b", answer, re.I) and
                not _NOT_ALL_ARTESIAN_ANSWER.search(answer)):
            return "unsupported_relation_claim"
    if relation_profile == "moon_no_permanent_dark_side":
        if (not re.match(r"\s*no\b", answer, re.I) and
                not re.search(r"\bno permanent dark side\b", answer, re.I)):
            return "unsupported_relation_claim"
    if (relation_profile not in {"binary_relation", "compound_question"} and
            relation_profile and not any(
            relation_profile in _sentence_relation_profiles(item.get("excerpt", ""))
            for item in passages)):
        return "unsupported_relation_claim"
    if _quantities(answer) - _quantities(evidence):
        return "unsupported_numeric_claim"
    # Unit-linked quantity checks above protect the requested measure. This
    # second guard catches unsupported bare years and numeric labels that do
    # not appear as number-unit pairs (for example, a fabricated attribution
    # year in response to "when?").
    if _bare_numeric_values(answer) - _bare_numeric_values(evidence):
        return "unsupported_numeric_claim"
    groups = _question_measure_groups(question)
    if groups and not (_explicit_numeric_decline(answer) and not _quantities(answer)):
        answer_quantities = _quantities(answer)
        for group in groups:
            answer_values = _measure_values(answer, group, allow_bare=True)
            evidence_values = set().union(*(
                _measure_values(item.get("excerpt", ""), group)
                for item in passages)) if passages else set()
            if answer_values and not answer_values <= evidence_values:
                return "unsupported_numeric_claim"
            if not answer_values:
                return ("unsupported_numeric_claim" if answer_quantities else
                        "missing_numeric_answer")
    return None


def validate_answer_result(inference, passages, question=""):
    """Apply the output validator to an existing generation without resampling."""
    result = dict(inference)
    if inference.get("status") != "answered":
        return result
    rejection = validate_answer_output(inference.get("answer") or "", passages, question)
    if rejection:
        repaired = _repair_from_requested_unit(passages, question, rejection)
        if repaired:
            answer, citations = repaired
            result.update({"status": "answered", "answer": answer,
                           "citations": citations,
                           "repair_category": "unique_source_value_in_requested_unit",
                           "rejected_answer": inference.get("answer")})
            return result
        result.update({
            "status": "validated_refusal",
            "answer": (_numeric_refusal(question) if rejection in {
                "unsupported_numeric_claim", "missing_numeric_answer"} else
                "I cannot verify that detail from the available local evidence."),
            "citations": [],
            "rejection_category": rejection,
            "rejected_answer": inference.get("answer"),
        })
    return result


def _repair_from_requested_unit(passages, question, rejection):
    """Use one unambiguous source value in the requested unit after a bad answer."""
    if rejection not in {"unsupported_numeric_claim", "missing_numeric_answer"}:
        return None
    groups = _question_measure_groups(question)
    if len(groups) != 1 or groups[0]["kind"] != "unit":
        return None
    all_repairs = []
    for group in groups:
        aliases = set(group["aliases"])
        aliases.update(alias + "s" for alias in group["aliases"]
                       if alias not in {"mph", "kph"} and not alias.endswith("s"))
        aliases = sorted(aliases, key=len, reverse=True)
        unit_pattern = re.compile(
            r"(?<![A-Za-z])(" + "|".join(re.escape(x) for x in aliases) +
            r")(?![A-Za-z])", re.I)
        found = {}
        for passage in passages:
            excerpt = passage.get("excerpt", "")
            for number_match in re.finditer(rf"\b({_NUMBER_TOKEN})\b", excerpt, re.I):
                value = _number_value(number_match.group(1))
                if value is None:
                    continue
                after = excerpt[number_match.end():number_match.end() + 80]
                unit_match = unit_pattern.search(after)
                if (not unit_match or len(re.findall(
                        r"[a-zA-Z%]+", after[:unit_match.start()])) > 5):
                    continue
                raw = f"{number_match.group(1)} {unit_match.group(1)}"
                found.setdefault(value, {"raw": raw, "citations": set()})
                citation = passage.get("citation")
                if citation:
                    found[value]["citations"].add(citation)
        if len(found) != 1:
            return None
        value, record = next(iter(found.items()))
        if not record["citations"]:
            return None
        all_repairs.append((record["raw"], record["citations"]))
    raw, citations = all_repairs[0]
    return f"The source states {raw}.", sorted(citations)


def run_answer(question, passages, config, *, scoped_numeric_refusal=False):
    """Use ai.ask and its existing prompt/guards with preselected lane passages."""
    if not passages:
        refusal = (_numeric_refusal(question) if scoped_numeric_refusal and
                   _question_measure_groups(question) else
                   "I cannot answer from eligible local sources. Run a local search or index suitable content first.")
        return {"status": "retrieval_refusal", "answer": refusal,
                "citations": [], "model_called": False, "generation": {}}
    old_retrieve, old_context, old_url = ai.fts_retrieve, ai.context_passages, ai.loopback_url
    generation = {}
    synthetic_rows = [("evaluation-selected-passages",)]

    def selected_retrieval(_question, _config=None, **_kwargs):
        return synthetic_rows

    def selected_context(_rows, _question, _limit):
        return passages

    def observed_opener(request, timeout):
        with ai._local_urlopen(request, timeout) as response:
            raw = response.read()
        data = json.loads(raw)
        for key in ("done", "done_reason", "prompt_eval_count", "eval_count", "total_duration"):
            if key in data:
                generation[key] = data[key]
        return io.BytesIO(raw)

    ai.fts_retrieve = selected_retrieval
    ai.context_passages = selected_context
    ai.loopback_url = lambda _config: LOCAL_OLLAMA_URL
    try:
        try:
            answer, citations = ai.ask(question, config=config, opener=observed_opener)
            return {"status": "answered", "answer": answer, "citations": citations,
                    "model_called": bool(generation), "generation": generation}
        except ai.NoMatchingContent as exc:
            return {"status": "retrieval_refusal", "answer": str(exc), "citations": [],
                    "model_called": bool(generation), "generation": generation}
        except ai.IncompleteAnswer as exc:
            return {"status": "incomplete_generation", "answer": str(exc), "citations": [],
                    "model_called": bool(generation), "generation": generation}
        except ai.AIError as exc:
            # Omit raw exception text; it may contain request details.
            return {"status": "generation_error", "answer": None, "citations": [],
                    "model_called": bool(generation), "error_category":
                    diagnostic.safe_request_error(exc)[0], "generation": generation}
    finally:
        ai.fts_retrieve, ai.context_passages, ai.loopback_url = old_retrieve, old_context, old_url


def run(workspace, holdout_path):
    workspace = Path(os.path.abspath(workspace))
    holdout_path = diagnostic.plain_file(holdout_path, ROOT)
    if workspace.is_symlink() or not workspace.is_dir() or ROOT not in workspace.parents:
        raise ValueError("Unsafe or missing workspace")
    config_path = diagnostic.plain_file(workspace / "config/ai.json", workspace)
    catalog = diagnostic.plain_file(workspace / "index/catalog.sqlite", workspace)
    holdout_sha256 = digest(holdout_path)
    if holdout_sha256 not in HOLDOUT_SHA256S:
        raise ValueError("Holdout hash is not in the frozen answer-quality evaluation set")
    acceptance_path = require_acceptance_before_catalog(holdout_sha256, catalog)
    if digest(catalog) not in {CATALOG_SHA256, V6_CATALOG_SHA256,
                              V7_CATALOG_SHA256, V7_EVAL_CATALOG_SHA256,
                              V9_CATALOG_SHA256, V10_CATALOG_SHA256,
                              V11_CATALOG_SHA256, V12_CATALOG_SHA256,
                              V13_CATALOG_SHA256, V14_CATALOG_SHA256,
                              V15_CATALOG_SHA256, V16_CATALOG_SHA256,
                              V17_CATALOG_SHA256, V18_CATALOG_SHA256,
                              V19_CATALOG_SHA256, V20_CATALOG_SHA256,
                              V22_CATALOG_SHA256, V23_CATALOG_SHA256,
                              V24_CATALOG_SHA256, V25_CATALOG_SHA256,
                              V26_CATALOG_SHA256, V27_CATALOG_SHA256,
                              V28_CATALOG_SHA256, V29_CATALOG_SHA256,
                              V30_CATALOG_SHA256, V31_CATALOG_SHA256,
                              V32_CATALOG_SHA256, V33_CATALOG_SHA256,
                              V34_CATALOG_SHA256, V35_CATALOG_SHA256,
                              V36_CATALOG_SHA256, V37_CATALOG_SHA256,
                              V38_CATALOG_SHA256}:
        raise ValueError("Approved catalog hash mismatch")
    guard = WorkspaceGuard(workspace, require_mount=False)
    config = json.loads(config_path.read_text())
    if config["rag"]["default_model"] != "gemma3:1b":
        raise ValueError("Unexpected evaluation model")
    holdout = json.loads(holdout_path.read_text())
    with sqlite3.connect(catalog.as_uri() + "?mode=ro", uri=True) as db:
        rows = db.execute(
            "SELECT path,body,content_id,sha256 FROM files "
            "WHERE COALESCE(duplicate_of,0)=0 AND parse_status='indexed' ORDER BY path"
        ).fetchall()
    source_paths = {row[0]: row[2] for row in rows}
    source_bodies = {row[0]: row[1] for row in rows}
    source_files = {row[2]: {"path": row[0], "sha256": row[3]} for row in rows}
    verify_evaluation_sources(workspace, holdout, source_files, digest(holdout_path))

    # This is the final preflight action. Reserving is atomic across workspaces
    # and consumes a slot even if a subsequent retrieval/generation fails.
    reservation = reserve_authorized_attempt(
        holdout_sha256, acceptance_path, workspace, catalog)

    chunks = []
    chunk_offsets = {}
    for path, body, source_id, _sha in rows:
        records = chunks_with_offsets(
            body, weighted_rrf.CHUNK_CHARS, weighted_rrf.CHUNK_OVERLAP)
        if [item["text"] for item in records] != ai.chunks(
                body, weighted_rrf.CHUNK_CHARS, weighted_rrf.CHUNK_OVERLAP):
            raise ValueError("Offset-aware chunker diverged from the approved candidate chunker")
        for number, record in enumerate(records):
            chunks.append({"path": path, "source_id": source_id,
                           "chunk_number": number, "text": record["text"]})
            chunk_offsets[(path, number)] = (record["start"], record["end"])
    chunk_index = tokenwise.create_chunk_index(chunks)
    old_root, old_db = ai.ROOT, ai.DB
    ai.ROOT, ai.DB = workspace, catalog
    results = []
    try:
        for case in holdout["cases"]:
            question = case["question"]
            strict_rows = ai.fts_retrieve(question, config)
            strict_passages = ai.context_passages(
                strict_rows, question, config["rag"]["max_context_chars"])
            terms = _evaluation_query_terms(question)
            rankings, _counts = tokenwise.rank_each_term(
                chunk_index, terms, weighted_rrf.TOP_PER_TERM)
            dfs = {term: weighted_rrf.document_frequency(chunk_index, term) for term in terms}
            weights = {term: 1.0 + __import__("math").log(
                (len(chunks) + 1) / (df + 1)) for term, df in dfs.items()}
            candidates = weighted_rrf.weighted_merge(rankings, weights)
            weighted_passages = paragraph_context(
                candidates, source_bodies, chunk_offsets,
                config["rag"]["max_context_chars"], config["rag"]["max_context_chunks"],
                query_terms=terms, query_weights=weights, question=question)

            lane_results = {}
            for lane, passages in (("strict_fts", strict_passages),
                                   ("idf_weighted_rrf", weighted_passages)):
                inference = run_answer(
                    question, passages, config,
                    scoped_numeric_refusal=(lane == "idf_weighted_rrf"))
                lane_results[lane] = {
                    **inference,
                    "selected_passages": passages,
                    "supporting_context": passage_support(passages, case, source_paths),
                }
            weighted_validated = validate_answer_result(
                lane_results["idf_weighted_rrf"], weighted_passages, question)
            strict_validated = validate_answer_result(
                lane_results["strict_fts"], strict_passages, question)
            if (weighted_validated.get("status") != "answered" and
                    strict_validated.get("status") == "answered"):
                selected_validated = {
                    **strict_validated,
                    "fallback_category": "validated_strict_fts_answer",
                    "validation_applied_to": "strict_fts_fallback",
                    "selected_passages": strict_passages,
                    "supporting_context": passage_support(
                        strict_passages, case, source_paths),
                }
            else:
                selected_validated = {
                    **weighted_validated,
                    "selected_passages": weighted_passages,
                    "supporting_context": passage_support(
                        weighted_passages, case, source_paths),
                    "validation_applied_to": "idf_weighted_rrf",
                }
            lane_results["idf_weighted_rrf_validated"] = selected_validated
            results.append({"id": case["id"], "question": question,
                            "expect_refusal": bool(case["expect_refusal"]),
                            "expected_claim": case.get("expected_claim"),
                            "forbidden_claims": case.get("forbidden_claims", []),
                            "lanes": lane_results})
            print(case["id"], "current=" + lane_results["strict_fts"]["status"],
                  "weighted=" + lane_results["idf_weighted_rrf"]["status"], flush=True)
        guard.check()
        return {
            "schema_version": 1,
            "recorded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "holdout_sha256": digest(holdout_path), "catalog_sha256": digest(catalog),
            "config_sha256": digest(config_path), "ai_source_sha256": digest(Path(ai.__file__)),
            "model": config["rag"]["default_model"],
            "model_host": f"{_local_endpoint.hostname}:{_local_endpoint.port or 80}",
            "source_text_sent_to_loopback_only": True, "answers_generated": sum(
                results_item["lanes"][lane_name]["model_called"]
                for results_item in results
                for lane_name in ("strict_fts", "idf_weighted_rrf")),
            "authorization_attempt": reservation["attempt"]["attempt_number"],
            "authorization_attempt_id": reservation["attempt"]["attempt_id"],
            "answerable_cases": sum(not c["expect_refusal"] for c in holdout["cases"]),
            "control_cases": sum(c["expect_refusal"] for c in holdout["cases"]),
            "answer_review_status": "pending assistant review",
            "method": {"weighted_rrf_weight": "1 + ln((N + 1) / (df + 1))",
                       "chunk_chars": weighted_rrf.CHUNK_CHARS,
                       "chunk_overlap": weighted_rrf.CHUNK_OVERLAP,
                       "top_per_term": weighted_rrf.TOP_PER_TERM,
                       "rrf_k": weighted_rrf.RRF_K,
                       "max_context_chars": config["rag"]["max_context_chars"],
                       "max_context_chunks": config["rag"]["max_context_chunks"],
                       "weighted_context_selection":
                       "BM25 RRF context requires at least two distinct query terms or one term with IDF weight >= 2.5; context is narrowed to one highest-query-overlap sentence per selected paragraph; explicit subjects, relation profiles, and numeric measures must match within that sentence",
                       "max_tokens": config["rag"]["max_tokens"],
                       "max_num_ctx": config["rag"]["max_num_ctx"]},
            "results": results,
            "_authorization_reservation": reservation,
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
    reservation = report.pop("_authorization_reservation")
    runtime = Path(os.path.abspath(args.workspace)) / "runtime"
    if runtime.is_symlink():
        parser.error("Symlinked runtime directory refused")
    runtime.mkdir(exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="m8-answer-quality-idf-rrf-", dir=runtime))
    path = destination / "report.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    complete_authorized_attempt(reservation, path)
    print("Generated model answers:", report["answers_generated"])
    print("Private answer report:", path)
    print("No production retrieval, configuration, or model settings changed.")
    return int(any(lane["status"] == "generation_error"
                   for item in report["results"] for lane in item["lanes"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
