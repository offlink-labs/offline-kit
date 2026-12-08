"""Recover original source spans after whitespace-only model reformatting."""
import re


def normalize_with_offsets(text):
    normalized = []
    offsets = []
    for token in re.finditer(r'\s+|\S', text):
        value = ' ' if token.group().isspace() else token.group()
        normalized.append(value)
        offsets.append((token.start(), token.end()))
    return ''.join(normalized), offsets


def recover_quote(quote, source):
    """Exact matches retain existing behavior; normalized recovery must be unique.

    Never alter case, punctuation, operators, units, digits or word order. Return
    original bytes as text, not model text. Ambiguous reformattings fail closed.
    """
    if not quote.strip():
        return None
    if quote in source:
        return quote, False
    needle, _ = normalize_with_offsets(quote.strip())
    haystack, positions = normalize_with_offsets(source)
    matches = []
    start = 0
    while (found := haystack.find(needle, start)) >= 0:
        matches.append((positions[found][0], positions[found+len(needle)-1][1]))
        if len(matches) > 1:
            return None
        start = found+1
    if not matches:
        return None
    first, last = matches[0]
    return source[first:last], True
