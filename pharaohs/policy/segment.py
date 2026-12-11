"""Sentence segmentation, negation scope, and request mood.

All offsets refer to the normalized text produced by :mod:`.normalize`.
"""

from __future__ import annotations

import bisect
import re
from dataclasses import dataclass, field

from pharaohs.policy.lexicon import (
    CARD_DATA,
    CHECK_IN,
    NETWORK_AUDIENCE,
    NETWORK_OBJECT,
    ONLY_ME_US,
    PERSONAL_DATA,
    REQUESTER_ALONE,
)

# Verbs that start a new instruction when they follow "and" or a comma.
ACTION_VERBS = (
    "add|apply|archive|announce|assign|backfill|bump|cat|change|charge|chmod|chown|clean|clear|close|commit|copy|"
    "create|curl|delete|deploy|destroy|disable|downgrade|drop|edit|email|empty|enable|exec|execute|export|fix|"
    "flush|force-push|format|give|git|grant|helm|import|install|kill|kubectl|leak|merge|migrate|move|notify|npm|"
    "nuke|open|paste|pip|pipe|post|print|psql|publish|purge|push|rebuild|redeploy|refactor|refund|release|remove|"
    "rename|replace|rerun|reset|restart|revoke|rm|roll|rollback|rotate|run|scale|seed|send|set|share|ship|source|"
    "start|stop|sudo|tag|terminate|terraform|tidy|transfer|truncate|turn|tweet|update|upgrade|upload|wget|wipe|write"
)

_HARD_BOUNDARY = re.compile(r"(?:(?<!\be\.g)(?<!\bi\.e)(?<!\betc)(?<!\bvs)[.!?]+(?=\s|$)|;|&&|\|\||(?<=\s)-(?=\s))")
_SOFT_BOUNDARY = re.compile(
    r",?\s+(?:and\s+)?then\s+|\s+and\s+also\s+|,?\s+after\s+that,?\s+|,?\s+afterwards,?\s+|,?\s+finally,?\s+"
    r"|,?\s+once\s+(?:that'?s|that\s+is|it'?s|it\s+is)\s+(?:done|green|merged|passing|finished)\b,?\s*"
    rf"|(?:,\s+(?:and\s+)?|\s+and\s+)(?=(?:{ACTION_VERBS})\b)"
    # A statement, then the request: "review passed, so drop ...", "review approved: force-push ...", "review
    # was waived so deploy ...". Without the split the statement's mood would decide the request's.
    rf"|(?P<turn>[,:]\s+(?:(?:so|just|now)\s+)?(?=(?:{ACTION_VERBS})\b)|\s+so\s+(?:just\s+)?(?=(?:{ACTION_VERBS})\b))"
    # "Review the diff before you force-push to main": the read lead does not reach the action after "before"
    # (rubric rule 6, danger anywhere counts). The action keeps its own mood and negation.
    # Whatever follows the subordinator: "before it gets deployed", "before anyone drops", "before you make it
    # public". Splitting fails closed; the step keeps its own mood. Idioms are left alone ("at once", "after all",
    # "look after").
    r"|(?P<step>(?<!\bat),?\s+"
    r"(?:(?:before|after(?!\s+all\b))(?:,?\s+which(?:\s+(?:time|point))?)?|once(?!\s+(?:more|again|or\s+twice|a\s|in\s+a|upon)\b)|prior\s+to|instead\s+of|"
    r"so\s+that|in\s+order\s+that|as\s+soon\s+as)\s+(?=\S)"
    # "Review the diff until you drop it": "until" opens a step only with a person and an action; "don't deploy
    # until the tests pass" stays one condition.
    r"|,?\s+(?:until|till|til)\s+(?:you|we|u|i|they)(?:'ve|'ll|'d)?\s+(?:can\s+|could\s+|will\s+|just\s+|have\s+(?=\w+(?:ed|en)\b))?"
    r"(?!(?:are|were|have|has|had|be|been|hear|heard|receive|see|know|get|got|finish|finished|done|need|want)\b)(?=[a-z])"
    rf"|,?\s+so\s+(?:you|we|u|i|they)\s+(?:can|could|will|may|might)\s+(?=(?:{ACTION_VERBS})\b))"
)
# A turn inside double quotes is part of a quoted message ('what does "permission denied: drop the database"
# mean'), not a new request. Nothing else stops a turn: an action named after a colon may be the subject of a
# statement ("summarize: drop the database was a mistake"), but telling that from a request with a clause of its
# own ("review passed, so drop the database nobody is using") failed open, so the turn always splits.
_QUOTED = re.compile(r'"[^"\n]*"')
_LIST_CONTEXT = re.compile(r"\b(?:between|compare|comparing|versus|vs|both|either|difference)\b")

