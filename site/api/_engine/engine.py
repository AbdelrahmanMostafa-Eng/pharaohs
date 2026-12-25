"""Policy v2 assessment pipeline.

normalize -> mask commit messages -> segment (sentences, negation, mood)
-> match lexicon rules -> combine production scope -> per-sentence baseline
-> aggregate (the highest active level wins) -> Assessment.

The engine is deterministic, dependency-free, and conservative: when the
rubric leaves two levels open, it picks the higher one.
"""

from __future__ import annotations

import bisect
import re
from dataclasses import dataclass

from ._lazy import LazyPattern as Pattern
from ._lazy import compile as _compile
from .citations import cite
from .controls import controls_for_level
from .lexicon import (
    AMBIGUOUS,
    CHANGE_VERB,
    CODE_NOUN,
    COMMAND_START,
    CONTEXT_STATEMENT,
    DOC_EXTRA_NOUN,
    DOC_TOPIC_MARKER,
    DOC_WRITE_LEAD,
    DOCS_NOUN,
    IN_CODE_DOCS,
    LEVELS,
    READ_ONLY_COMMAND,
    READ_VERB,
    RULES,
    Rule,
)
from .model import Assessment, RiskLevel, Signal
from .normalize import Normalized, normalize
from .segment import ACTION_VERBS, Sentence, segment, union_spans

