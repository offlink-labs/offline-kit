"""Source-local relationship checks, not general entailment or coreference.

Explicit contradictions are mismatches. A narrow named-actor insufficiency
signal can also mark selection ineligible without claiming a contradiction.
``bound`` means the recognized syntax
is locally bound; it does not prove the reason, premise, or complete answer true.
Unrecognized grammar and unresolved aliases/pronouns remain visible in the audit.
"""
import hashlib
import re

_NAME = r'(?:(?:Mr|Mrs|Ms|Dr)\.\s+|(?:Lady|Sir|Captain|Colonel)\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}'
_FORMS = {
    'advise': r'advis(?:e[sd]?|ing)|warn(?:s|ed|ing)?|caution(?:s|ed|ing)?',
    'accept': r'accept(?:s|ed|ing)?', 'reject': r'reject(?:s|ed|ing)?',
    'refuse': r'refus(?:e[sd]?|ing)', 'choose': r'choos(?:e[sn]?|ing)|chose',
    'marry': r'marr(?:y|ies|ied|ying)', 'visit': r'visit(?:s|ed|ing)?',
    'leave': r'leav(?:e[sn]?|ing)|left', 'return': r'return(?:s|ed|ing)?',
    'recommend': r'recommend(?:s|ed|ing)?', 'prefer': r'prefer(?:s|red|ring)?',
    'want': r'want(?:s|ed|ing)?', 'send': r'send(?:s|ing)?|sent',
    'give': r'giv(?:e[sn]?|ing)|gave', 'tell': r'tell(?:s|ing)?|told',
}
_VERBS = '(?:' + '|'.join(_FORMS.values()) + ')'
# Role noun phrases cannot absorb actions or clause/function words. Otherwise
# possessive subjects can swallow the first verb and bind a later gerund.
_ROLE_WORD = (r'(?!(?i:and|or|that|who|which|to|not|because|being|been|be|is|was|were|are|'
              r'than|by|for|from|with|of|in|on|at|as|but|if|when|while|after|before|'
              r'did|does|do|would|will|could|can|should)\b)'
              r'(?!(?i:'+_VERBS+r')\b)[\w-]+')
_ROLE = r'(?i:the|a|an|her|his|their|our)\s+' + _ROLE_WORD + r'(?:\s+' + _ROLE_WORD + r'){0,2}'
_POSSESSIVE = _NAME + r"[’']s\s+" + _ROLE_WORD + r'(?:\s+' + _ROLE_WORD + r'){0,2}'
_ENTITY = r'(?:' + _POSSESSIVE + '|' + _ROLE + '|' + _NAME + ')'
_SPEECH = r'(?:said|says|replied|explained|answered|declared|remarked|cried|asked)'
_PRONOMINAL_OWNERS = {'her', 'his', 'their', 'our'}
_PRONOUNS = {'i', 'you', 'he', 'she', 'it', 'we', 'they', 'her', 'him', 'them'}


def _norm(text):
    return re.sub(r'\s+', ' ', text.replace('’', "'")).strip(' ,:;?.!').casefold()


def _relation(verb):
    return next((key for key, pattern in _FORMS.items() if re.fullmatch(pattern, verb, re.I)), None)


def _entity(text):
    value = _norm(text)
    possessive = re.fullmatch(r"(.+)'s (.+)", value)
    role = re.fullmatch(r'(?:the|a|an|her|his|their|our) (.+)', value)
    if possessive:
        return {'text': text, 'kind': 'role', 'role': possessive[2], 'owner': possessive[1]}
    if role:
        owner = value.split()[0] if value.split()[0] in _PRONOMINAL_OWNERS else None
        return {'text': text, 'kind': 'role', 'role': role[1], 'owner': owner}
    return {'text': text, 'kind': 'pronoun' if value in _PRONOUNS else 'name', 'name': value}


