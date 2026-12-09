"""Bounded complete-list context for explicit PDF checklist questions.

This is a candidate-packing fallback, never an entailment test or a selector.
No topic synonyms are inferred. Exact qualified source text must fit unchanged.
"""
import re
from offline_kit.evidence_windows import words

_COLLECTION = re.compile(r'\b(?:items?|supplies|equipment|materials?|checklist)\b', re.I)
_STRUCTURAL = words('list checklist item items thing things supply supplies equipment material materials '
                    'recommend recommends recommended suggest suggests suggested include includes included '
                    'give gives contain contains need needs require requires required')


def complete_list_candidates(text, question, byte_limit, path=''):
    """Return complete heading-to-page-end candidates when lexical items miss.

    Scope is deliberately narrow: PDF pages with a colon-ended collection
    heading and at least two following nonblank lines. Keeping through page end
    preserves any subsequent qualifications/notes rather than guessing where a
    list ends. A later section can make the page too large; it is then omitted.
    Existing item ranking remains authoritative when any discriminating query
    term occurs in any list body. Empty/generic queries do not trigger fallback.
    """
    if not path.endswith('.pdf') or not re.search(r'\b(?:checklist|list)\b', question, re.I):
        return []
    sections = []
    for page in re.split(r'(?m)(?=^\[page \d+\])', text):
        if re.search(r'(?im)^\s*Table\s+\d', page):
            continue
        lines = list(re.finditer(r'[^\n]*(?:\n|$)', page))
        for i, line in enumerate(lines):
            value = line.group().strip()
            if not value.endswith(':'):
                continue
            start = i
            if not _COLLECTION.search(value):
                # Permit a short wrapped collection heading, preserving its
                # exact preceding line. Do not synthesize a replacement title.
                if i == 0 or not lines[i-1].group().strip() or not _COLLECTION.search(lines[i-1].group()):
                    continue
                start = i-1
            heading = page[lines[start].start():line.end()].strip()
            body = page[line.end():].strip()
            if len([s for s in body.splitlines() if s.strip()]) < 2:
                continue
            candidate = page[lines[start].start():].strip()
            sections.append((heading, body, candidate))
    heading_terms = set().union(*(words(heading) for heading, _, _ in sections))
    query_terms = words(question) - heading_terms - _STRUCTURAL
    if not query_terms or any(query_terms & words(body) for _, body, _ in sections):
        return []
    result = []
    for _, _, candidate in sections:
        if len(candidate.encode()) <= byte_limit and candidate not in result:
            result.append(candidate)
    return result