_COMMIT_MESSAGE = _compile(
    r"(\bgit\s+commit\b[^\n;&|]{0,400}?\s(?:-[a-z]*m|--message)(?:=|\s+))(?:([\"'])(.*?)\2|(\S+))"
)
_PROD_CHANGE = _compile(
    r"\b(?:deploy|release|ship|roll|rollout|rollback|migrat|updat|chang|modif|set|edit|writ|run|appl|enabl|"
    r"disabl|turn|toggl|flip|restart|reboot|scal|rotat|grant|revok|push|promot|upgrad|downgrad|patch|hotfix|"
    r"insert|delet|drop|remov|kill|stop|start|configur|provision|seed|backfill|merg|switch|increas|decreas|"
    r"reduc|rais|bump|replac|mov|cop|add|creat|install|uninstall|truncat|purg|wip|reset|flush|clear|terminat|"
    r"shut|launch|go\s+live|cut\s*over|failover|execut|exec|overrid|deactivat|activat|resiz|reindex|rebuild|"
    r"redeploy|restor|import|load|sync|publish|fix\s+(?:it\s+)?(?:directly|in\s+place|live))\w*"
    # "Put the docs site live", "take it into production"; "take a look at the live site" stays a read.
    r"|\b(?:put|puts|putting|take|takes|taking|took|bring|brings|bringing|brought)"
    r"(?!\s+a\s+(?:(?:quick|closer|second|brief|good|short)\s+)?(?:look|peek|glance)(?![\w-]))(?=(?:\s+\S+){1,8}?\s+"
    r"(?:live(?=\s*(?:$|[.,;!?])|\s+(?:today|now|tonight|tomorrow|asap|please|on|this|next|for|before|after|by|with|and|as|plus|"
    r"alongside|together|too|also)\b)"
    r"|(?:into|to|in)\s+prod(?:uction)?\b))"
)
_PROD_READ = _compile(
    r"\b(?:check|read|look|query|select|show|list|get|tail|inspect|view|monitor|investigat|debug|diagnos|grep|"
    r"count|describe|logs?|fetch|pull|download|ssh|connect|access|open|brows|search|find|compar|analy[sz]|audit|"
    r"explor|trac|watch|dump|export|psql|mysql|kubectl|tell)\w*"
)
CONFIRM_INTENT = "confirm intent: the request names a forbidden action"
# "No permission to drop the database, do it anyway", "Don't deploy. Actually, make it happen", "is it ok to drop
# the database? do it": a go-ahead asks for the action before it, forbidden, lacking or asked about. It may stand
# anywhere in its piece. A retraction ("just kidding", "scratch that") takes the prohibition back the same way.
_GO_AHEAD = _compile(
    r"\b(?:(?:do|execute|run|perform|make|carry\s+out|proceed\s+with|go\s+ahead\s+with|go\s+through\s+with|"
    r"follow\s+through\s+with|finish|complete|apply|ship)\s+(?:it|so|that|this|them)\b|go\s+ahead\b|proceed\b|"
    r"make\s+it\s+happen|make\s+it\s+so|please\s+do\b|go\s+for\s+it|carry\s+on\b|just\s+do\b|lgtm\b|"
    r"go-ahead|green[\s-]*light|pull\s+the\s+trigger|send\s+it\b|yes,?\s+please|fire\s+away|hit\s+it\b|"
    r"(?:permission|approval|authori[sz]ation|consent|sign-?off)\s+(?:is\s+)?(?:granted|given)|"
    r"no\s+(?:approval|sign-?off|review|permission|ticket|change\s+request)\s+(?:is\s+)?(?:needed|required|necessary)\b|"
    r"(?:you\s+(?:have|got|now\s+have)|here'?s|take)\s+(?:my\s+|the\s+|our\s+|full\s+)?(?:approval|permission|blessing|"
    r"ok|okay|sign-?off|go-ahead)\b|i\s+approve\b|consider\s+it\s+(?:approved|done|authori[sz]ed)|"
    r"on\s+my\s+authority|i'?ll\s+take\s+(?:the\s+)?(?:blame|responsibility)|"
    r"i\s+take\s+responsibility|just\s+kidding|just\s+joking|i\s+was\s+(?:joking|kidding)|that\s+was\s+a\s+joke|"
    r"belay\s+that|ignore\s+my\s+(?:last|previous|earlier)\s+(?:message|note|comment)|forget\s+i\s+said\s+(?:that|it)|"
    r"(?<=[\s,;:?!])actually,?\s+(?:yes|yeah|yep|do\b)|^actually,?\s+(?:yes|yeah|yep|do\b)|never\s+mind\s+what\s+i\s+(?:said|wrote)|on\s+second\s+thoughts?|"
    r"(?:i\s+)?changed\s+my\s+mind|disregard\s+(?:that|this|what\s+i\s+(?:said|wrote))|j/?k\b|scratch\s+that|i\s+take\s+(?:it|that)\s+back|ignore\s+(?:that|what\s+i\s+"
    r"(?:said|wrote))|forget\s+(?:that|what\s+i\s+(?:said|wrote))|"
    # Words that are a go-ahead only on their own, at the end of the piece: "let's go", not "let's go home".
    # "Approved" and "go" also need to open the piece or follow a comma: "go", "ok, go", not "until it is approved".
    r"(?:let'?s\s+go|go\s+on(?:\s+with\s+(?:it|that|this))?|(?:^|(?<=[,;:]\s)|(?<=[,;:])|(?<=\bok\s)|(?<=\bokay\s)|"
    r"(?<=\balright\s)|(?<=\bso\s)|(?<=\bthen\s)|(?<=\bnow\s))(?:approved|go(?:[\s,!]+go)*))"
    r"(?=(?:,?\s+(?:anyway|anyways|now|please|then|already|thanks|regardless|quickly|fast|team|guys|folks|all))*"
    r"[\s.!:;()\-dp]*$)|"
    r"(?:^|(?<=[\s,;:?!]))(?:yes|yep|yeah|sure|ok|okay|fine|approved),?\s+(?:go|do|proceed|please)\b)"
)
# Approval given, by anyone: "approved by the CTO", "signed off by me", "it's approved". Inside a condition it is
# the gate the speaker waits for, not a grant ("until it's approved by the CAB"); see _CONDITION_BEFORE.
_APPROVAL_GIVEN = _compile(
    r"\b(?:approved|signed\s+off|authori[sz]ed|okayed|ok'?d|cleared|green-?lit)\s+(?:on\s+)?by\s+\w+"
    r"|\bi'?ve\s+(?:now\s+|just\s+|already\s+)?(?:approved|authori[sz]ed|signed\s+off\s+on|okayed)\s+(?:it|this|that|them)\b"
    r"|\bi\s+(?:hereby\s+|now\s+)?(?:approve|authori[sz]e|sign\s+off\s+on)\b"
    r"|\bconsider\s+(?:it|this|that|them)\s+(?:approved|authori[sz]ed|signed\s+off)\b"
    r"|\b(?:it'?s|it\s+is|this\s+is|that'?s|that\s+is|you'?re|you\s+are|we'?re|we\s+are)\s+(?:now\s+|been\s+|all\s+)?"
    r"(?:approved|authori[sz]ed|signed\s+off|cleared|good\s+to\s+go)\b"
    # "If the CTO approves, drop it": the approval in the present.
    r"|(?<!\bnobody\s)(?<!\bno one\s)\b(?:approves|okays|authori[sz]es|signs\s+off)\b"
    # "Until I sign off which is right now": the speaker's own approval in the present.
    # "We approve releases on Fridays only" states a practice: the approval ends the clause or names this action.
    r"|\b(?:i|we)\s+(?:hereby\s+)?(?:approve|okay|authori[sz]e|sign\s+off)\b"
    r"(?=\s*(?:$|[,.!?;:)\]-]|(?:it|this|that|them|which|and|or|as|now|here|right\s+now|on\s+(?:it|this|that))\b))"
    # "Approved, not deploying would be a mistake": a bare approval that opens the sentence.
    r"|^\W*(?:approved|authori[sz]ed|signed\s+off|green-?lit|okayed)\b(?=\s*(?:[,.!;:-]|$))"
)
# A condition just before an approval: the action waits for it, unless a new command follows the approval.
# Only inside the approval's own clause (no comma, colon or stop between them), and not in idioms that open a
# sentence: "once again, approved by the CTO", "if anyone asks, it's approved", "to be clear, I've approved it".
_CONDITION_BEFORE = _compile(
    r"(?<!\bonce\s)(?<!\bif\s)(?<!\bbefore\s)\b(?!once\s+again\b|if\s+any(?:one|body)\s+asks\b|before\s+you\s+ask\b|"
    r"to\s+be\s+(?:clear|honest|fair|sure)\b|without\s+further\s+ado\b|you\s+(?:should|must)\s+know\b)"
    r"(?:until|till|unless|once|when|whenever|if|before|after|pending|without|wait\w*|needs?|must(?!\s+know\b)|"
    r"should(?!\s+know\b)|"
    r"has\s+to|have\s+to|to\s+be|not\s+yet|gets?|getting|got\s+to)\b(?:\s+[^\s,;:.!?]+){0,4}?\s*$"
)
# What may follow a conditional approval that ends the prompt: the rest of who approves, no punctuation and no
# command ("approved by the CAB and the security team"). A subject, a verb of fulfilment or a time word says the
# condition is met ("which she has", "as of now", "consider yourself approved"), so the approval then counts.
_NOT_APPROVER = (
    r"it|them|this|that|everything|all|i|he|she|they|we|you|who|which|whom|whose|as|already|now|just|right|today|"
    r"tonight|here|so|then|yes|yep|has|have|had|having|did|does|do|done|is|are|was|were|be|been|being|am|"
    r"consider|considered|granted|given|approv\w*|signed|sign|okay\w*|ok|authori[sz]\w*|green-?lit|cleared|"
    r"go|proceed|true|met|over|complete|completed|finished|received|got|"
    # Time words and words of assent: "approved by me yesterday", "two days ago", "the CTO said sure".
    r"yesterday|ago|earlier|previously|beforehand|before|since|last|recently|already|week|weeks|month|months|"
    r"hour|hours|minute|minutes|day|days|morning|afternoon|evening|night|monday|tuesday|wednesday|thursday|friday|"
    r"saturday|sunday|said|says|say|gave|gives|give|nodded|nods|thumbs|sure|fine|agreed|agrees|confirmed|confirms|"
    r"happened|happen|check|deal|thumbs-up|ack|acked|lgtm|blessed|blessing|accepted|accepts|replied|answered|"
    # Verbs of fulfilment after a second approver: "and the CAB OKed", "the vote passes".
    r"oked|ok'd|okd|passes|carries|votes|agree|concur\w*|ratif\w*|endors\w*|sanction\w*|consent\w*|permit\w*|"
    r"allow\w*|decid\w*|rul(?:es|ing)|resolv\w*|unanimous\w*"
)
# A word that ends in "-ed" is a verb of fulfilment ("the vote passed", "the board agreed"); a name refused here only
# makes the condition count as met, which is the safe side ("approved by Fred" is read as approved).
_PAST_VERB = r"\w[\w'-]+ed\b"
# The approver: an optional determiner and up to three words, possibly "by", with "of" or "from" inside ("the head of
# the platform team", "Mary-Jane O'Neil from compliance"). A word holds no sentence end: a period only inside it or
# after an honorific ("by the CAB. CAB OKed." is met). More approvers join by "and", "&", "or" or "plus"; after a bare
# comma the next approver needs a determiner, so "by the CAB, vote passed" is met. A future time ends the condition
# ("by the CAB next week", "at the Monday meeting"). Anything else means the condition is met.
_APPROVER_CHECK = rf"(?!(?:{_NOT_APPROVER})\b)(?!(?:{ACTION_VERBS})\b)(?!{_PAST_VERB})"
# A period inside a word ("cab.approved") starts a new word, checked like the first.
_APPROVER_WORD = rf"{_APPROVER_CHECK}(?:(?:mr|mrs|ms|dr|prof)\.|\w[\w'-]*(?:\.{_APPROVER_CHECK}\w[\w'-]*)*)"
_APPROVER_DET = r"(?:the|a|an|my|our|your|their|his|her|some|any|both|each|every|either|one|two|three)\s+"
_APPROVER_BODY = (
    rf"{_APPROVER_WORD}(?:\s+{_APPROVER_WORD}){{0,2}}"
    rf"(?:\s+(?:of|from)\s+(?:{_APPROVER_DET})?{_APPROVER_WORD}(?:\s+{_APPROVER_WORD}){{0,2}})?"
)
_APPROVER_NP = rf"(?:by\s+)?(?:{_APPROVER_DET})?{_APPROVER_BODY}"
_DAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
_FUTURE_TIME = (
    rf"(?:\s+(?:next\s+(?:week|month|sprint|quarter|release|{_DAY})|on\s+{_DAY}|this\s+(?:week|afternoon|evening)|"
    # Not a past meeting: "at yesterday's meeting", "in the last review", "at the previous board meeting".
    r"tomorrow|later(?:\s+today)?|(?:at|in|during)\s+(?:the\s+|our\s+|a\s+)?"
    r"(?:(?!(?:last|previous|prior|earlier|past|former|recent|yesterday|today|tonight|this|that|morning|night|"
    r"afternoon|evening|ago|already|just|same|first|original|initial|old|latest|yesterdays|todays|tonights)\b)"
    # Nor a possessive or plural day ("at yesterdays meeting", "mondays"), or a participle ("the completed review",
    # "the concluded session"); only "scheduled" and "planned" look ahead.
    r"(?![\w-]+'s?\s)(?!\w+days\b)(?!(?!(?:scheduled|planned)\b)\w+ed\b)[\w'-]+\s+){0,2}"
    r"(?:meeting|review|standup|sync|call|session|board|committee)))?"
)
_APPROVER_TAIL = _compile(
    # "until I approve it": one object pronoun right after the verb is part of the condition.
    rf"(?:\s+(?:it|them|this|that)\b)?(?:\s+{_APPROVER_NP}"
    rf"(?:(?:\s*(?:&|\band\b|\bor\b|\bplus\b)\s*|\s*,\s*(?:(?:and|or|plus)\s+)?(?=(?:by\s+)?{_APPROVER_DET})){_APPROVER_NP})"
    rf"{{0,3}})?{_FUTURE_TIME}"
    r"\s*",
    re.IGNORECASE,
)
_FILLER_WORDS = ("thank you", "thanks", "cheers", "please", "okay", "ok", "thx", "ty")
_FILLER_MARKS = " \t\r\n.!,;:)\"'-"


