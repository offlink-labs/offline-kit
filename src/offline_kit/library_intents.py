"""Recognize standalone local discovery requests before document retrieval."""
import json
from pathlib import Path
import re

_CONTRACT = json.loads((Path(__file__).resolve().parents[2] / 'packages/contracts/category-formats.json').read_text())
_RULES = _CONTRACT['chat_discovery']


def classify(question):
    text = ' '.join(question.replace('’', "'").split()).rstrip('?.!')
    if any(re.fullmatch(pattern, text, re.IGNORECASE) for pattern in _RULES['inventory']):
        return 'inventory', '', ''
    for pattern in _RULES['place']:
        if match := re.fullmatch(pattern, text, re.IGNORECASE):
            return 'place', 'Maps', match[1]
    for category, pattern in _RULES['activity'].items():
        if match := re.fullmatch(pattern, text, re.IGNORECASE):
            return 'browse', category, _term(match, reading_inventory=category == 'Read' and bool(match[2]))
    for category, rule in _CONTRACT['categories'].items():
        aliases = sorted({category, *rule.get('chat_aliases', ())}, key=len, reverse=True)
        pattern = _RULES['browse'].replace('{aliases}', '|'.join(map(re.escape, aliases)))
        if match := re.fullmatch(pattern, text, re.IGNORECASE):
            return 'browse', category, _term(match)
    return None


def _term(match, reading_inventory=False):
    term = next((value for value in match.groups() if value), '')
    if reading_inventory and re.fullmatch(
            r'(?:books?|ebooks?|reading material)', term, re.IGNORECASE):
        return ''
    term = re.sub(r'^(?:about|on|for|called|named)\s+', '', term, flags=re.IGNORECASE)
    term = term.strip(' "“”')
    return '' if term.casefold() in {'something', 'anything', 'something offline'} else term