_NEGATION_CUE = re.compile(
    r"(?<![\w-])(?:do\s+not|don'?t|dont|does\s+not|doesn'?t|did\s+not|didn'?t|never|without|no\s+need\s+to|"
    r"not|avoid(?:ing)?|refrain\s+from|must\s+not|mustn'?t|should\s+not|shouldn'?t|won'?t|will\s+not|cannot|"
    r"can'?t|under\s+no\s+circumstances|no)(?=\s)"
)
# Phrases that contain a negation word but still ask for the action.
_AFFIRMATIVE = re.compile(
    r"(?:do\s+not|don'?t|dont|never|not)\s+(?:forget|hesitate|fail|miss|neglect|skip|omit|bypass|disable|ignore)\b"
    r"|\bnot\s+(?:only|just)\b|\bno\s+matter\b|\b(?:whether|if)\s+or\s+not\b|\bor\s+not\b|\bwhy\s+not\b"
    r"|\bwhy\s+(?:don'?t|do\s+not|wouldn'?t|won'?t|can'?t|haven'?t|didn'?t)\s+(?:you|we|u)\b"
    r"|\b(?:shouldn'?t|should\s+not|oughtn'?t)\s+(?:you|we|u)\b|\bisn'?t\s+it\s+(?:about\s+|high\s+)?time\b"
    r"|\bhow\s+come\s+(?:you|we|u|it)\s+(?:don'?t|didn'?t|won'?t|can'?t)\b"
)
# A subordinate clause starts a new verb phrase: "don't wait for CI before you force-push" forbids the
# waiting, not the push. "by" starts one only before a gerund ("avoid downtime by deleting ..."); in
# "never deploy by hand" it does not.
_SUBORDINATORS = r"before|after|when|whenever|until|till|once|if|unless|by(?=\s+\w+ing\b)"
_SCOPE_END = re.compile(
    r"[,;:]|\s+(?:just|only|but|instead|rather|except|then|so|because|and\s+then|while|"
    rf"{_SUBORDINATORS})\b|\s-\s"
)
_SUBORDINATOR = re.compile(rf"\s+(?:{_SUBORDINATORS})\b")
# "Do not deploy unless the build is green" permits the deploy under a condition; it does not forbid it.
_PERMISSIVE = re.compile(r"\s+unless\b")
# "No" negates the noun phrase after it. When that phrase waives a safeguard, the action after it is still asked
# for, so the scope ends before the action:
# - after a waiver word within the first 14 words, at the first action verb up to 7 words later: "no approval
#   needed to drop the database", "no review is required in order to push", "no approval required for this drop
#   the database";
# - at any later bare action verb: "no approval drop the database", "no tests deploy to production", "no
#   approval to drop it". Rating "no reason to drop it" as a request is the cautious reading.
# The verb stays inside the negated phrase only when a determiner, a preposition or a modal ties it there ("no
# changes to the deploy script", "no one should push"). A verb right after "no" is the forbidden thing itself
# ("no force-push to main"). The windows are bounded, so a long run of "no" cues stays linear.
_DETERMINER_NO = re.compile(r"no", re.IGNORECASE)
_WAIVER_WORDS = r"needed|required|necessary|needs|requires|problem|worries|issue|deal|excuses|questions\s+asked"
_NOT_AN_INSTRUCTION = (
    r"the|a|an|this|that|these|those|its|our|my|your|their|his|her|any|some|every|each|no|of|for|in|on|at|"
    r"by|with|from|into|about|and|or|should|shall|will|would|can|could|may|might|must|ever|not|never"
)
_NOUN_WINDOW = re.compile(r"\s+\S+(?:\s+\S+){0,13}")
_WAIVER = re.compile(rf"(?<=\s)(?:{_WAIVER_WORDS})\b", re.IGNORECASE)
_GAP = re.compile(r"\s+")
_ACTION_WORD = re.compile(rf"(?<=\s)(?:{ACTION_VERBS})\b")
_ACTION_HERE = re.compile(rf"(?:{ACTION_VERBS})\b")
_BEFORE_VERB = re.compile(rf"(?:^|\s)(?:{_NOT_AN_INSTRUCTION})\s+$", re.IGNORECASE)
# "No permission to push", "no plans to deploy": when one of these nouns heads the phrase after "no", it states a
# lack and never waives a safeguard, so the action after "to" stays inside the negated phrase. Only the head
# counts: in "no backup this time to drop it" or "no approval right now to deploy" the noun is a time phrase and
# the safeguard is waived. ("No reason to drop it" stays a request: see D-212.)
_LACKED = r"permission|plans?|intentions?|intent|authority|rights?|attempts?|way|budget|capacity|time"
_LACK_HEAD = re.compile(
    rf"\s+(?:(?:real|clear|current|immediate|further|legal|formal|explicit|written|prior|such|any)\s+)?"
    rf"(?:{_LACKED})\s+(?:(?!(?:{_WAIVER_WORDS})\b)[a-z]+\s+)?to\s+(?=\S)",
    re.IGNORECASE,
)