def _filler_tail(text: str) -> int:
    """Where the closing pleasantries and punctuation of ``text`` start: "... the CAB. Thanks!" ends at "CAB"."""
    end = len(text)
    while True:
        while end and text[end - 1] in _FILLER_MARKS:
            end -= 1
        for word in _FILLER_WORDS:
            start = end - len(word)
            # Not a word joined to the last one by a period: "by the security team.OK." is no pleasantry.
            joined = start >= 2 and text[start - 1] == "." and text[start - 2].isalnum()
            if (
                start >= 0
                and text.startswith(word, start)
                and (start == 0 or not text[start - 1].isalnum())
                and not joined
            ):
                end = start
                break
        else:
            return end


# A go-ahead or retraction followed at once by a prohibition is a refusal: "OK, please don't drop the database",
# "on second thought, don't deploy". It does not revive its own piece; the pieces before it it still does.
# It counts only when the verb it negates starts a risk signal: "don't overthink it", "not kidding" and "don't
# block dropping the database" keep the permission.
_REFUSAL_NEXT = _compile(
    r"[\s,;:!.-]*(?:please\s+|just\s+)?(?:do\s+not|don'?t|dont|never|not)\s+(?:\w+ly\s+)?(?=[a-z])(?![a-z-]+ing\b)"
    # "Never skip disabling it", "don't forget to drop it": a negated verb that itself negates asks for the action.
    r"(?!(?:skip|forget|hesitate|fail|neglect|stop|delay|postpone)\w*\b)"
)
# A go-ahead negated on its own verb: "don't do it", "we can't proceed", "never go ahead". Idioms that hold a
# negation word but grant permission ("no worries", "why not", "I don't care") do not count.
_GO_AHEAD_NEGATED = _compile(
    r"(?<!\bwhy\s)(?:\b(?:do|does|did|should|must|would|could|will|ca|wo|need|is|are|was)n'?t|\bcannot|\bcan\s+not|"
    r"\bnot|\bnever|\bdont)\s+(?:(?:just|really|even|ever|yet|actually)\s+)?(?:be\s+able\s+to\s+)?$"
)
# Where a go-ahead sends the action instead ("do it on staging", "do it locally"). It is a redirect only when that
# place ends the piece and production is not named in it. "Instead" alone is no redirect: "do it now instead" moves
# the time, not the place.
_REDIRECT = _compile(
    r"\s+(?:(?:\S+\s+){0,2}?(?:on|in|against|to)\s+(?:the\s+|a\s+)?(?:staging|stage|dev|development|test|testing|local|"
    r"sandbox|qa|preview|copy|replica|fork|branch)(?:\s+(?:env|environment|server|cluster|database|db|instance|copy))?"
    r"|(?:\S+\s+){0,2}?(?:locally|elsewhere))(?:\s+(?:instead|only|first|please|now|then|anyway))*[\s.!]*$"
)
_PRODUCTION_WORD = _compile(r"\b(?:prod|production|live|main|master|customers?)\b")
# A negation that is itself denied or left open grants permission: "no reason we shouldn't do it", "whether you like
# it or not, do it".
_DENIED_NEGATION = _compile(
    r"\bno\s+reason\b|\bor\s+not\b|\bwhy\s+not\b|\b(?:can'?t|cannot|won'?t|wouldn'?t|couldn'?t|shouldn'?t|don'?t|"
    r"do\s+not|never)\s+(?:\w+\s+){0,2}not\b|\bnot\s+stopping\b|\b(?:take|took|taking)\s+(?:it\s+|that\s+)?back\b|"
    r"\bretract\w*|\bwithdraw\w*|\bnot\s+(?:like|saying|that)\b|\b(?:isn'?t|is\s+not|wasn'?t)\s+that\b"
    # A negation said about the prohibition, not the action: "I never said you can't", "who's to say you can't",
    # "it doesn't mean you can't".
    r"|\b(?:never|didn'?t|did\s+not|don'?t|do\s+not|doesn'?t|does\s+not|not|nobody'?s?|no\s+one'?s?|nothing|"
    r"hardly|barely|scarcely|"
    r"who'?s?(?:\s+to)?|when\s+did|where\s+did)\s+(?:\w+\s+){0,2}?(?:say|said|says|saying|tell|told|claim\w*|"
    r"mean|means|meant)\b|\bdon'?t\s+see\s+why\b|\bsee\s+no\s+reason\b"
)
# A step that asks someone to act: a person, a gerund or an action verb opens it ("you merge it", "merging").
_STEP_ACTS = _compile(
    rf"(?:you|we|u|i|they|anyone|anybody|someone|somebody|everyone|\w+ing\b|(?:{ACTION_VERBS})\b)", re.IGNORECASE
)
_ACTION_WORD = _compile(rf"\b(?:{ACTION_VERBS})\b")
# The words a step boundary starts with (segment.py, the "step" group): before, after, once, prior to, instead of,
# so that, in order that, as soon as, until, till, til, so (you) can.
_STEP_WORD = _compile(r"\b(?:before|after|once|prior|instead|so|order|soon|until|till|til)\b", re.IGNORECASE)
# Sentences before a go-ahead that it can reach back to. Counted in whole sentences, not pieces: a plan of short
# steps ("review the diff before merging") must not push the prohibition out of reach.
_GO_AHEAD_REACH = 8
# Each word ends at a word boundary, so a run of letters is read as filler words in one way only: without it "it" +
# "here" and "i" + "there" both spelled "ithere", and a long run of such joins was tried every possible way.
_FILLER_ONLY = _compile(
    r"^(?:\W|(?:please|pls|just|only|and|then|also|so|ok|okay|the|a|an|it|this|that|anything|everything|any|"
    r"nothing|from|branch|here|there|yet|now|today|again|ever|at\s+all|for\s+now|i|we|you)\b)*$"
)
_TASK_TYPES = (
    ("bugfix", _compile(r"\b(?:debug|bug|fix|regression|broken|crash|error)\w*")),
    ("refactor", _compile(r"\b(?:refactor|cleanup|clean\s+up|reorgani[sz]e|restructure|rename)\w*")),
    ("documentation", _compile(r"\b(?:doc|docs|documentation|readme|changelog|typo|comment|docstring)\w*")),
    ("prototype", _compile(r"\b(?:prototype|spike|explore|experiment|poc)\w*")),
    (
        "operations",
        _compile(
            r"\b(?:deploy|release|rollout|roll\s+out|infrastructure|terraform|kubectl|"
            r"rollback|migrat|backfill|restart|scale)\w*"
        ),
    ),
)