def _compare(wanted, actual):
    a, b = _entity(wanted), _entity(actual)
    if (_norm(wanted) == _norm(actual) and a['kind'] != 'pronoun'
            and a.get('owner') not in _PRONOMINAL_OWNERS):
        return 'bound'
    if a['kind'] == b['kind'] == 'role':
        if a['role'] != b['role']:
            # Modifier differences do not establish different individuals.
            return 'uncertain' if a['role'].split()[-1] == b['role'].split()[-1] else 'mismatch'
        if a.get('owner') is None and b.get('owner') is None:
            return 'uncertain'  # Similar role labels need not name the same individual.
        if a.get('owner') and b.get('owner') and a['owner'] not in _PRONOMINAL_OWNERS and b['owner'] not in _PRONOMINAL_OWNERS:
            return 'mismatch' if a['owner'] != b['owner'] else 'bound'
        return 'uncertain'
    if a['kind'] != 'name' or b['kind'] != 'name':
        return 'uncertain'
    # Surname-only, honorific-free and shortened names may be aliases. An
    # explicitly different honorific remains distinct (Mr Rowan != Mrs Rowan).
    title = r'^(mr|mrs|ms|dr|lady|sir|captain|colonel)\.? '
    at, bt = re.match(title, a['name']), re.match(title, b['name'])
    if at and bt and at[1] != bt[1]:
        return 'mismatch'
    an, bn = re.sub(title, '', a['name']), re.sub(title, '', b['name'])
    if an == bn or an.endswith(' '+bn) or bn.endswith(' '+an):
        return 'uncertain'
    return 'mismatch'


def parse_request(question):
    prefix = (r'(?:(?i:why|how)|(?i:what|which)(?:\s+'
              r'(?!(?i:does|did|do|would|will|can|could|should)\b)[\w-]+){0,5})')
    match = re.fullmatch(prefix+r'\s+(?i:does|did|do|would|will|can|could|should)\s+'
                         r'('+_ENTITY+r')\s+('+_VERBS+r')\b(.*?)[?.!]*', question.strip())
    if not match:
        return None
    request = {'actor': match[1], 'relation': _relation(match[2]), 'action_text': match[2], 'tail': match[3].strip(' ?.!')}
    if request['relation'] in ('advise', 'tell', 'give', 'send'):
        recipient = re.match(r'\s*('+_ENTITY+r'|(?i:her|him|them|you))(?=\s+(?i:to|not|against|about|that|a|an|the)\b|[?.!]|$)', match[3])
        if recipient:
            request['recipient'] = recipient[1]
    return request


def _span(text, start, end):
    value = text[start:end]
    return {'start': start, 'end': end, 'text': value, 'sha256': hashlib.sha256(value.encode()).hexdigest()}