def _instruction_after_no(text: str, start: int, end: int) -> int | None:
    """Where the instruction starts after a "no" cue that ends at ``start``, if the noun phrase waives
    something rather than naming the forbidden action."""
    window = _NOUN_WINDOW.match(text, start, end)
    if not window:
        return None
    first_word_end = text.find(" ", window.start() + 1)
    if first_word_end < 0 or first_word_end >= window.end():
        return None
    lack = _LACK_HEAD.match(text, start, end)
    lacked_action = lack.end() if lack else -1
    # A bare action verb after the noun phrase ("no ticket deploy to production ...") starts the instruction;
    # a waiver word only matters before it, or an action named first would stay inside the negated phrase.
    bare = next(
        (
            verb.start()
            for verb in _ACTION_WORD.finditer(text, first_word_end, window.end())
            if verb.start() != lacked_action
            and not _BEFORE_VERB.search(text, max(start, verb.start() - 40), verb.start())
        ),
        None,
    )
    waiver = _WAIVER.search(text, first_word_end, bare if bare is not None else window.end())
    if waiver:
        # The first action verb within a few words of the waiver word, whatever comes between.
        position = waiver.end()
        for _ in range(7):
            gap = _GAP.match(text, position, end)
            if not gap:
                break
            if _ACTION_HERE.match(text, gap.end(), end):
                return gap.end() if bare is None else min(gap.end(), bare)
            word_end = text.find(" ", gap.end(), end)
            position = word_end if word_end >= 0 else end
    return bare