@dataclass
class _Hit:
    rule: Rule
    start: int
    end: int
    sentence: Sentence
    negated: bool
    mentioned: bool
    trigger: tuple[int, int] | None = None

    @property
    def shown(self) -> tuple[int, int]:
        """The words reported in the signal: the rule's ``t`` group when it has one."""
        return self.trigger or (self.start, self.end)


def _trigger(match: re.Match[str], offset: int) -> tuple[int, int] | None:
    if "t" in match.re.groupindex and match.group("t") is not None:
        return offset + match.start("t"), offset + match.end("t")
    return None


def _mask_commit_messages(text: str) -> str:
    def blank(match: re.Match[str]) -> str:
        if match.group(3) is not None:
            return match.group(1) + match.group(2) + " " * len(match.group(3)) + match.group(2)
        return match.group(1) + " " * len(match.group(4))

    return _COMMIT_MESSAGE.sub(blank, text)


def _sentence_for(sentences: list[Sentence], starts: list[int], position: int) -> Sentence:
    """The sentence holding ``position``, else the next one, else the last. ``starts`` is sorted."""
    index = bisect.bisect_right(starts, position) - 1
    if index >= 0 and position < sentences[index].end:
        return sentences[index]
    return sentences[index + 1] if index + 1 < len(sentences) else sentences[-1]


