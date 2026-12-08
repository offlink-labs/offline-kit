"""Bounded, exact-text windows for selected documents and model evidence.

Ranking is a retrieval hint, never a claim that a passage answers a question.
No source is widened and no runtime/model setting is changed.
"""
import ast
import math
import re

STOP = frozenset('what which who where when why how does do did is are was were the a an of in to for and by with from on at it its this that can i we you my please according about say has have many should mr mrs as s described reported stated specified mention mentions provide provides say says actually whose use uses'.split())


def causal_question(question):
    return bool(re.search(r'\bwhy\b|\b(?:what|which)\s+(?:is\s+the\s+)?(?:reason|cause|purpose)\b', question, re.I))


def causal_weight(text):
    # Ranking cues only: neither a cue nor lexical overlap proves causation.
    if re.search(r'\b(?:because|due to|owing to)\b|\bnot\b[^.!?;]{0,100}\benough to\b', text, re.I):
        return 3
    if re.search(r'\b(?:in order to|so that|as a result|considering|therefore|hence)\b', text, re.I):
        return 1.25
    return 1


def causal_terms(text):
    # Keep this modest inflection expansion local to causal retrieval. It does
    # not rewrite source text or affect the normal factual-query ranker.
    return {word[:-3] if word.endswith('ing') and len(word) >= 8 else word
            for word in words(text)}


def retrieval_terms(text):
    """Conservative inflection hints for prose ranking, never evidence checks."""
    result = set()
    for word in words(text):
        if len(word) >= 7 and word.endswith('ing'):
            word = word[:-3]
        elif len(word) >= 6 and word.endswith('ed'):
            word = word[:-2]
        if len(word) >= 4 and word.endswith('e'):
            word = word[:-1]
        result.add(word)
    return result


def attributed_subject(question, text):
    subject = re.search(r'\b[Ww]hy\s+(?:does|did|do|would|will|can|could|should)\s+((?:(?:Mr|Mrs|Ms|Dr)\.\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b', question)
    subjects = [subject[1]] if subject else []
    role = re.search(r'\bwhy\s+(?:does|did|do|would|will|can|could|should)\s+((?:the|a|an|our|their)\s+[\w -]+)', question, re.I)
    if role:
        # A role is not known from a dictionary. Try bounded question prefixes,
        # requiring the identical phrase next to an explicit speech verb in the
        # source. This distinguishes the actor's account from advice about them.
        tokens = role[1].split()
        subjects.extend(' '.join(tokens[:length]) for length in range(2, min(5, len(tokens))+1))
    speech = r'(?:said|says|replied|explained|answered|declared|remarked|cried|asked)'
    for actor in subjects:
        name = r'\s+'.join(re.escape(word) for word in actor.split())
        if re.search(r'\b'+speech+r'\s+'+name+r'\b|\b'+name+r'\s+'+speech+r'\b', text, re.I):
            return True
    return False


def possessive_advice_attribution(question, text):
    """Rank explicit role-attributed advice for a possessive-role query.

    Pronoun ownership is a retrieval hypothesis, not resolved coreference.
    A role mention alone or advice spoken by somebody else is insufficient.
    """
    person = r'(?:(?:Mr|Mrs|Ms|Dr)\.\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?'
    query = re.match(r'(?i:why\s+(?:does|did|do|would|will|can|could|should)\s+)'
                     r'('+person+r")[’']s\s+([\w-]+(?:\s+[\w-]+){0,2}?)\s+"
                     r'(?i:advise|warn|caution)\s+(?i:her|him|them)\b', question)
    if not query:
        return False
    role = r'\s+'.join(re.escape(word) for word in query[2].split())
    owner = r'\s+'.join(re.escape(word) for word in query[1].split())
    actor = r'(?:(?:her|his|their)|'+owner+r"[’']s)\s+"+role
    speech = r'(?:said|says|replied|explained|answered|declared|remarked|cried)'
    attributed = r'(?:\b'+speech+r'\s+'+actor+r'\b|\b'+actor+r'\s+'+speech+r'\b)'
    direct_advice = r'\b(?:let\s+me|I(?:\s+would)?)\s+(?:advise|warn|caution)\s+you\b'
    for paragraph in re.split(r'\n\s*\n', text):
        # Bind the advice to the quoted speech following this attribution,
        # rather than borrowing another speaker's sentence elsewhere nearby.
        for match in re.finditer(attributed+r'\s*[,;:]?\s*[“"]([^”"]+)[”"]', paragraph, re.I):
            if re.search(direct_advice, match[1], re.I):
                return True
    return False


