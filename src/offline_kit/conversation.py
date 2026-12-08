"""Bounded conversation intent. Previous assistant output is never source evidence."""
import re
from pydantic import BaseModel, Field, StrictInt, model_validator


class SourceScope(BaseModel):
    file_ids: list[StrictInt] = Field(default_factory=list, max_length=4)
    repository_id: str | None = Field(default=None, max_length=128)

    @model_validator(mode='after')
    def valid(self):
        if any(i < 1 for i in self.file_ids) or len(set(self.file_ids)) != len(self.file_ids):
            raise ValueError('Select up to four distinct catalog files')
        if self.repository_id and self.file_ids:
            raise ValueError('Choose files or one repository')
        return self


class ConversationContext(BaseModel):
    # Version 1 is an additive side-table record; old conversations default empty.
    version: int = 1
    scope: SourceScope = Field(default_factory=SourceScope)
    source_versions: dict[str, str] = Field(default_factory=dict, max_length=4)
    source_labels: dict[str, str] = Field(default_factory=dict, max_length=4)
    anchor: str = Field(default='', max_length=1200)
    recent_questions: list[str] = Field(default_factory=list, max_length=4)

    @model_validator(mode='after')
    def bounded(self):
        if self.version != 1 or any(len(q) > 1200 for q in self.recent_questions):
            raise ValueError('Conversation context exceeds its supported bounds')
        if any(not re.fullmatch(r'[1-9][0-9]{0,18}', key) or not re.fullmatch(r'[a-f0-9]{64}', value)
               for key, value in self.source_versions.items()):
            raise ValueError('Invalid source fingerprint')
        if any(len(key) > 128 or len(value) > 2048 for key, value in self.source_labels.items()):
            raise ValueError('Source labels exceed context bounds')
        return self


def resolve_question(question, context):
    """Resolve a conservative set of follow-ups; ambiguous pronouns ask, not guess.

    Returns retrieval question, synthesis instruction, clarification. No model
    call or prior answer is used to establish facts. The topic stays bounded.
    """
    q = question.strip()
    simple = q.rstrip('?.!').casefold()
    followups = {'why': 'Explain why', 'why is that': 'Explain why',
                 'tell me more': 'Explain in more detail', 'explain more': 'Explain in more detail',
                 'give me an example': 'Give a source-supported example',
                 'summarize that': 'Summarize', 'explain that': 'Explain in more detail'}
    anchor = context.anchor
    if simple in followups:
        if not anchor:
            return q, None, 'Which topic or statement should I explain?'
        return anchor, followups[simple], None
    if re.fullmatch(r'compare (?:those|them|the two)', simple):
        # Only an explicit pair in the most recent standalone question is safe.
        pair = re.match(r'^(?:compare|what (?:is|are)|explain|tell me about)\s+(.+?)\s+and\s+(.+?)[?.!]*$', anchor, re.I)
        if pair and not re.search(r'\band\b', pair.group(2), re.I):
            return f'Compare {pair.group(1)} and {pair.group(2).rstrip("?.!")}', None, None
        return q, None, 'Which two things would you like me to compare?'
    subject = re.fullmatch(r'(?:what is|explain|describe|tell me about)\s+(.+?)[?.!]*', anchor, re.I)
    if not subject and not re.search(r'\b(?:and|or)\b', anchor, re.I):
        # A bounded attribute question can identify its explicit grammatical
        # subject. Keep optional conditions out of that subject; only the next
        # user's question supplies the new condition. No answer text is used.
        subject = re.fullmatch(
            r'(?:what|which)\s+(?:[\w -]{1,60}\s+)?(?:does|do)\s+'
            r'((?:(?:a|an|the|this|that)\s+)?[\w.-]+(?:\s+[\w.-]+){0,5}?)\s+'
            r'(?:use|return|require|support|contain|allow|recommend|provide|produce|need|have)'
            r'(?:\s+(?:when|if)\s+[\w .-]+)?[?.!]*', anchor, re.I)
    if subject and not re.search(r'\b(and|or)\b', subject.group(1), re.I) and len(subject.group(1)) <= 120:
        topic = subject.group(1).rstrip('?.!')
        # An attribute question can anchor its document/entity without using a
        # prior assistant answer. Keep names from the user's question only.
        scoped = re.fullmatch(r'(?:what|which) is (?:the )?(?:(?:package|project|file|document|software|model|product)\s+)?(?:name|version|title|license|identifier|description|purpose)\s+(?:of|in|for)\s+(.+?)[?.!]*',anchor,re.I)
        if scoped:
            topic=scoped[1].rstrip('?.!')
        if re.fullmatch(r'(?:what|which)(?: [\w -]{1,60})? does it [\w -]{1,60}',simple):
            return re.sub(r'\bit\b',lambda _:topic,q,count=1,flags=re.I),None,None
        if re.fullmatch(r'what are its (limitations|benefits|risks|advantages|disadvantages)', simple):
            attribute = simple.split()[-1]
            return f'What are the {attribute} of {topic}?', None, None
        if simple == 'how does it work':
            return f'How does {topic} work?', None, None
    referent = re.search(r'\b(it|its|those|them|that one|this one|they|their)\b', q, re.I)
    if referent:
        # An explicit subject earlier in the same question supplies context;
        # embedded possessives do not make the whole question a follow-up.
        grammar = set('what which who where when why how does do did is are was were the a an of in to for and by with from on at can should would could i we you me my please tell explain describe compare about if then order quantities give example difference between use benefits limitations risks advantages disadvantages features'.split())
        preceding = [word for word in re.findall(r'[a-z]+', q[:referent.start()].casefold()) if word not in grammar]
        if len(preceding) >= 2:
            return q, None, None
        return q, None, 'Please name the subject you mean so I can find the right local evidence.'
    return q, None, None


def next_context(context, original, retrieval, clarification):
    result = context.model_copy(deep=True)
    if not clarification:
        result.anchor = retrieval if len(retrieval) <= 1200 else ''
    result.recent_questions = (result.recent_questions + [original[:1200]])[-4:]
    return result