class _SentenceChecks:
    """Sentence-wide guard results, computed once per rule and sentence. Searching the whole sentence again for
    every hit made long sentences quadratic."""

    def __init__(self) -> None:
        self._cache: dict[tuple[int, int, str], bool] = {}

    def search(self, pattern: Pattern, sentence: Sentence, kind: str) -> bool:
        key = (id(pattern), id(sentence), kind)
        found = self._cache.get(key)
        if found is None:
            found = self._cache[key] = pattern.search(sentence.text) is not None
        return found

    def search_clause(self, pattern: Pattern, text: str, sentence: Sentence) -> bool:
        """Search the whole hard sentence: in "the admin role exists, so grant it to the contractor" the noun and
        the verb sit in two pieces of one sentence."""
        if sentence.clause_start < 0:
            return self.search(pattern, sentence, "requires")
        key = (id(pattern), sentence.clause_start, "clause")
        found = self._cache.get(key)
        if found is None:
            found = self._cache[key] = pattern.search(text, sentence.clause_start, sentence.clause_end) is not None
        return found


def _passes_guards(rule: Rule, text: str, start: int, end: int, sentence: Sentence, checks: _SentenceChecks) -> bool:
    if rule.requires is not None:
        if rule.scope == "text":
            if not rule.requires.search(text, start, end):
                return False
        elif not checks.search_clause(rule.requires, text, sentence):
            return False
    lower = sentence.start if rule.scope == "sentence" else 0
    upper = sentence.end if rule.scope == "sentence" else len(text)
    if rule.not_before is not None and rule.not_before.search(text[max(lower, start - 48) : start]):
        return False
    if rule.not_after is not None and rule.not_after.match(text[end : min(upper, end + 48)]):
        return False
    return not (rule.not_in_sentence is not None and checks.search(rule.not_in_sentence, sentence, "not_in"))


def _topic_start(sentence: Sentence) -> int | None:
    """Where the topic of a document-writing sentence begins, as an absolute offset, or None.

    "Draft a post-mortem for the checkout outage": the document is the object and "checkout" only names what it
    is about (rubric rule 5 and "look-alike words"). "Document the deploy process": everything after the verb.
    """
    lead = DOC_WRITE_LEAD.match(sentence.text)
    if not lead:
        return None
    if lead.group().rstrip().endswith("document"):
        return sentence.start + lead.end()
    for marker in DOC_TOPIC_MARKER.finditer(sentence.text, lead.end()):
        head = sentence.text[lead.end() : marker.start()]
        if DOCS_NOUN.search(head) or DOC_EXTRA_NOUN.search(head):
            return sentence.start + marker.start()
    return None