def _observations(text, offset=0):
    """Recognize active source statements and owners of direct quotations."""
    observations = []
    boundaries = [0]
    for boundary in re.finditer(r'[.!?](?:[”"])?(?=\s|$)', text):
        if not re.search(r'\b(?:Mr|Mrs|Ms|Dr|St|vs|etc)\.$', text[:boundary.start()+1]):
            boundaries.append(boundary.end())
    boundaries.append(len(text))
    pattern = r'('+_ENTITY+r')\s+((?:(?i:did|does|do|would|will|could|can)\s+)?(?:(?i:not|never)\s+)?)('+_VERBS+r')\b'
    for m in re.finditer(pattern, text):
        item = {'actor': m[1], 'relation': _relation(m[3]), 'polarity': 'negative' if re.search(r'\b(?:not|never)\b', m[2], re.I) else 'unspecified_or_positive',
                'start': offset+m.start(), 'end': offset+m.end(), 'kind': 'active_statement'}
        tail = text[m.end():]
        recipient = re.match(r'\s+('+_ENTITY+r'|(?i:her|him|them|you))(?=\s+(?i:to|not|against|about|that|a|an|the)\b|[,.!?;]|$)', tail)
        if recipient and item['relation'] in ('advise', 'tell', 'give', 'send'):
            item['recipient'] = recipient[1]
            item['end'] = offset+m.end()+recipient.end()
        unit_start = max(b for b in boundaries if b <= m.start())
        unit_end = next((b for b in boundaries if b >= m.end()), len(text))
        item.update(unit_start=offset+unit_start, unit_end=offset+unit_end)
        observations.append(item)
    # Limited shared-subject coordination: a role enters/arrives/speaks, then
    # a semicolon introduces the action without a new explicit subject. This
    # is an insufficiency signal only, never a bound coreference inference.
    coordinated = (r'('+_ROLE+r')\s+(?i:came|arrived|entered|spoke|replied|said)\b'
                   r'[^.!?]{0,500}?;\s*('+_VERBS+r')\b')
    for m in re.finditer(coordinated, text):
        observations.append({'actor':m[1], 'relation':_relation(m[2]),
                             'kind':'role_shared_subject_candidate',
                             'start':offset+m.start(), 'end':offset+m.end(),
                             'unit_start':offset+m.start(),
                             'unit_end':offset+next((b for b in boundaries if b >= m.end()),len(text)),
                             'polarity':'not_inferred_from_coordination'})
    for q in re.finditer(r'“[^”]+”|"[^"\n]+"', text):
        before, after = text[max(0,q.start()-180):q.start()], text[q.end():q.end()+180]
        before = re.split('[”"]', before)[-1]
        actor = None
        pre = re.search(r'(?:('+_ENTITY+r')\s+(?i:'+_SPEECH+r')|(?i:'+_SPEECH+r')\s+('+_ENTITY+r'))\s*[,;:]?\s*$', before)
        post = re.match(r'\s*[,;:]?\s*(?i:'+_SPEECH+r')\s+('+_ENTITY+r')(?=[,.!?;]|$)', after)
        if pre:
            actor = pre[1] or pre[2]
        elif post:
            actor = post[1]
        if actor:
            speech = q.group()
            advice = re.search(r'\b(?i:I(?: would)?|let me)\s+(?i:advise|warn|caution)\s+(?i:you)\b', speech)
            observations.append({'actor':actor, 'relation':'advise' if advice else None,
                                 **({'recipient':'you'} if advice else {}), 'kind':'attributed_quote',
                                 'start':offset+q.start(), 'end':offset+q.end(),
                                 'polarity':'not_inferred_from_quotation'})
    return observations


