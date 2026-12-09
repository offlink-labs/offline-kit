"""Bounded action-context comparisons; structural checks, not entailment.

Only a single source-local active frame already bound by the relationship
check is eligible for contradiction checks. Negation, conditions, quotation
scope and competing frames remain uncertain. No alias/coreference inference.
Qualification coverage is limited to the bound sentence; qualifiers in other
sentences or distant attribution are not verified by this check.
"""
import ast
import hashlib
import re

from .evidence_relations import parse_request

_NAME = r'[A-Z][a-z]+(?:[ -][A-Z][a-z]+){0,2}'
_QUALIFIER = re.compile(r'\b(?:not|never|no|if|unless|except|provided|providing|without|neither|nor|can|could|would|may|might|should|shall|will|must)\b', re.I)
_STOP = r'(?=\s+(?:before|after|because|since|when|while|if|unless|except|and|but|to|from|for|with)\b|[,.!?;”"]|$)'


def _span(text, start, end):
    value = text[start:end]
    return {'start': start, 'end': end, 'text': value,
            'sha256': hashlib.sha256(value.encode()).hexdigest()}


def _normal(text):
    return re.sub(r'\s+', ' ', text).strip(' ,.;?!').casefold()


def _named(text, *, destination=False):
    pattern = (r'^\s*(?:to|into)\s+' if destination else r'^\s*(?:the\s+)?') + '('+_NAME+')'+_STOP
    match = re.search(pattern, text)
    return match[1] if match else None


def _compare_name(wanted, actual):
    if _normal(wanted) == _normal(actual):
        return 'bound'
    # Shared name components can be aliases or expanded labels.
    if set(_normal(wanted).split()) & set(_normal(actual).split()):
        return 'uncertain'
    return 'mismatch'


def _timing(text):
    matches = list(re.finditer(r'\b(before|after)\s+([^,.;?!]+)', text, re.I))
    if len(matches) != 1:
        return None
    match = matches[0]
    event = re.split(r'\b(?:because|since|when|while|if|unless|except|and|but)\b', match[2], maxsplit=1, flags=re.I)[0]
    event = _normal(event)
    return (match[1].casefold(),event) if event else None


def _code_measurement_context(question, quote, passage, path):
    """Peak/measured memory bytes require an explicit source measurement claim.

    This is an insufficiency check, not execution or a metric truth verifier.
    Only Python sources and explicit empirical-memory questions are in scope.
    """
    normalized = re.sub(r'[_-]+',' ',question).casefold()
    if (not path.endswith('.py') or not re.search(r'\bmemory\b',normalized)
            or not re.search(r'\b(?:peak|measured|observed|benchmark|runtime)\b',normalized)
            or not re.search(r'\b(?:bytes?|kib|mib|gib|kilobytes?|megabytes?|gigabytes?)\b',normalized)):
        return None
    audit = {'status':'uncertain','selection_eligible':False,
             'basis':'explicit_code_measurement_sufficiency_not_verification',
             'reason':'requested_empirical_memory_measurement_not_locally_established',
             'context_spans':[],'checks':[],'qualifiers':[]}
    if not quote or passage.count(quote) != 1:
        audit['reason']='measurement_selected_span_not_unique'
        return audit
    start=passage.index(quote);end=start+len(quote)
    lower=passage.rfind('\n',0,start)+1
    upper=passage.find('\n',end)
    if upper < 0:upper=len(passage)
    # A selected function body may rely on its own docstring, but another
    # function's unrelated benchmark cannot rescue it. Invalid/truncated code
    # simply retains the exact selected lines rather than guessing ownership.
    excluded=[]
    try:
        tree=ast.parse(passage)
        lines=passage.splitlines(keepends=True)
        offsets=[0]
        for line in lines:offsets.append(offsets[-1]+len(line))
        containing=[]
        for node in ast.walk(tree):
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                a,b=offsets[node.lineno-1],offsets[node.end_lineno]
                if a <= start and end <= b:containing.append((a,b))
                else:excluded.append((a,b))
        if containing:lower,upper=min(containing,key=lambda pair:pair[1]-pair[0])
    except (SyntaxError,ValueError,IndexError):
        pass
    audit['context_spans']=[_span(passage,lower,upper)]
    # A claim must be explicit on one source line/statement; arbitrary numbers
    # or allocation counts elsewhere in the function do not supply byte data.
    position=lower
    for line in passage[lower:upper].splitlines(keepends=True):
        line_start=position
        position+=len(line)
        if any(a <= line_start < b for a,b in excluded):continue
        text=re.sub(r'[_-]+',' ',line).casefold()
        memory=bool(re.search(r'\bmemory\b',text))
        absent=bool(re.search(r'\b(?:unknown|unavailable|unmeasured|not (?:measured|recorded|reported|specified|available|known))\b',text))
        empirical=bool(re.search(r'\b(?:peak|measured|observed|benchmark|runtime)\b',text))
        unit=r'(?:bytes?|kib|mib|gib|kb|mb|gb|kilobytes?|megabytes?|gigabytes?)'
        quantity=bool(re.search(r'\b\d+(?:\.\d+)?\s*'+unit+r'\b',text)
                      or re.search(r'\b'+unit+r'\s*[:=]\s*\d+(?:\.\d+)?\s*(?:[.#\"\'].*)?$',text))
        # A computed assignment does not state a measured value merely because
        # its variable name includes a metric and its formula contains 8.
        if '=' in text and not line.lstrip().startswith(('#','\"',"'")):
            quantity=quantity and bool(re.fullmatch(r'\s*[a-z ]+\s*=\s*\d+(?:\.\d+)?\s*(?:#.*)?',text))
        if memory and (absent or (empirical and quantity)):
            audit.update(selection_eligible=True,reason='explicit_local_measurement_or_unknown_claim_unverified')
            break
    return audit