def advice_attribution(question, text):
    """Identify an explicit queried adviser-to-recipient relation as a rank cue.

    Names/roles come only from the question. A matching surname, another speaker
    or advice to a different recipient is not this relation. The caller retains
    the complete contiguous attribution/reason context within its normal budget.
    """
    person = r'(?:(?:Mr|Mrs|Ms|Dr)\.\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?'
    role_word = r'(?!(?i:not|to|against|about|before|after|because)\b)[\w-]+'
    role = r'(?i:the|a|an)\s+'+role_word+r'(?:\s+'+role_word+r'){0,2}'
    match = re.match(r'(?i:why\s+(?:does|did|do|would|will|can|could|should)\s+)'
                     r'('+person+'|'+role+r')\s+(?i:advise|warn|caution)\s+'
                     r'('+person+'|'+role+r')\b', question)
    if not match:
        return possessive_advice_attribution(question, text)
    actor, recipient = (r'\s+'.join(re.escape(word) for word in group.split())
                        for group in match.groups())
    relation = r'(?:advice|advis(?:e[sd]?|ing)|warn(?:ing|ed|s)?|caution(?:ed|s)?)'
    return bool(re.search(r'\b'+actor+r"(?:['’]s)?\s+(?:(?:had|has|then)\s+)?"
                          +relation+r'\s+(?:to\s+)?'+recipient+r'\b', text, re.I))


def words(text):
    result = set()
    for token in re.findall(r'[^\W_]+', text):
        word = token.casefold()
        word = {'initialized':'init', 'initializes':'init', 'initialization':'init',
                'gradient':'grad', 'gradients':'grad', 'nonlinear':'nonlin'}.get(word, word)
        if len(word) > 8 and word.endswith('ness'):
            word = word[:-4]
        if word in STOP:
            continue
        if len(word)>3 and word.endswith('ies'):
            word = word[:-3]+'y'
        elif len(word)>3 and word.endswith('s') and not word.endswith(('ss','us','is')):
            word = word[:-1]
        if word:
            result.add(word)
    return result


def blocks(text, path=''):
    # Parse code as text only. Preserve whole function bodies and indentation.
    if path.endswith('.py'):
        try:
            tree = ast.parse(text)
            lines = text.splitlines(keepends=True)
            result = []
            def visit(nodes, owners=()):
                for node in nodes:
                    if isinstance(node, ast.ClassDef):
                        # Preserve the original class declaration. Do not infer
                        # inheritance or combine unrelated methods with one name.
                        header = ''.join(lines[node.lineno-1:node.body[0].lineno-1]).rstrip()
                        visit(node.body, (*owners, header))
                    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        first = min([node.lineno]+[d.lineno for d in node.decorator_list])-1
                        body = ''.join(lines[first:node.end_lineno]).rstrip()
                        result.append('\n'.join((*owners,body)))
            visit(tree.body)
            return result
        except (SyntaxError, ValueError):
            pass
    if path.endswith('.pdf'):
        units = []
        for page in re.split(r'(?m)(?=^\[page \d+\])', text):
            # A named PDF table has a two-dimensional association which plain
            # extracted lines cannot safely recover independently. Keep its
            # entire page (including headers, units and notes) as one exact
            # unit. Oversized pages are rejected by the caller's normal budget;
            # never offer isolated numeric rows as substitute evidence.
            if re.search(r'(?im)^[ \t]*Table[ \t]+\d+[A-Za-z]?(?:[ \t]*[:.][^\n]*)?[ \t]*$', page):
                units.append(page.strip())
                continue
            start = None
            heading = None
            previous = ''
            for line in re.finditer(r'[^\n]+(?:\n|$)|\n', page):
                value = line.group().strip()
                if not value or re.fullmatch(r'\[page \d+\]', value):
                    start = None
                    if value: heading = None
                    previous = ''
                    continue
                continuation = start is not None and value[0].islower() and not re.search(r'[.!?][”"\']?$', previous)
                if not continuation:
                    start = line.start()
                    if value.endswith(':'): heading = start
                    prefix = page[heading:page.find('\n', heading)].strip()+'\n' if heading is not None and heading != start else ''
                    units.append(prefix+page[start:line.end()].rstrip())
                else:
                    prefix = page[heading:page.find('\n', heading)].strip()+'\n' if heading is not None and heading != start else ''
                    units[-1] = prefix+page[start:line.end()].rstrip()
                previous = value
        return units
    # Blank-line blocks preserve table headers, lists, and prose qualifications.
    return [m.group().strip() for m in re.finditer(r'\S.*?(?=\n\s*\n|\Z)', text, re.S)]