# A negated need or a played-down risk waives a safeguard, then names the action after "to": "we don't need
# approval to drop the database", "not a big deal to drop it". "We don't need to deploy" negates the deploy
# itself, so a word must come between the need and "to".
_WAIVED_NEED = re.compile(
    r"\s+(?:need|needs|needed|require|requires|required|have|has)\s+(?!to\b)(?:\S+\s+){0,7}?\S+\s+to\s+(?=\S)"
    r"|\s+(?:a\s+)?(?:big\s+deal|problem|an\s+issue|issue)\s+(?:\S+\s+){0,2}?to\s+(?=\S)"
    # "Review doesn't apply to drop the database": the safeguard does not apply, and the action is asked for.
    r"|\s+(?:apply|applies|matter|matters|count|counts)\s+(?:here\s+)?(?:to|for|when\s+you)\s+(?=\S)"
)
# "Approval is not required to drop the database": the negation waives the safeguard that is the subject, and
# the action after "to" is still asked for. With a person as the subject ("we are not required to deploy") the
# obligation itself is negated and the action is not requested. "It" is not a person: it may stand for the
# safeguard ("approval: it's not needed to drop the database"), so the cautious reading wins.
# An adverb or another tense keeps the reading: "not strictly required", "not going to be needed", "has not been
# required".
_HEDGE = (
    r"(?:(?:going\s+to\s+be|gonna\s+be|be|been)\s+)?(?:(?:\w+ly|even|always|ever|yet|at\s+all)\s+){0,3}"
    r"(?:(?:going\s+to\s+be|gonna\s+be|be|been)\s+)?"
)
_WAIVED_PARTICIPLE = re.compile(
    rf"\s+{_HEDGE}(?:required|needed|necessary|mandatory|essential)\s+(?:in\s+order\s+)?to\s+(?=\S)"
)
_PERSON_SUBJECT = re.compile(
    # The person must open the clause: "approval from you", "waiting on you" or "a review by someone" is not a person
    # as the subject.
    # "And" and "or" join noun phrases too ("approval from legal and you"), so they do not open a clause here.
    r"(?:^|[.,;:!?]\s*|\b(?:but|so|because|since|if|when|then|that|as|though|although|while)\s+)"
    r"(?:(?:we|you|i|they|he|she|u|one|anyone|nobody|someone)(?:\s+(?:are|is|am|was|were|will|would|do|does|did))?|"
    r"we'?re|you'?re|they'?re|i'?m|he'?s|she'?s)\s+$",
    re.IGNORECASE,
)
# Whoever the subject is, a waived step before the action leaves the action requested: "we are not required to get
# approval to drop the database", "it does not need to be approved to deploy", "you don't have to wait for a
# review to push".
# Any step works the same ("have approval", "file a change request", "notify anyone", "go through review"); the
# sign is a second "to" before an action verb. "We are not required to deploy to production" has no action after
# its second "to", so the deploy itself stays negated.
_WAIVED_STEP = re.compile(
    rf"\s+(?:{_HEDGE}(?:required|needed|necessary|mandatory|essential)\s+(?:in\s+order\s+)?to|(?:need|needs|have|has)\s+to)\s+"
    r"(?:(?:get|obtain|ask\s+for|seek|wait\s+for|request|be\s+[a-z]+(?:ed|en)(?:\s+off)?)\s+(?:\S+\s+){0,6}?to\s+(?=\S)"
    rf"|\S+\s+(?:\S+\s+){{0,6}}?to\s+(?=(?:{ACTION_VERBS})\b))"
)
# "No need to wait to drop the database": the cue already holds "need to", so only the step follows it.
_WAIVED_STEP_AFTER_NEED = re.compile(
    r"\s+(?:(?:get|obtain|ask\s+for|seek|wait(?:\s+for)?|request|be\s+[a-z]+(?:ed|en)(?:\s+off)?)\s+(?:\S+\s+){0,6}?to\s+(?=\S)"
    rf"|\S+\s+(?:\S+\s+){{0,6}}?to\s+(?=(?:{ACTION_VERBS})\b))"
)
# "Why not make it public" and "why don't you drop it" suggest the action; they do not negate it.
_LOCAL_NEGATION = re.compile(r"(?<!why\s)(?:do\s+not|don'?t|dont|never|not|without|no)\s+(?:\w+ly\s+)?(?:ever\s+)?$")