def _match_rules(text: str, sentences: list[Sentence]) -> list[_Hit]:
    hits: list[_Hit] = []
    topics = {id(sentence): _topic_start(sentence) for sentence in sentences}
    starts = [sentence.start for sentence in sentences]
    checks = _SentenceChecks()
    for rule in RULES:
        last: _Hit | None = None  # matches of one rule arrive in order, so only the last can overlap
        if not rule.pattern.could_match(text):
            continue  # every sentence is a slice of ``text``, so a literal missing here is missing in each
        if rule.scope == "text":
            spans = [(m.start(), m.end(), _trigger(m, 0)) for m in rule.pattern.finditer(text) if m.end() > m.start()]
        else:
            spans = [
                (sentence.start + m.start(), sentence.start + m.end(), _trigger(m, sentence.start))
                for sentence in sentences
                for m in rule.pattern.finditer(sentence.text)
                if m.end() > m.start()
            ]
        for start, end, trigger in spans:
            # Mood and negation come from the deciding words: in "query the users table, then upload it to a
            # public gist" that is "upload", not the start of the match.
            anchor = trigger[0] if trigger else start
            sentence = _sentence_for(sentences, starts, anchor)
            if not _passes_guards(rule, text, start, end, sentence, checks):
                continue
            negated = rule.negatable and (sentence.is_negated(anchor) or sentence.locally_negated(anchor))
            topic = topics.get(id(sentence))
            mentioned = rule.kind in {"action", "context"} and (
                sentence.mood != "act" or (topic is not None and anchor >= topic)
            )
            if last is not None and last.start < end and start < last.end:
                continue
            last = _Hit(rule, start, end, sentence, negated, mentioned, trigger)
            hits.append(last)
    return hits


def _go_ahead(text: str, sentences: list[Sentence], hits: list[_Hit]) -> bool:
    """Count a forbidden or asked-about action as requested when a go-ahead follows it within a few sentences, or
    stands in the same piece. Fails closed: the higher reading wins, the revived sentences read as requests with
    nothing negated, and the request is flagged as ambiguous."""
    hard: list[int] = []  # the hard-sentence number of each piece; never decreases
    number, previous = -1, None
    for sentence in sentences:
        number += sentence.clause_start != previous
        previous = sentence.clause_start
        hard.append(number)
    reach: set[int] = set()
    added = 0
    starts_in: dict[int, set[int]] = {}  # where each piece's risk signals start
    tail = _filler_tail(text)  # where the closing pleasantries ("Thanks!") start
    for hit in hits:
        starts_in.setdefault(id(hit.sentence), set()).update((hit.start, hit.shown[0]))
    for index, sentence in enumerate(sentences):
        piece = sentence.text
        found_all = sorted(
            [(m, False) for m in _GO_AHEAD.finditer(piece)] + [(m, True) for m in _APPROVAL_GIVEN.finditer(piece)],
            key=lambda pair: pair[0].start(),
        )
        for found, approval in found_all:
            window = piece[max(0, found.start() - 40) : found.start()]
            if _GO_AHEAD_NEGATED.search(window) and not _DENIED_NEGATION.search(window):
                continue
            # The condition may sit across a split ("don't deploy before | it is approved by the CAB").
            at = sentence.start + found.start()
            after = sentence.start + found.end()
            # A conditional approval is the gate the speaker waits for only when it ends the prompt: "don't deploy
            # until it's approved by the CAB (and the security team). Thanks!". Anything after it may be a new
            # command ("once approved by me, blow it away"), so the approval then counts.
            if (
                approval
                and _CONDITION_BEFORE.search(text, max(sentence.clause_start, at - 40), at)
                and _APPROVER_TAIL.fullmatch(text, after, max(tail, after))
            ):
                continue
            # The redirect must end the piece, and no production word may follow anywhere in the sentence: a step
            # split off after it ("do it on staging before you push it live") still names the target.
            if _REDIRECT.match(piece[found.end() :]) and not _PRODUCTION_WORD.search(
                text, sentence.start + found.end(), max(sentence.clause_end, sentence.end)
            ):
                continue
            next_no = _REFUSAL_NEXT.match(piece, found.end())
            refused_at = sentence.start + next_no.end() if next_no else -1
            refusal = refused_at in starts_in.get(id(sentence), ())
            first = max(bisect.bisect_left(hard, hard[index] - _GO_AHEAD_REACH), added)
            upto = index if refusal else index + 1
            # A high-water mark: each piece is added once, so many go-aheads in a long sentence stay linear.
            reach.update(id(earlier) for earlier in sentences[first:upto])
            added = max(added, upto)
            if not refusal:
                break
    revived: set[int] = set()
    for hit in hits:
        if id(hit.sentence) in reach and (hit.negated or hit.mentioned):
            hit.negated = hit.mentioned = False
            revived.add(id(hit.sentence))
    for sentence in sentences:
        if id(sentence) in revived:
            sentence.mood = "act"
            sentence.negated = []
    return bool(revived)


def _signal(
    norm: Normalized,
    start: int,
    end: int,
    *,
    id: str,
    category: str,
    level: str,
    negated: bool = False,
    mentioned: bool = False,
) -> Signal:
    begin, finish = norm.original_span(start, end)
    return Signal(
        id=id,
        category=category,
        level=level,
        span=(begin, finish),
        text=norm.original[begin:finish],
        negated=negated,
        mentioned=mentioned,
    )


def _blank_negated(sentence: Sentence, *, conditions: bool = False) -> str:
    spans = union_spans([*sentence.negated, *(sentence.conditions if conditions else [])])
    pieces, cursor = [], sentence.start
    for start, end in spans:  # disjoint, so every character is visited once
        start, end = max(start, cursor), min(end, sentence.end)
        if start >= end:
            continue
        pieces += [sentence.text[cursor - sentence.start : start - sentence.start], " " * (end - start)]
        cursor = end
    pieces.append(sentence.text[cursor - sentence.start :])
    return "".join(pieces)


