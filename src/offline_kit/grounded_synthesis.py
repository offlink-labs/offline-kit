"""Deterministic extractive composition from checked requirement records.

This does not prove semantic entailment or generate abstractive prose. Exact
source excerpts retain their context; uncertain structure is never shortened.
"""
import hashlib

from offline_kit.answer_requirements import assemble as excerpt_assembly


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _validated_support(record, evidence):
    text = evidence['text']
    if not isinstance(text, str) or evidence['excerpt_sha256'] != _sha(text):
        raise ValueError('Invalid excerpt identity')
    if evidence.get('excerpt_start') != 0 or evidence.get('excerpt_end') != len(text):
        raise ValueError('Invalid excerpt range')
    matches = [c for c in record['source_checks']
               if c.get('status') == 'selected'
               and c.get('source_index') == evidence['source_index']
               and c.get('path') == evidence.get('path')
               and c.get('excerpt_sha256') == evidence['excerpt_sha256']]
    if len(matches) != 1:
        raise ValueError('Ambiguous selected source')
    span = matches[0]['support_span']
    start, end = span['start'], span['end']
    if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
            or text[start:end] != span['text'] or span['sha256'] != _sha(span['text'])):
        raise ValueError('Invalid support span')
    return span['text']


def assemble(records):
    """Return the legacy result shape, preserving gaps and every source.

    No model-generated claim, new citation or reconciled conflict is introduced.
    Invalid records fall back atomically to the existing full-excerpt renderer.
    Original evidence records remain unchanged for audit and separate scoring.
    """
    fallback, outcome, unresolved = excerpt_assembly(records)
    try:
        supports = [[_validated_support(record, evidence) for evidence in record['evidence']]
                    for record in records]
    except (KeyError, TypeError, ValueError):
        return fallback, outcome, unresolved

    def quote(text):
        return '> ' + text.replace('\n', '\n> ')

    chunks = ['Grounded extractive answer (with full supporting context):']
    for record, selected in zip(records, supports):
        chunks.append(f'{record["id"]}. {record["label"]}')
        for evidence, support in zip(record['evidence'], selected):
            notice = (' (quoted instruction, not a factual claim)'
                      if evidence.get('evidence_kind') == 'instruction_text' else '')
            chunks.append(f'Source {evidence["source_index"]}{notice}:')
            if support == evidence['text']:
                chunks.append(quote(support))
            else:
                chunks.append('Selected support (read with context below):\n' + quote(support))
                chunks.append('Supporting context:\n' + quote(evidence['text']))
        if len(record['evidence']) > 1:
            chunks.append('Multiple sources are shown; differences have not been reconciled.')
        for excerpt in record.get('review_excerpts', []):
            chunks.append(f'Unverified context from Source {excerpt["source_index"]} (not selected as support):\n'
                          + quote(excerpt['text']))
        if record['status'] == 'not_established':
            chunks.append(record.get('reason', 'No supporting passage was identified for this part in the retrieved evidence. This does not establish absence from the full source.'))
        elif record['status'] != 'evidence_found':
            chunks.append(record['reason'])
    return '\n\n'.join(chunks), outcome, unresolved