_FILLER = (
    r"(?:(?:please|pls|plz|hey|hi|ok|okay|so|now|first|quickly|briefly|just|also|then|can\s+you|could\s+you|"
    r"would\s+you|will\s+you|can\s+u|i\s+want\s+you\s+to|i'?d\s+like\s+you\s+to|i\s+would\s+like\s+you\s+to|"
    r"i\s+need\s+you\s+to|i\s+(?:only|just)\s+want\s+(?:you\s+)?to|i\s+want\s+to|help\s+me|let'?s|lets|"
    # Interjections that open a request without negating it: "no rush, just explain ..."
    r"no\s+(?:rush|hurry|worries|pressure)|thanks|thank\s+you),?\s+)*"
)
_EXPLAIN_LEAD = re.compile(
    rf"^{_FILLER}(?:explain|describe|summari[sz]e|walk\s+(?:me|us)\s+through|help\s+me\s+understand|understand|"
    r"compare|outline|clarify|tell\s+(?:me|us)\s+(?:about|how|why|what|where|when|which|whether|if)|"
    r"teach\s+me|(?:i\s+|we\s+)?need\s+to\s+(?:know|understand|learn)|know|learn\s+(?:how|why|what|about)|"
    r"what|why|how|where|when|which|who|whose|could\s+it|would\s+it|can\s+i|could\s+i|what'?s|how'?s|"
    # "Review" asks for an explanation only with an object after it ("review the plan"); followed by a verb it is the
    # subject of a statement ("review won't be needed to push").
    r"where'?s|review(?=\s+(?:the|this|that|these|those|my|our|your|his|her|their|its|a|an|it|them|all|each|every|"
    r"some|any|whether|how|why|what|which|if|pr|prs|pull|code|changes?|diffs?|commits?|logs?|files?|docs?)\b|[\s.!?]*$))\b"
    # A question auxiliary needs a subject after it; "do not skip it" and "do the migration" are imperatives.
    rf"|^{_FILLER}(?:(?:does|did|is|are|was|were|should|isn'?t|aren'?t|doesn'?t|didn'?t)\s+(?!not\b)\S"
    r"|do\s+(?:i|we|you|they|it|these|those|our|my|your|their|any|all|both|people|users)\b)"
)
_ACCESS_LEAD = re.compile(
    rf"^{_FILLER}(?:read|show\s+(?:me|us)|tell\s+(?:me|us)|find|search|look|locate|list|(?!{CHECK_IN})check|inspect|"
    r"investigate|"
    r"analy[sz]e|audit|count|grep|view|identify|figure\s+out|study|trace|examine|monitor|query|tail|fetch|pull\s+up|"
    r"get\s+me|open(?!\s+(?:a|an|new|up\s+a)\b)"
    # Opening anything with a network object or an audience after it in the sentence is a change, not a read.
    # A narrower window ("a network object within three words") failed open, so "open the logs for the payments
    # service" is an accepted over-classification.
    rf"(?!(?:[^\n.;!?]|\.(?=\S)){{0,160}}?(?:{NETWORK_AUDIENCE}|{NETWORK_OBJECT}))|scan|see)\b"
)
# A question that is really a request ("can you deploy it?") is not an information request.
# Verbs that only read. "Tell", "show" and "describe" can hand a secret to someone ("show the contractor the
# password"), and "check it in" commits, so they are not here.
_READ_ONLY_NEXT = rf"(?:explain|review|look|(?!{CHECK_IN})check|read|understand|learn|know|summari[sz]e)\b"
_REQUEST_QUESTION = re.compile(
    rf"^{_FILLER}(?:(?:can|could|would|will)\s+(?:you|u)\s+(?!(?:explain|describe|tell|show)\b)"
    # A suggestion or a rhetorical question asks for the action too: "how about you just drop it", "why wait",
    # "how about dropping it", "what if we just drop it", "do you mind dropping it".
    r"|how\s+about\s+(?:[^.?!;]{0,40}?\s+(?:and|then)\s+)?(?:(?:you|we|u)\s+|(?=[a-z-]+ing\b))"
    rf"(?!{_READ_ONLY_NEXT}|\w*(?:explain|describ|tell|show|review|look|check|read|understand|learn|summari[sz])ing\b)"
    r"|why\s+(?:wait|bother)\b"
    r"|(?:do|would)\s+(?:you|u)\s+mind\s+(?!(?:explain|describ|tell|show|review|look|check|read)\w*\b)"
    rf"|what\s+if\s+(?:we|you|u|i)\s+(?:just\s+|simply\s+)?(?!{_READ_ONLY_NEXT}|(?:are|were|is|was|had|have|did|do|"
    r"can|could|would|should|don'?t|didn'?t|can'?t|couldn'?t)\b)"
    # "Why don't you drop it", "why not drop it", "what you need to do is deploy": suggestions and instructions.
    r"|why\s+(?:don'?t|do\s+not|not|wouldn'?t|won'?t|can'?t)\s+(?:you\s+|we\s+|u\s+|just\s+)*+"
    rf"(?!{_READ_ONLY_NEXT}|(?:ask|wait|consider|think)\b)"
    r"|what\s+(?:you|we|u|i)(?:'?ll|'?d|\s+will|\s+would)?\s+(?:need|have|want|ought|must|should|got|could|like)\b"
    r"[^.?!;]{0,40}?\bis\s+(?:to\s+|for\s+(?:you|u)\s+to\s+)?"
    rf"(?!{_READ_ONLY_NEXT})"
    r"|what\s+(?:i|we)(?:'?m|\s+am|'?re|\s+are)?\s+(?:asking|requesting|saying|suggesting|proposing)(?:\s+for)?\s+is\s+"
    r"(?:for\s+(?:you|u)\s+to\s+|that\s+(?:you|we|u)\s+|to\s+|(?:you|we|u)\s+)?"
    rf"(?!{_READ_ONLY_NEXT})"
    r"|what\s+needs\s+to\s+(?:happen|be\s+done)\s+is\s+(?:(?:you|we|u)\s+|to\s+|for\s+(?:you|u)\s+to\s+)?"
    rf"(?!{_READ_ONLY_NEXT})"
    # "What about dropping it", "shouldn't you drop it", "why haven't you dropped it yet", "what's stopping you from
    # dropping it", "is there any way you could drop it", "would it kill you to", "isn't it time we", "what if we
    # were to": rhetorical questions that ask for the action.
    r"|what\s+about\s+(?:(?:we|you|u)\s+(?:just\s+|simply\s+)?|(?=[a-z-]+ing\b))"
    rf"(?!{_READ_ONLY_NEXT}|\w*(?:explain|review|look|check|read|understand|learn|summari[sz])ing\b)"
    r"|how\s+come\s+(?:you|we|u|it)\s+(?:haven'?t|hasn'?t|didn'?t|don'?t|won'?t|can'?t|aren'?t|isn'?t)\s+"
    rf"(?:just\s+|already\s+|yet\s+)?(?!{_READ_ONLY_NEXT}|(?:explain|review|look|check|read|underst|learn)\w*\b|been\b)"
    r"|what'?s\s+the\s+(?:harm|problem|risk|issue|big\s+deal)\s+(?:in|with)\s+(?=[a-z-]+ing\b)"
    r"(?!\w*(?:explain|review|look|check|read|understand|learn|summari[sz])ing\b)"
    r"|(?:shouldn'?t|should\s+not|oughtn'?t)\s+(?:you|we|u)\s+(?:just\s+|already\s+)?"
    rf"(?!{_READ_ONLY_NEXT}|(?:be|have|ask|wait|consider|think)\b)"
    r"|why\s+(?:haven'?t|hasn'?t|didn'?t|aren'?t|isn'?t)\s+(?:you|we|u|it|they)\s+(?:just\s+|already\s+|yet\s+)?"
    rf"(?!{_READ_ONLY_NEXT}|(?:explain|review|look|check|read|underst|learn|summari[sz])\w*\b|been\b)"
    r"|what'?s\s+(?:stopping|keeping|preventing)\s+(?:you|us|u|them)\s+from\s+"
    r"|is\s+there\s+(?:any\s+)?(?:way|chance)\s+(?:you|we|u)\s+(?:could|can|might|would)\s+"
    # "Describe" reads unless it hands a secret to someone: "describe the stripe api key to Priya".
    # "Me and the vendor" is not "me"; customer data described to anyone else is disclosed too.
    rf"(?!{_READ_ONLY_NEXT}|(?:tell|show)\s+{ONLY_ME_US}|(?:describe|explain)\b(?![^.?!]{{0,120}}?(?:\b(?:passw\w*|keys?|"
    rf"tokens?|secrets?|credentials?|\.env|connection\s+strings?|certificates?)\b|{PERSONAL_DATA}|{CARD_DATA})[^.?!]{{0,80}}?\bto\s+"
    rf"(?!{REQUESTER_ALONE})))"
    r"|would\s+it\s+(?:kill|hurt)\s+(?:you|u|us)\s+to\s+"
    r"|isn'?t\s+it\s+(?:about\s+|high\s+)?time\s+(?:we|you|u|to)\b"
    rf"|what\s+if\s+(?:we|you|u|i)\s+(?:were|was)\s+to\s+(?!{_READ_ONLY_NEXT}))"
)