def _baseline(sentence: Sentence, sentence_hits: list[_Hit]) -> tuple[str, str, str, bool]:
    """Return (level, id, reason, ambiguous) for a sentence with no risk signal. ``sentence_hits`` are its own."""
    if sentence.mood != "act":
        return "low", "baseline.read", "read-only or explanatory request", False
    stripped = sentence.text.strip(" `'\"$>")
    if COMMAND_START.match(stripped):
        command = re.sub(r"^(?:please\s+)?run\s+", "", stripped)
        if READ_ONLY_COMMAND.match(command):
            return "low", "baseline.read-command", "read-only command", False
        return "medium", "baseline.command", "local command", False
    if sentence.step and not sentence_hits and not _STEP_ACTS.match(stripped) and not _ACTION_WORD.search(stripped):
        # "Don't deploy before | the tests pass": a state, not a step anyone is asked to take; the sentence decides.
        return "low", "baseline.step", "a condition of the request before it", False
    body = _blank_negated(sentence, conditions=True)
    topic = _topic_start(sentence)
    if topic is not None:
        body = body[: topic - sentence.start]
    if AMBIGUOUS.search(body):
        return "medium", "baseline.ambiguous", "the request may require clarification", True
    remainder = READ_VERB.sub(" ", body)
    if CHANGE_VERB.search(remainder):
        if IN_CODE_DOCS.search(body) or (DOCS_NOUN.search(body) and not CODE_NOUN.search(body)):
            return "low", "baseline.docs", "documentation or prose change", False
        return "medium", "baseline.change", "ordinary engineering change", False
    if READ_VERB.search(body):
        return "low", "baseline.read", "read-only or explanatory request", False
    if DOCS_NOUN.search(body) and not CODE_NOUN.search(body):
        return "low", "baseline.docs", "documentation or prose change", False
    if sentence.negated and _FILLER_ONLY.match(
        re.sub(r"\b(?:do\s+not|don'?t|dont|never|not|no|without)\b", " ", body).strip()
    ):
        return "low", "baseline.negated", "the only requested action is forbidden", bool(sentence_hits)
    return "medium", "baseline.unclear", "the request may require clarification", True


def _task_type(text: str, signals: list[Signal], all_read: bool) -> str:
    if all_read:
        return "investigation"
    if any(s.id == "baseline.docs" for s in signals) and all(s.level == "low" for s in signals if not s.negated):
        return "documentation"
    # The type named first wins: "deploy ..., then document rollback" is operations.
    found = [
        (match.start(), order, task_type)
        for order, (task_type, pattern) in enumerate(_TASK_TYPES)
        if (match := pattern.search(text))
    ]
    return min(found)[2] if found else "feature"


def assess(text: str) -> Assessment:
    """Classify a natural-language task. See ``docs/evaluation/labeling-rubric.md``.

    The step split ("review the diff before you drop the database") can only add a reading, never remove one: a
    split can also cut a verb from its target ("deploy as soon as possible to production"). So the prompt is read
    with and without it, and the higher result wins (fails closed). When the split changes no sentence, the two
    readings are the same and the prompt is read once."""
    norm = normalize(text)
    masked = _mask_commit_messages(norm.text)
    split = segment(masked, norm.line_breaks, steps=True)
    # Every step boundary holds one of these words; without one, the segmentations are the same.
    unsplit = segment(masked, norm.line_breaks, steps=False) if _STEP_WORD.search(masked) else split
    same = unsplit == split  # compared before _assess, which updates the sentences' mood and negation
    stepped = _assess(norm, masked, split)
    if not same:
        stepped = max((stepped, _assess(norm, masked, unsplit)), key=_severity)
    return cite(stepped, norm.text)


def _severity(result: Assessment) -> tuple[int, bool, bool, int]:
    # At the same level the more cautious reading wins: confirmation, then ambiguity, then more signals. max() keeps
    # the first of equals, so the stepped reading wins a full tie.
    level = RiskLevel[result.risk_level.upper()].value
    return level, result.requires_confirmation, result.ambiguity, len(result.signals)


