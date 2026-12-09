"""Bounded navigation in current plain text; never trust indexed offsets."""
import re


def passage_window(text, query):
    phrase = query.strip().strip('"').strip()
    tokens = list(dict.fromkeys(re.findall(r'[^\W_]+', phrase)))[:12]
    match = re.search(re.escape(phrase), text, re.IGNORECASE) if phrase else None
    exact = bool(match)
    if not match and tokens:
        match = re.search(r'\b(?:' + '|'.join(map(re.escape, tokens)) + r')\b', text, re.IGNORECASE)
    if not match:
        return {'text': text[:16000], 'truncated': len(text) > 16000,
                'parts': [{'text': text[:16000], 'match': False}], 'match_status': 'missing',
                'line': None}
    start, end = max(0, match.start()-4000), min(len(text), match.end()+8000)
    return {'text': text[start:end], 'truncated': start > 0 or end < len(text),
            'parts': [{'text': text[start:match.start()], 'match': False},
                      {'text': text[match.start():match.end()], 'match': True},
                      {'text': text[match.end():end], 'match': False}],
            'match_status': 'phrase' if exact else 'term',
            'line': text.count('\n', 0, match.start()) + 1}