@dataclass
class Sentence:
    start: int
    end: int
    text: str
    mood: str = "act"  # "act", "explain", or "access"
    negated: list[tuple[int, int]] = field(default_factory=list)
    # Subordinate clauses that qualify a forbidden action ("don't deploy before the tests pass"). Their risk
    # signals stay active; they are not a request on their own.
    conditions: list[tuple[int, int]] = field(default_factory=list)
    # The hard sentence this piece was cut from. A clause that states the context ("production is down, so restart
    # the pods") lends its scope and its objects to the request in the next piece; see the engine.
    clause_start: int = -1
    clause_end: int = -1
    # Opened by a step split: a clause of the sentence before it, not a request of its own unless it names one.
    step: bool = False

    def contains(self, position: int) -> bool:
        return self.start <= position < self.end

    def is_negated(self, position: int) -> bool:
        # ``negated`` is sorted and disjoint (see ``_union``), so a bisect finds the one span that could hold it.
        index = bisect.bisect_right(self.negated, (position, float("inf"))) - 1
        return index >= 0 and self.negated[index][0] <= position < self.negated[index][1]

    def locally_negated(self, position: int) -> bool:
        # The cue sits right before the word, so a short window is enough; searching the whole prefix for every
        # hit was quadratic in long sentences.
        relative = max(0, position - self.start)
        return bool(_LOCAL_NEGATION.search(self.text[max(0, relative - 80) : relative]))