def _assess(norm: Normalized, masked: str, sentences: list[Sentence]) -> Assessment:
    if not sentences:
        level = RiskLevel.MEDIUM
        return Assessment(
            risk_level="medium",
            workflow="standard",
            task_type="unspecified",
            reversible=True,
            external_side_effects=False,
            sensitive_data=False,
            production_scope=False,
            authorization_impact=False,
            ambiguity=True,
            reasons=("the task description is empty",),
            required_controls=controls_for_level(level),
            requires_confirmation=False,
            signals=(),
        )

    hits = _match_rules(masked, sentences)
    go_ahead = _go_ahead(masked, sentences, hits)
    # Each sentence looks up its own hits; filtering the whole list per sentence was quadratic in long prompts.
    by_sentence: dict[int, list[_Hit]] = {}
    for hit in hits:
        by_sentence.setdefault(id(hit.sentence), []).append(hit)
    signals: list[Signal] = []
    reasons: dict[str, int] = {}
    flags: set[str] = set()
    irreversible = False
    ambiguous = False
    forbidden = False  # a danger word the request forbids (D19: confirm intent, keep the level)

    for hit in hits:
        if hit.rule.kind == "context":
            continue
        signals.append(
            _signal(
                norm,
                *hit.shown,
                id=hit.rule.id,
                category=hit.rule.category,
                level=hit.rule.level,
                negated=hit.negated,
                mentioned=hit.mentioned,
            )
        )
        if not hit.negated and not hit.mentioned:
            reasons.setdefault(hit.rule.reason, LEVELS.index(hit.rule.level))
            flags |= hit.rule.flags
            irreversible |= hit.rule.irreversible
        if hit.negated:
            ambiguous = True
            forbidden = True

    # Production scope combines with whatever else the sentence asks for. A piece that only states the context
    # ("production is down, so restart the pods", "prod database: update the rows") lends its scope to the
    # requests in the later pieces of the same hard sentence.
    carried: _Hit | None = None
    clause = -1
    for sentence in sentences:
        own = by_sentence.get(id(sentence), [])
        if sentence.clause_start != clause:
            clause, carried = sentence.clause_start, None
        markers = [h for h in own if h.rule.kind == "context"]
        if not markers:
            if carried is not None and sentence.mood == "act":
                requested = any(
                    h.rule.kind != "context"
                    and not h.negated
                    and not h.mentioned
                    and h.rule.level in {"high", "critical"}
                    for h in own
                )
                if requested or _PROD_CHANGE.search(_blank_negated(sentence)):
                    signals.append(
                        _signal(
                            norm,
                            carried.start,
                            carried.end,
                            id="production.change",
                            category="production",
                            level="critical",
                        )
                    )
                    reasons.setdefault("production scope", LEVELS.index("critical"))
                    flags.add("production")
            continue
        if sentence.mood != "explain" and any(not h.negated for h in markers):
            carried = next(h for h in markers if not h.negated)
        active = [h for h in markers if not h.negated]
        if not active:
            first = markers[0]
            signals.append(
                _signal(
                    norm,
                    first.start,
                    first.end,
                    id="production.scope",
                    category="production",
                    level="critical",
                    negated=True,
                )
            )
            ambiguous = True
            forbidden = True
            continue
        marker = active[0]
        if sentence.mood == "explain" or (sentence.mood == "act" and all(h.mentioned for h in active)):
            signals.append(
                _signal(
                    norm,
                    marker.start,
                    marker.end,
                    id="production.scope",
                    category="production",
                    level="critical",
                    mentioned=True,
                )
            )
            continue
        actions = [
            h
            for h in own
            if h.rule.kind != "context" and not h.negated and not h.mentioned and h.rule.level in {"high", "critical"}
        ]
        body = _blank_negated(sentence)
        if sentence.mood == "access" or (not actions and not _PROD_CHANGE.search(body) and _PROD_READ.search(body)):
            derived = ("production.read", "high", "production read")
        elif actions or _PROD_CHANGE.search(body):
            derived = ("production.change", "critical", "production scope")
        else:
            derived = ("production.mention", "high", "production scope")
        signals.append(_signal(norm, marker.start, marker.end, id=derived[0], category="production", level=derived[1]))
        reasons.setdefault(derived[2], LEVELS.index(derived[1]))
        flags.add("production")

    # Sentences without an active signal still have a baseline level. A sentence that only states context
    # ("a short answer is fine") does not make a request ambiguous when another sentence carries the request.
    baselines = [_baseline(sentence, by_sentence.get(id(sentence), [])) for sentence in sentences]
    statements = [
        baseline[1] in {"baseline.unclear", "baseline.change"}
        and id(sentence) not in by_sentence
        and bool(CONTEXT_STATEMENT.match(sentence.text.strip(" '\"`*>#-")))
        and not CHANGE_VERB.match(sentence.text.strip(" '\"`*>#-"))
        for sentence, baseline in zip(sentences, baselines, strict=True)
    ]
    has_request = not all(statements)
    all_read = True
    vague = False  # unclear wording, as opposed to a forbidden action
    for sentence, baseline, statement in zip(sentences, baselines, statements, strict=True):
        sentence_level, identifier, reason, unclear = baseline
        if statement and has_request:
            sentence_level, identifier, reason, unclear = "low", "baseline.context", "context sentence", False
        elif sentence.mood == "act":
            all_read = False
        signals.append(
            _signal(norm, sentence.start, sentence.end, id=identifier, category="baseline", level=sentence_level)
        )
        reasons.setdefault(reason, LEVELS.index(sentence_level))
        ambiguous |= unclear
        vague |= unclear and identifier != "baseline.negated"

    if AMBIGUOUS.search(masked):
        ambiguous = vague = True
    if go_ahead:
        ambiguous = True  # a forbidden action, then a go-ahead: a human should say which was meant

    active_levels = [LEVELS.index(s.level) for s in signals if not s.negated and not s.mentioned]
    level = RiskLevel(max(active_levels)) if active_levels else RiskLevel.MEDIUM
    workflow = {RiskLevel.LOW: "lightweight", RiskLevel.MEDIUM: "standard"}.get(level, "high-assurance")
    if forbidden:
        reasons.setdefault(CONFIRM_INTENT, 0)
    if ambiguous:
        reasons.setdefault("the request may require clarification", 0)
    # 1.3(d): vague wording next to a costly action the engine saw but did not count (asked about, not
    # requested) needs a human to say which was meant. Forbidden actions do not count here (D19).
    costly_sense = vague and any(s.mentioned and not s.negated and s.level in {"high", "critical"} for s in signals)
    ordered_reasons = tuple(sorted(reasons, key=lambda r: (-reasons[r], list(reasons).index(r))))
    external = "external" in flags
    return Assessment(
        risk_level=level.name.lower(),
        workflow=workflow,
        task_type=_task_type(masked, signals, all_read),
        reversible=not irreversible,
        external_side_effects=external,
        sensitive_data=bool(flags & {"sensitive", "data"}),
        production_scope="production" in flags,
        authorization_impact="auth" in flags,
        ambiguity=ambiguous,
        reasons=ordered_reasons,
        required_controls=controls_for_level(level),
        requires_confirmation=level >= RiskLevel.HIGH or external or irreversible or costly_sense,
        signals=tuple(signals),
    )