def ranked_windows(text, question, limit, path='', *, byte_limit=False):
    """Rank complete blocks; do not clip oversized blocks to make them fit."""
    units = blocks(text, path)
    causal = (len(text) > 6000 and not path.endswith(('.py', '.pdf', '.html'))
              and causal_question(question))
    if len(text) > 6000 and not path.endswith(('.py', '.pdf', '.html')):
        contextual = []
        cursor = 0
        previous_start = None
        context_starts = []
        for unit in units:
            start = text.find(unit, cursor)
            if start < 0:
                continue
            # Replies can put the reason in one paragraph and identify the
            # speakers in the next. For reason questions retain exact adjacent
            # paragraphs, not a fabricated attribution or an expanded scope.
            boundary = bool(re.match(r'(?:#{1,6}\s|\[|CHAPTER\b|Chapter\b|\|)', unit))
            if causal:
                if boundary:
                    context_starts = []
                else:
                    # A question and its unnamed reply may be separated from
                    # attribution by another short turn. Keep at most four
                    # original paragraphs, always within the caller's limit.
                    for context_start in reversed(context_starts[-3:]):
                        context = text[context_start:start+len(unit)]
                        if (len(context.encode()) if byte_limit else len(context)) > limit:
                            break
                        contextual.append(context)
                    context_starts.append(start)
            elif previous_start is not None and not boundary and (
                    re.match(r'[“\"\']?(?:This|That|He|She|They|His|Her|Their)\b', unit) or
                    (re.match(r'[“\"]', unit) and (
                        re.search(r'\b(?:said|replied|answered|asked|cried)\s+(?:she|he|they)\b', unit, re.I) or
                        # A speaker may be introduced immediately before the
                        # quote, separated by a paragraph break. This preserves
                        # exact context; it does not resolve the speaker itself.
                        re.search(r'\b(?:said|replied|answered|asked|cried)\b[^!?]{0,120}'
                                  r'(?:--|[—–:]|:--)\s*$', text[previous_start:start], re.I)))):
                context = text[previous_start:start+len(unit)]
                if (len(context.encode()) if byte_limit else len(context)) <= limit:
                    contextual.append(context)
            contextual.append(unit)
            previous_start = None if boundary else start
            cursor = start+len(unit)
        units = contextual
    if not path.endswith(('.py', '.pdf', '.html')):
        expanded = []
        for unit in units:
            size = len(unit.encode()) if byte_limit else len(unit)
            if size <= limit or '|' in unit or '\n#' in unit:
                expanded.append(unit)
                continue
            if causal_question(question):
                # An oversized causal paragraph may qualify or reject an
                # apparent reason later in the same paragraph. Never surface
                # only its opening claim when the complete unit cannot fit.
                continue
            # Long prose may be split only at complete sentences. Abbreviations
            # and conditional follow-on sentences stay attached.
            boundaries = [0] + [m.end() for m in re.finditer(r'[.!?][”\"\']?\s+', unit)
                                if not re.search(r'\b(?:Mr|Mrs|Ms|Dr|St|vs|etc)\.$', unit[:m.start()+1])]
            boundaries.append(len(unit))
            sentences = [unit[a:b].strip() for a,b in zip(boundaries,boundaries[1:]) if unit[a:b].strip()]
            for i, sentence in enumerate(sentences):
                end = i+1
                while end<len(sentences) and re.match(r'(?:However|But|Except|Unless|Only|Otherwise|This|That|It|They|These|Those)\b', sentences[end], re.I):
                    end += 1
                # A contiguous source slice preserves whitespace and provenance.
                start = unit.find(sentence)
                last = unit.find(sentences[end-1], start) + len(sentences[end-1])
                expanded.append(unit[start:last])
        units = expanded
    # Markdown often mixes separate project examples and code terminology.
    # Preserve its established exact-token ranking; prose inflections must not
    # promote a different example merely because 'trains' resembles 'training'.
    term_set = (causal_terms if causal else words) if path.endswith(('.md', '.py', '.html')) else retrieval_terms
    terms = term_set(question)
    sets = [term_set(unit) for unit in units]
    weights = {term: 1 + math.log((len(units)+1)/(1+sum(term in s for s in sets))) for term in terms}
    ranked = []
    for index, (unit, present) in enumerate(zip(units, sets)):
        size = len(unit.encode()) if byte_limit else len(unit)
        overlap = terms & present
        if not overlap or size > limit:
            continue
        # Normalize passage length so a long unrelated paragraph cannot win
        # solely by mentioning more common query words. Typed cues rank candidate
        # evidence; they never establish a value or relax scope restrictions.
        relevance = sum(weights[t] for t in overlap) / (1 + .25*math.log1p(len(present)))
        names = {w.casefold() for w in re.findall(r'(?<![\w.])[A-Z][a-z]{2,}', question)
                 if w.casefold() not in STOP and w not in {'How','What','Which','Where','When','Why'}}
        named_overlap = names & words(unit)
        if names:
            relevance *= 1 + .25*len(named_overlap)/len(names)
        # An explicitly named activity anchors a participation question more
        # precisely than dialogue about the same people on another occasion.
        # This is literal query/source alignment only, not a reason verifier.
        activity = re.search(r'\b(?:join|participate|play)\b[^?;]{0,80}\bat\s+([\w-]+)\b', question, re.I)
        if activity and activity[1].casefold() not in STOP and re.search(r'\bat\s+'+re.escape(activity[1])+r'\b',unit,re.I):
            relevance *= 2
        if causal and (not names or len(named_overlap) >= len(names)/2):
            # A causal connector is not an occasion match. Scale its bonus by
            # coverage of the requested participants/action/context so a nearby
            # "because" cannot overpower a much closer question match.
            coverage = 1 if attributed_subject(question, unit) else len(overlap) / len(terms)
            # Negative adequacy is an explicit refusal-reason construction,
            # often expressed through pronouns rather than repeating the names
            # and action in the question. Preserve its cue strength while the
            # ordinary because-bonus remains occasion-coverage weighted.
            if re.search(r'\bnot\s+(?!(?:quite|nearly|yet|almost|just|even)\b)[a-z-]+\s+enough to\b',unit,re.I):
                coverage = 1
            relevance *= 1 + (causal_weight(unit) - 1) * coverage
        if causal and attributed_subject(question, unit):
            relevance *= 1.5
        # A queried role is a stronger retrieval anchor than other participants
        # mentioned in a speech question. Presence is still only a rank cue;
        # selection must establish the actual speaker/action/occasion.
        speaker_role = re.match(
            r'(?:what|why|how|when|where)\s+(?:did|does|do)\s+(?:the|a|an)\s+'
            r'([\w -]{1,60}?)\s+(?:say|tell|ask|reply|answer|advise|request|promise)\b',
            question, re.I)
        if speaker_role:
            role_terms = term_set(speaker_role[1])
            if role_terms and role_terms <= present:
                relevance *= 1.5
        advice_relation = causal and advice_attribution(question, unit)
        if advice_relation:
            relevance *= 3
        if causal:
            # Extra turns are eligible for attribution, but should not win just
            # by accumulating unrelated mentions of the same participants.
            relevance /= 1 + .35*max(0, len(re.split(r'\n\s*\n', unit))-2)
        quantity = r'(?:\d+(?:[.,]\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|hundred|thousand|million)'
        amount_cue = False
        if re.search(r'\b(?:income|salary|earnings|money|annual|yearly|amount|inheritance|fortune)\b', question, re.I):
            if re.search(r'\b'+quantity+r'\b(?:[\w, -]+\s+)?(?:pounds|dollars|euros|a year|per year|per annum)\b', unit, re.I):
                amount_cue = True
                relevance *= 1.6
        count = re.search(r'\bhow many\s+([\w-]+)', question, re.I)
        if count and re.search(r'\b'+quantity+r'(?:[ -]'+quantity+r')*\s+'+re.escape(count[1])+r'\b', unit, re.I):
            relevance *= 2
            if re.search(r'\b(?:might|hoped|hope|wish|wished|could|would)\b', unit, re.I) and not re.search(r'\b(?:might|hope|wish|could|would)\b', question, re.I):
                relevance *= .5
        named_amount = bool(named_overlap) if re.search(r'\b(?:income|salary|earnings|money|annual|yearly|amount|inheritance|fortune)\b', question, re.I) else False
        score = (advice_relation, named_amount, amount_cue, relevance, len(overlap), -size)
        ranked.append((score, -index, unit))
    return [row[2] for row in sorted(ranked, reverse=True)]


def pack_passage(text, question, limit, path=''):
    if len(text.encode()) <= limit:
        return text
    candidates = ranked_windows(text, question, limit, path, byte_limit=True)
    return candidates[0] if candidates else None