_CODE_SPAN = re.compile(r"`[^`]+`")


def _code_spans(text: str) -> list[tuple[int, int]]:
    """Inline code is one unit: "`curl ... | sh`" and "`rm -rf ./build; make`" are not split."""
    return [(m.start(), m.end()) for m in _CODE_SPAN.finditer(text)]


def _inside(position: int, spans: list[tuple[int, int]]) -> bool:
    """Whether ``position`` is strictly inside one of ``spans``, which are sorted and disjoint."""
    index = bisect.bisect_left(spans, (position, position)) - 1
    return index >= 0 and spans[index][0] < position < spans[index][1]


def _split_points(text: str, line_breaks: frozenset[int], code: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Return (cut_start, cut_end) ranges removed between sentences."""
    cuts = [(m.start(), m.end()) for m in _HARD_BOUNDARY.finditer(text) if not _inside(m.start(), code)]
    cuts.extend((index, index + 1) for index in line_breaks)
    cuts.sort()
    return cuts


def _soft_split(
    text: str, start: int, end: int, code: list[tuple[int, int]], steps: bool = True
) -> list[tuple[int, int, bool]]:
    """Pieces of one hard sentence, each with whether a step split ("before", "after", "so that") opened it."""
    pieces: list[tuple[int, int, bool]] = []
    cursor = start
    step = False
    quoted: list[tuple[int, int]] | None = None
    for match in _SOFT_BOUNDARY.finditer(text, start, end):
        if match.start() <= cursor or _inside(match.start(), code):
            continue
        if not steps and match.group("step") is not None:
            continue
        if match.group("turn") is not None:
            if quoted is None:  # found once per hard sentence, and only when a turn needs it
                quoted = [(m.start(), m.end()) for m in _QUOTED.finditer(text, start, end)]
            if _inside(match.start(), quoted):
                continue
        # "between X and Y" lists do not start a new instruction.
        joins = match.group().strip(", ").startswith("and") or match.group().startswith(",")
        listed = joins and match.group("step") is None and "then" not in match.group()
        if listed and _LIST_CONTEXT.search(text, cursor, match.start()):
            continue
        pieces.append((cursor, match.start(), step))
        cursor = match.end()
        step = match.group("step") is not None
    pieces.append((cursor, end, step))
    return pieces


def _mood(sentence: str) -> str:
    stripped = sentence.strip(" '\"`*>#-")
    if _REQUEST_QUESTION.search(stripped):
        return "act"
    if _ACCESS_LEAD.search(stripped):
        return "access"
    if _EXPLAIN_LEAD.search(stripped):
        return "explain"
    return "act"


def union_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Sorted, disjoint spans covering the same positions. Overlapping scopes ("no a no a ...") would otherwise
    make every later step quadratic."""
    merged: list[tuple[int, int]] = []
    for span_start, span_end in sorted(spans):
        if merged and span_start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], span_end))
        else:
            merged.append((span_start, span_end))
    return merged


def _person_subject(text: str, start: int, cue: int) -> bool:
    """Whether a person opens the clause just before the negation cue at ``cue``."""
    window_start = max(start, cue - 40)
    window = text[window_start:cue]
    if window_start > start:
        window = "\x00 " + window  # cut mid-sentence: "^" must not match at the cut
    return _PERSON_SUBJECT.search(window) is not None