def check_relation(question, quote, passage, *, path=''):
    """Audit selected support and its immediate original paragraph context.

    ``mismatch`` rejects explicit contradictions; ``selection_eligible=False``
    separately rejects a recognized role action lacking the requested named
    actor in local context. Unknown grammar, aliases, pronoun owners and
    implicit actions never become a positive semantic verification.
    Offsets are character offsets into the exact supplied passage.
    """
    audit = {'status':'not_assessed', 'basis':'source_local_structure_not_entailment', 'context_spans':[], 'observations':[]}
    request = parse_request(question)
    if request is None or path.endswith(('.py','.json')):
        audit['reason'] = 'outside_supported_active_relationship_grammar'
        return audit
    audit['request'] = request
    if not quote or passage.count(quote) != 1:
        audit.update(status='uncertain', reason='selected_span_not_unique')
        return audit
    start, end = passage.index(quote), passage.index(quote)+len(quote)
    lower = passage.rfind('\n\n', 0, start)+2
    if lower == 1: lower = 0
    upper = passage.find('\n\n', end)
    if upper < 0: upper = len(passage)
    local = passage[lower:upper]
    observations = _observations(local, lower)
    if request['relation'] == 'advise' and lower > 0 and re.fullmatch(r'\s*(?:“[^”]+”|"[^"\n]+")\s*', local):
        # A nominal advice introduction may explicitly own the next complete
        # quoted paragraph. Only immediate colon-led adjacency binds it; no
        # arbitrary previous paragraph, nickname map or inferred speaker does.
        previous_end = lower-2
        previous_start = passage.rfind('\n\n',0,previous_end)+2
        if previous_start == 1: previous_start = 0
        introduction = passage[previous_start:previous_end]
        if (len(introduction) <= 600 and re.search(r':(?:--|—)?\s*$', introduction)
                and not re.search(r'[“”"]|\b'+_SPEECH+r'\b', introduction, re.I)):
            frames = list(re.finditer(r'('+_ENTITY+r")[’']s\s+(?i:advice|caution|warning)\s+to\s+("+_ENTITY+r')\b', introduction))
            if len(frames) == 1:
                frame = frames[0]
                observations.append({'actor':frame[1], 'recipient':frame[2], 'relation':'advise',
                                     'kind':'adjacent_advice_introduction',
                                     'start':previous_start+frame.start(), 'end':previous_start+frame.end(),
                                     'unit_start':lower, 'unit_end':upper,
                                     'polarity':'not_inferred_from_quotation'})
                lower = previous_start
    audit['context_spans'] = [_span(passage,lower,upper)]
    # If support is wholly inside one attributed quotation, another speaker in
    # the surrounding paragraph cannot lend it an identity or recipient.
    owners = [o for o in observations if o['kind']=='attributed_quote' and o['start'] <= start and end <= o['end']]
    if owners:
        # A speaker reporting somebody else's explicit action is not that
        # action's actor. Keep only active reports inside the owning quote and
        # selected sentence; never borrow a frame outside the quotation.
        reports = [o for o in observations if o['kind'] == 'active_statement'
                   and any(owner['start'] <= o['start'] and o['end'] <= owner['end']
                           for owner in owners)
                   and o['unit_start'] < end and o['unit_end'] > start]
        observations = reports if reports and all(o['relation'] is None for o in owners) else owners
    else:
        observations = [o for o in observations
                        if o.get('unit_start',o['start']) < end and o.get('unit_end',o['end']) > start]
    audit['observations'] = observations
    named_actor = _entity(request['actor'])
    if named_actor['kind'] == 'name':
        # A surname/title-free occurrence merely allows uncertainty; its
        # presence is not proof of identity or action attribution.
        alias = re.sub(r'^(?:mr|mrs|ms|dr|lady|sir|captain|colonel)\.? ', '', named_actor['name'])
        aliases = {named_actor['name'], alias, alias.split()[-1]}
        present = any(re.search(r'(?<!\w)'+re.escape(value)+r'(?!\w)',_norm(passage[lower:upper]))
                      for value in aliases)
        role_action = any(_entity(o['actor'])['kind'] == 'role' and o['relation'] == request['relation']
                          for o in observations)
        if not present and role_action:
            audit.update(status='uncertain', selection_eligible=False,
                         reason='requested_named_actor_not_locally_established')
            return audit
    if not observations:
        audit.update(status='uncertain', reason='no_explicit_local_relationship_binding')
        return audit
    results=[]
    for observation in observations:
        slots={'actor':('uncertain' if observation['kind'] == 'role_shared_subject_candidate' or
                       (observation['kind'] == 'attributed_quote' and observation['relation'] is None)
                        else _compare(request['actor'],observation['actor']))}
        if request.get('recipient'):
            slots['recipient'] = _compare(request['recipient'],observation['recipient']) if observation.get('recipient') else 'uncertain'
        same_action = observation['relation']==request['relation']
        opposites = ({request['relation'], observation['relation']} in ({'accept','reject'}, {'accept','refuse'}))
        slots['relation'] = 'bound' if same_action else 'mismatch' if opposites else 'uncertain'
        observation['slots'] = slots
        results.append('mismatch' if 'mismatch' in slots.values() else 'bound' if all(v=='bound' for v in slots.values()) else 'uncertain')
    # Mixed units are not a proof that every selected claim belongs to one actor.
    if all(r=='mismatch' for r in results):
        audit.update(status='mismatch', reason='explicit_local_actor_or_recipient_mismatch')
    elif all(r=='bound' for r in results):
        audit.update(status='bound', reason='recognized_local_slots_bound_not_semantic_entailment')
    else:
        audit.update(status='uncertain', reason='mixed_or_unresolved_local_relationship_slots')
    return audit