def check_action_context(question, quote, passage, relation_audit, path=''):
    """Audit action contradictions and explicit code-measurement insufficiency.

    Offsets refer to the supplied passage. ``bound`` reports matching parsed
    slots only, not reason correctness or semantic entailment. Required scope
    qualifiers are retained in context and prevent a positive binding claim.
    """
    audit = {'status':'not_assessed', 'selection_eligible':True,
             'basis':'bounded_action_context_not_entailment',
             'context_spans':[], 'checks':[], 'qualifiers':[]}
    measurement = _code_measurement_context(question,quote,passage,path)
    if measurement is not None:
        return measurement
    request = parse_request(question)
    if not request or path.endswith(('.py','.json')):
        audit['reason'] = 'outside_supported_action_context_grammar'
        return audit
    if not quote or passage.count(quote) != 1:
        audit.update(status='uncertain',reason='selected_span_not_unique')
        return audit
    start = passage.index(quote)
    end = start+len(quote)
    observations = relation_audit.get('observations',[])
    frames = [o for o in observations if o.get('kind') == 'active_statement'
              and o.get('slots',{}).get('actor') == 'bound'
              and o.get('slots',{}).get('relation') == 'bound'
              and o.get('relation') == request['relation']
              and o.get('actor') == request['actor']]
    if (relation_audit.get('status') != 'bound' or len(frames) != 1
            or len(observations) != 1):
        audit.update(status='uncertain',reason='actor_action_frame_not_uniquely_bound')
        return audit
    frame = frames[0]
    lower, upper = frame.get('unit_start'), frame.get('unit_end')
    if (not isinstance(lower,int) or not isinstance(upper,int)
            or not 0 <= lower <= frame['start'] < frame['end'] <= upper <= len(passage)
            or not lower <= start < end <= upper):
        audit.update(status='uncertain',reason='selected_span_not_within_bound_action_sentence')
        return audit
    # Verify supplied audit context against the same passage, not a foreign or
    # stale audit. Direct sentence-local parse provenance remains inspectable.
    if not any(s.get('text') == passage[s.get('start',0):s.get('end',0)]
               and s.get('start',-1) <= lower and upper <= s.get('end',-1)
               and s.get('sha256') == hashlib.sha256(s['text'].encode()).hexdigest()
               for s in relation_audit.get('context_spans',[])):
        audit.update(status='uncertain',reason='relationship_context_does_not_match_passage')
        return audit
    context = passage[lower:upper]
    audit['context_spans'] = [_span(passage,lower,upper)]
    audit['frame_span'] = _span(passage,frame['start'],frame['end'])
    for match in _QUALIFIER.finditer(context):
        position = lower+match.start()
        audit['qualifiers'].append({'text':match[0], 'start':position,
                                    'end':lower+match.end(),
                                    'selected':start <= position and lower+match.end() <= end})
    if audit['qualifiers'] or _QUALIFIER.search(question) or frame.get('polarity') == 'negative':
        audit.update(status='uncertain',reason='negation_or_conditional_scope_requires_review')
        return audit
    # Unparsed coordination or quoted speech can change who owns a tail.
    if re.search(r'[,;“”"]|\b(?:and|but|or|then)\b',context,re.I):
        audit.update(status='uncertain',reason='compound_or_quoted_action_scope')
        return audit
    wanted_tail, actual_tail = request['tail'], passage[frame['end']:upper]
    if request.get('recipient'):
        recipient = request['recipient']
        if wanted_tail.startswith(recipient):
            wanted_tail = wanted_tail[len(recipient):]
    relation = request['relation']
    if relation in ('return','leave','send'):
        wanted, actual = _named(wanted_tail,destination=True), _named(actual_tail,destination=True)
        kind = 'destination'
    elif relation in ('visit','accept','reject','choose','prefer','want','recommend','give'):
        wanted, actual = _named(wanted_tail), _named(actual_tail)
        kind = 'named_object'
    else:
        wanted = actual = None
        kind = 'unsupported_object'
    if wanted:
        audit['checks'].append({'slot':kind,'requested':wanted,'observed':actual,
                                'status':_compare_name(wanted,actual) if actual else 'uncertain'})
    wanted_time, actual_time = _timing(wanted_tail), _timing(actual_tail)
    if re.search(r'\b(?:before|after)\b',wanted_tail,re.I):
        comparable = wanted_time and actual_time and wanted_time[1] == actual_time[1]
        audit['checks'].append({'slot':'event_order',
                                'event':wanted_time[1] if wanted_time else None,
                                'observed_event':actual_time[1] if actual_time else None,
                                'requested':wanted_time[0] if wanted_time else None,
                                'observed':actual_time[0] if actual_time else None,
                                'status':('bound' if wanted_time[0] == actual_time[0] else 'mismatch')
                                         if comparable else 'uncertain'})
    if any(c['status'] == 'mismatch' for c in audit['checks']):
        audit.update(status='mismatch',selection_eligible=False,reason='explicit_tethered_action_context_mismatch')
    elif audit['checks'] and all(c['status'] == 'bound' for c in audit['checks']):
        audit.update(status='bound',reason='recognized_action_slots_match_not_entailment')
    else:
        audit.update(status='uncertain',reason='no_unambiguous_comparable_action_context')
    return audit