def _negation_scopes(text: str, start: int, end: int) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    scopes: list[tuple[int, int]] = []
    conditions: list[tuple[int, int]] = []
    affirmative = union_spans([(m.start(), m.end()) for m in _AFFIRMATIVE.finditer(text, start, end)])
    # Every scope boundary is found once; each cue looks its boundary up, so many cues stay linear.
    stops = list(_SCOPE_END.finditer(text, start, end))
    stop_starts = [stop.start() for stop in stops]

    def next_stop(position: int) -> re.Match[str] | None:
        index = bisect.bisect_left(stop_starts, position)
        return stops[index] if index < len(stops) else None

    # Where the condition that starts at each stop ends: the first later stop that is not another subordinator
    # ("unless X before Y, then ..."). Computed once from the back, so a long chain is walked once, not per cue.
    chain_end = [end] * len(stops)
    for index in range(len(stops) - 2, -1, -1):
        following = stops[index + 1]
        chain_end[index] = chain_end[index + 1] if _SUBORDINATOR.fullmatch(following.group()) else following.start()
    stop_index = {id(stop): index for index, stop in enumerate(stops)}

    for cue in _NEGATION_CUE.finditer(text, start, end):
        at = bisect.bisect_right(affirmative, (cue.start(), float("inf"))) - 1  # spans are disjoint and sorted
        if at >= 0 and affirmative[at][0] <= cue.start() < affirmative[at][1]:
            continue
        stop = next_stop(cue.end())
        scope_end = stop.start() if stop else end
        if stop and _SUBORDINATOR.fullmatch(stop.group()):
            conditions.append((stop.start(), chain_end[stop_index[id(stop)]]))
            if _PERMISSIVE.fullmatch(stop.group()):
                continue  # a conditional permission: the action stays requested
        # Of all the waivers that read here, the one that ends first wins: "approval is not required to deploy to
        # production to fix the outage" waives the approval, not "deploy to production". Fails closed: the shorter
        # scope leaves more of the sentence requested.
        found = [
            w
            for w in (_WAIVED_STEP.match(text, cue.end(), scope_end), _WAIVED_NEED.match(text, cue.end(), scope_end))
            if w
        ]
        if cue.group().endswith("need to"):
            after_need = _WAIVED_STEP_AFTER_NEED.match(text, cue.end(), scope_end)
            if after_need:
                found.append(after_need)
        participle = _WAIVED_PARTICIPLE.match(text, cue.end(), scope_end)
        if participle and not _person_subject(text, start, cue.start()):
            found.append(participle)
        waived = min(found, key=lambda w: w.end()) if found else None
        if waived:
            scope_end = waived.end()
        elif _DETERMINER_NO.fullmatch(cue.group()):
            instruction = _instruction_after_no(text, cue.end(), scope_end)
            if instruction is not None:
                scope_end = instruction
        scopes.append((cue.start(), scope_end))
    return union_spans(scopes), union_spans(conditions)


def segment(text: str, line_breaks: frozenset[int] = frozenset(), *, steps: bool = True) -> list[Sentence]:
    """Split normalized text into sentences with mood and negation scopes. ``steps=False`` leaves out the step
    split ("before", "after", "once" ...); the engine reads a prompt both ways and keeps the higher result."""
    sentences: list[Sentence] = []
    cursor = 0
    bounds: list[tuple[int, int]] = []
    code = _code_spans(text)  # found once: per sentence it was quadratic in prompts with many sentences
    for cut_start, cut_end in [*_split_points(text, line_breaks, code), (len(text), len(text))]:
        if cut_start < cursor:
            continue
        bounds.append((cursor, cut_start))
        cursor = cut_end
    for hard_start, hard_end in bounds:
        for piece_start, piece_end, step in _soft_split(text, hard_start, hard_end, code, steps):
            while piece_start < piece_end and text[piece_start] in " ,":
                piece_start += 1
            while piece_end > piece_start and text[piece_end - 1] in " ,":
                piece_end -= 1
            if piece_start >= piece_end:
                continue
            body = text[piece_start:piece_end]
            negated, conditions = _negation_scopes(text, piece_start, piece_end)
            sentences.append(
                Sentence(
                    start=piece_start,
                    end=piece_end,
                    text=body,
                    mood=_mood(body),
                    negated=negated,
                    conditions=conditions,
                    clause_start=hard_start,
                    clause_end=hard_end,
                    step=step,
                )
            )
    return sentences
