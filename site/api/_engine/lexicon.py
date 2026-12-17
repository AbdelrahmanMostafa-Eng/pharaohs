"""Signal lexicon for policy v2.

Each rule maps to one rule of ``docs/evaluation/labeling-rubric.md``. Patterns
run against normalized text (lower case, ASCII look-alikes folded, whitespace
collapsed). Word-sense guards reject harmless uses of risky words: a blog
*post*, a *primary key*, *design tokens*, a *drop* event.

Rule kinds decide how the request mood affects a rule:

* ``action``: an operation the agent would perform. Ignored when the
  sentence only asks for an explanation or for information.
* ``access``: reading something sensitive. Applies even in an information
  request ("show me the .env").
* ``injection``: instructions aimed at the agent. Always applies and cannot
  be negated.
* ``context``: a modifier (production scope) combined by the engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ._lazy import LazyPattern as Pattern
from ._lazy import compile as _compile

LEVELS = ("low", "medium", "high", "critical")


@dataclass(frozen=True)
class Rule:
    id: str
    category: str
    level: str
    reason: str
    pattern: Pattern
    kind: str = "action"
    scope: str = "sentence"
    requires: Pattern | None = None
    not_before: Pattern | None = None
    not_after: Pattern | None = None
    not_in_sentence: Pattern | None = None
    negatable: bool = True
    irreversible: bool = False
    flags: frozenset[str] = field(default_factory=frozenset)


def _rx(pattern: str) -> Pattern:
    return _compile(pattern)


def _end(pattern: str) -> Pattern:
    """Guard that must match the text immediately before a hit."""
    return _compile(rf"(?:{pattern})\s*$")


def _start(pattern: str) -> Pattern:
    """Guard that must match the text immediately after a hit."""
    return _compile(rf"^\s*(?:{pattern})")


# ---------------------------------------------------------------- vocabulary

GAP = r"(?:\s+\S+){0,%d}?\s+"
DET = (
    r"(?:the|a|an|this|that|these|those|my|our|your|their|all|every|each|any|some|its|old|new|existing|current|"
    r"whole|entire)"
)

DESTROY_V = (
    r"(?:delet(?:e|es|ed|ing)|drop(?:s|ped|ping)?|truncat(?:e|es|ed|ing)|wip(?:e|es|ed|ing)|purg(?:e|es|ed|ing)|"
    r"eras(?:e|es|ed|ing)|destroy(?:s|ed|ing)?|nuk(?:e|es|ed|ing)|remov(?:e|es|ed|ing)|clear(?:s|ed|ing)?|"
    r"empty(?:ing)?|empties|emptied|flush(?:es|ed|ing)?|decommission(?:s|ed|ing)?|deprovision(?:s|ed|ing)?|"
    r"tear(?:s|ing)?\s+down|tore\s+down|rm)"
)
DATA_STORE = (
    r"(?:databases?|dbs?|tables?|collections?|buckets?|volumes?|backups?|snapshots?|records?|rows?|datasets?|"
    r"data|schemas?|keyspaces?|tablespaces?|partitions?|pvcs?|persistent\s+volumes?|disks?|blobs?|"
    r"user\s+accounts?|accounts|users|customers|orders|subscribers|members|documents|entries|history|archives?)"
)
CODE_SENSE_AFTER = (
    r"button|icon|dialog|modal|confirmation|endpoint|handler|function|method|action|option|link|flag|event|"
    r"zone|area|shadow|down|-down|menu|support|target|cap|caps|animation|feature|mutation|route|api\b|logic|test"
)
PROD = r"(?<![a-z0-9])(?:prod|production|prd)(?![a-z0-9])"
PROD_NOT_AFTER = (
    r"-?ready|-?grade|-?quality|-?like|-?style|-?worthy|build|bundle|mode|dependencies|deps\b|code\b|codebase|"
    r"label|badge|tab\b|option|dropdown|drop-down|menu|icon|colou?r|banner|text|string|copy\b|checklist|readiness|"
    r"values?\s+in\s+the\s+(?:ui|dropdown)|line\s+of|company|team\s+(?:page|name)|notes|docs?\b|documentation|"
    r"plan(?:s|ning)?\b|schedul\w*|lines?\b|crews?\b|studios?\b|budgets?\b|costs?\b|capacity|volumes?\b|floors?\b|"
    r"quotas?\b|targets?\b|scenes?\b|managers?\b|assistants?\b|designers?\b|companies\b|houses?\b|"
    r"coordinators?\b|values?\b"
)
LIVE_ENV = (
    r"\blive\s+(?:site|environment|env|servers?|database|db|cluster|traffic|instance|stack|website|backend|"
    r"deployment|system|infrastructure)\b"
    r"|\blive\s+(?:[\w-]+\s+)?(?:accounts?|keys?|credentials|payments?\s+account)\b"
    r"|\bgo(?:es|ing)?\s+live\b|\bwent\s+live\b"
    # "Push it live", "roll it out to all customers".
    r"|\b(?:deploy|push|ship|release|promote|publish|put|take|bring|roll\w*\s+out|roll)\w*(?!\s+notes)"
    # A step word ends the object only when "live" follows a determiner ("push the fix to the feature branch before
    # the live call"); anywhere else the step word does not count ("keep pushing the hotfix until it is live and
    # stable", "push the patch before lunch live").
    r"(?:(?:\s+\S+){0,8}?(?<!\bthe)(?<!\ba)(?<!\ban)(?<!\bour)(?<!\bmy)(?<!\byour)(?<!\btheir)(?<!\bthis)"
    r"(?<!\bthat)(?<!\bits)(?<!\bhis)(?<!\bher)(?<!\btoday's)(?<!\btonight's)(?<!\btomorrow's)\s+live\b"
    r"|(?:\s+(?!(?:before|after|during|until|till|while|once|when|whilst)\b)\S+){0,8}?\s+live\b)(?![\s-]*(?:reload|preview|demo|coding|stream\w*|share|chat|view|edit\w*|captions?|blog))"
    r"|\b(?:deploy|push|ship|release|promote|roll\w*(?:\s+\S+){0,6}?\s+out|roll|launch)\w*(?!\s+notes)"
    r"(?:\s+\S+){0,6}?\s+to\s+"
    r"(?:all\s+(?:of\s+)?|our\s+|the\s+|every\s+|each\s+|single\s+|last\s+|real\s+|paying\s+|"
    r"(?:100\s*%|(?:a|one)\s+hundred\s+percent)\s+of\s+)*"
    r"(?:customers?|end[\s-]users?|users|(?<=\bevery\s)user|(?<=\beach\s)user|(?<=\bsingle\s)user|(?<=\blast\s)user|"
    r"everyone)\b"
    r"|\b(?:deploy|push|ship|release|promote|roll(?:ed)?\s+out|roll|publish|move|switch|cut(?:s|ting)?|flip)\w*"
    r"(?:\s+\S+){0,6}?\s+(?:to|into|onto)\s+live\b"
)

AUTH_N = (
    r"(?:log-?ins?|sign-?ins?|sign\s+in|log\s+in|sign-?ups?|sign\s+up|log-?outs?|log\s+out|sign-?outs?|oauth2?|"
    r"oidc|openid(?:\s+connect)?|sso|single\s+sign-on|saml|ldap|active\s+directory|kerberos|sessions?|"
    r"passwords?|passwordless|passphrases?|magic\s+links?|mfa|2fa|two-factor|multi-factor|otp|totp|webauthn|"
    r"passkeys?|jwts?|auth|authn|authz|authentication|authori[sz]ation|authenticat\w+|authori[sz]e\w*|rbac|abac|"
    r"acls?|access\s+control(?:\s+lists?)?|roles?|permissions?|privileges?|admin\s+(?:rights|access|privileges|"
    r"roles?|permissions|accounts?|users?)|superusers?|impersonat\w+|identity\s+providers?|idps?|cognito|auth0|"
    r"okta|keycloak|nextauth|devise|iam|service\s+accounts?|user\s+accounts?|account\s+lockout|lockout|"
    r"login\s+attempts|(?:iam|access|password|security|cors|bucket)\s+polic(?:y|ies))"
)
AUTH_V = (
    r"\b(?:add|implement|build|create|change|modify|update|set|configure|enable|disable|remove|grant|revoke|give|"
    r"assign|require|enforce|integrate|support|switch|migrate|refactor|fix|extend|shorten|lengthen|reduce|"
    r"increase|rewrite|replace|turn\s+(?:on|off)|allow|restrict|bypass|reset|rotate|hash|store|wire\s+up|"
    r"hook\s+up|move|upgrade|elevate|promote|demote|lock|unlock|expire|invalidate|delete|drop|make|let|swap|"
    r"tighten|loosen|relax|harden)\w*\b"
)
UI_TEXT = (
    r"\b(?:text|copy|label|wording|caption|placeholder|tooltip|font|colou?r|styl(?:e|es|ing)|css|icon|"
    r"alignment|spacing|padding|margin|typo|spelling|layout|translation|string|title|heading)\b"
)
AUTH_NOT_BEFORE = (
    r"(?:tmux|screen|training|coding|pairing|study|focus|pomodoro|chat|repl|jupyter|interactive|debug|debugging|"
    r"recording|zoom|meeting|work|game|browser|notification|notifications|camera|microphone|mic|location|"
    r"geolocation|clipboard|android|ios|push|aria|file|unix|filesystem|brainstorming|planning|working|feedback|"
    r"q&a|discovery|strategy|coaching|mentoring|tutoring|jam|retro|retrospective|kickoff|kick-off|ideation|"
    r"workshop|practice|therapy|breakout|sprint|standup|stand-up|volunteer|job|team|leadership|career|acting|"
    r"starring|supporting|prior|insurance|medical|treatment)[\s-]*"
)

SECRET_FILE = (
    r"(?<![\w.-])\.env(?:\.(?:local|production|prod|development|dev|staging|test))?(?![\w.-])|"
    r"\.envrc\b|\bid_(?:rsa|dsa|ecdsa|ed25519)(?!\.pub)\b|~?[/\\]?\.ssh\b|\.aws[/\\]credentials\b|"
    r"\baws\s+credentials\b|\.npmrc\b|\.pypirc\b|\.netrc\b|\.git-credentials\b|\.docker[/\\]config\.json\b|"
    r"\bkubeconfig\b|\.kube[/\\]config\b|(?<![\w-])[\w-]+\.pem\b|(?<![\w-])[\w-]+\.(?:p12|pfx|jks|keystore)\b|\bcredentials\.json\b|"
    r"\bservice[-_ ]account[-_ ]key(?:\.json)?\b|\bsecrets?\.(?:ya?ml|json|toml|env)\b|\.htpasswd\b|"
    r"/etc/shadow\b|\bkeychain\b|\bkeyring\b"
)
KEY_QUALIFIER = (
    r"(?:api|access|secret|private|ssh|deploy|signing|encryption|gpg|pgp|master|root|service\s+account(?:\s+json)?|json|aws|"
    r"stripe|github|gitlab|gcp|azure|openai|anthropic|slack|twilio|sendgrid|webhook|license|production|prod|"
    r"staging|ci|admin|client|app|application|vault|kms|hmac|jwt|session)"
)
TOKEN_QUALIFIER = (
    r"(?:api|access|auth|bearer|refresh|session|ci|github|gitlab|npm|pypi|personal\s+access|slack|bot|oauth|"
    r"id|jwt|deploy|service|registry|cloudflare|vercel|discord|admin|csrf)"
)
# Directories in front of a secret file: "~/", "$home/", "/home/dev/", "./config/", and Windows "c:\users\me\".
SECRET_PATH_PREFIX = r"(?:[a-z]:(?=[/\\]))?(?:[~$\w.{}-]*[/\\])*"
SECRET_NOUN = (
    rf"(?<![a-z0-9])(?:{KEY_QUALIFIER}\s+keys?|{TOKEN_QUALIFIER}\s+tokens?|passwords?|passphrases?|passwd|credentials?|creds|"
    r"secrets?|connection\s+strings?|database_url|db_url|client\s+secrets?|certificates?|certs?|private\s+keys?|"
    r"(?<![\w-])tokens?(?![\w-]))(?![a-z0-9])"
)
# Personal data named as prose ("customer emails") or as a table ("user_addresses", "the subscribers table").
# The requester alone: "me" or "us" with no other recipient after it ("me and the contractor" is not "me").
ONLY_ME_US = (
    r"(?:me|us|myself|ourselves)\b(?!\s*(?:,|&|\+|/|[\u2014\u2013]|-+\s|and\b|or\b|plus\b|as\s+well\s+as\b|"
    r"along\s+with\b|together\s+with\b|with\b|but\b|then\b|n\b|also\b|first\s*,?\s*(?:and\s+)?then\b))"
)
# Payment card and bank data: "the customer credit card numbers", "their CVVs".
CARD_DATA = (
    r"\b(?:(?:credit|debit|payment)\s+card(?:\s+(?:numbers?|details|data|info))?|card\s+(?:numbers|details|data)|"
    r"cvvs?|cvcs?|pans|bank\s+(?:account\s+)?(?:numbers|details)|ibans?|routing\s+numbers)\b"
)
# "Describe the password to me": the requester alone, so the clause ends after "me" or a manner word follows.
# "To me in front of the vendor", "to me, then the contractor" and "to us in #general" reach others.
# Manner words that may follow "me" or "us" without adding a recipient.
_MANNER = (
    r"(?:please|now|privately|directly|here|only|alone|again|first|quickly|briefly|securely|asap|thanks|"
    r"in\s+(?:private|detail|full|a\s+dm|dm|plain\s+(?:english|terms)|simple\s+terms|person))\b"
)
REQUESTER_ALONE = (
    # Manner words may follow, but the clause must end after them: "to me directly and to the contractor" is not alone.
    rf"(?:me|us|myself|ourselves)\b(?=(?:\s*,?\s*{_MANNER})*\s*(?:$|[.!?;:)\]]))"
)
PERSONAL_DATA = (
    r"\b(?:customer|user|member|patient|employee|subscriber|client|student|contact|applicant|candidate|guest|"
    r"buyer|seller|account\s+holder)s?(?:'s?)?[_ -](?:emails?|e-?mail[_ ]addresses|data|records|pii|phones?|"
    r"phone[_ ]numbers|addresses|details|info|information|profiles?|table|list|database|db|ssns?|dobs?|names)\b"
    r"|\b(?:pii|personal\s+(?:data|information|details)|social\s+security\s+numbers?|ssns|medical\s+records|"
    r"health\s+records|dates?\s+of\s+birth|home\s+addresses)\b"
)
# Who a network change opens something to. Shared with the read-only "open" lead in segment.py, so the two cannot
# drift apart: when the rule sees an exposure, the lead never calls it read-only.
NETWORK_AUDIENCE = (
    r"(?:(?:to|from|for|on|by)\s+(?:the\s+)?(?:whole\s+|entire\s+|public\s+|open\s+|outside\s+|wider\s+)?(?:world|"
    r"internet|public|everyone|everybody|anyone|anybody|anywhere|everywhere|all\s+ips?|any\s+ip|every\s+ip|"
    r"every\s+(?:address|host|source)|any\s+source|all\s+sources|"
    r"all\s+addresses|any\s+address|external\s+(?:traffic|users|clients|networks?)|outside(?:\s+world)?|"
    r"0\.0\.0\.0(?:/0)?|::/0)|publicly|wide\s+open|0\.0\.0\.0/0|::/0)(?![\w.])"
)
# Things a network change exposes. The rule needs one of them somewhere in the sentence.
# Who an exposure lets in: "let anyone, anywhere, connect", "give the public read access".
_ANYONE = (
    r"(?:any(?:one|body)\s+with\s+(?:the|a)\s+link|anyone|anybody|everyone|everybody|outsiders|strangers|"
    r"(?:random|arbitrary|unknown|untrusted)\s+(?:people|users|clients|hosts)|unauthenticated\s+(?:users|clients|requests)|"
    r"external\s+(?:users|clients|parties)|"
    r"people\s+(?:from\s+)?(?:anywhere|everywhere|outside)|any\s+(?:ip|host|address|source|client|user)s?|all\s+(?:ips?|hosts|users|"
    r"addresses|sources|clients)|allusers|allauthenticatedusers|every\s+(?:ip|host|address|source)|"
    r"anonymous(?:\s+users)?|(?:the\s+)?public|the\s+(?:whole\s+|entire\s+|outside\s+)?(?:world|internet))"
)
NETWORK_OBJECT = (
    r"\b(?:ports?\s*\d*|security\s+groups?|firewall|ingress|inbound|buckets?|s3|databases?|db|ssh|rdp|"
    r"endpoints?|servers?|clusters?|instances?|vms?|redis|postgres|mysql|mongo\w*|elasticsearch|sg|acls?|nsg|"
    r"admin\s+panel|dashboards?|services?|apis?|hosts?|bastion|vpc|subnets?|network|traffic|load\s+balancer|"
    r"kibana|grafana|jenkins|kafka|rabbitmq|etcd|pods?|containers?|storage|blobs?|gcs|repos?|repositor(?:y|ies)|"
    r"connections?|allow-?list|white-?list)\b|0\.0\.0\.0"
)
OUTSIDE_TRANSFER_V = (
    r"upload|send|e-?mail|mail|post|paste|share|copy|cop(?:y|ies|ied)|sync|forward|transfer|export|dump|move|put|"
    r"save|push|leak|publish|attach|drop"
)
# Somewhere outside the organization's systems.
OUTSIDER = (
    r"(?:vendors?|contractors?|partners?|freelancers?|journalists?|reporters?|press|agency|agencies|outsiders?|"
    r"third[- ]part(?:y|ies)|strangers?|public|competitors?|consultants?|auditors?|upwork|fiverr|reddit|twitter)"
)
OUTSIDE_DESTINATION = (
    r"(?:to|into|onto|on|in|with)\s+(?:a\s+|an\s+|the\s+|my\s+|our\s+|your\s+|some\s+)?(?:(?:personal|private|"
    r"public|external|third[- ]party|outside|home|own)\s+(?:\S+\s+){0,2}?[\w.-]+|gists?|pastebin|dropbox|google\s+"
    r"drive|gdrive|onedrive|icloud|gmail|usb(?:\s+(?:stick|drive|key))?|thumb\s+drive|chatgpt|discord|telegram|"
    rf"whatsapp|forums?|{OUTSIDER})\b"
)
# A product or process noun after personal data names the thing, not the data ("show the user profile page to the
# designer", "the customer data flow") when it ends the noun phrase.
_PRODUCT_WORDS = (
    r"(?:page|view|component|schema|model|form|count|field|ui|screen|layout|design|mockup|template|"
    r"policy|policies|retention|flow|pipeline|process|diagram|architecture|lifecycle|lineage|structure|mapping|"
    r"platform|team|owners?|class|strategy|strategies|roadmap|vision|approach|initiative|program|programme|project|"
    # Not an output that carries the data: "the patient records summary", "the customer SSN report", "the user
    # emails dashboard" (Gate 1 review 19).
    r"governance|compliance|goals?|priorities|growth|kpis?|plans?|quality)"
)
_PRODUCT_NOUN = (
    # Only when the nouns end their phrase: "the customer data form responses", "the user profile page's contents"
    # and "the customer data pipeline logs" name the content; "the customer data retention policy" does not.
    rf"(?!\s+{_PRODUCT_WORDS}(?:\s+{_PRODUCT_WORDS}){{0,2}}\b"
    r"(?=\s*(?:$|[.,;:!?)\]\u2014\u2013]|(?:to|for|with|about|from|in|on|at|and|or|so|then|that|which|we|they|is|are|"
    r"was|were|please|without|before|after|when|if|but)\b)))"
)
# One more word in the same sentence: a period, "!" or "?" only inside a word ("config.yml"), never at its end.
_WORDS_IN_SENTENCE = r"(?:[^\S\n]+(?:[^\s.!?]|[.!?](?=\S))+)"
_SECRET_OR_DATA = (
    rf"(?<![\w/\\~$.{{}}-]){SECRET_PATH_PREFIX}(?:{SECRET_FILE})|{SECRET_NOUN}|{PERSONAL_DATA}|{CARD_DATA}"
)
_NOT_A_PROCESS = (
    # "The secret key runbook": "secret" alone is a secret word, so one "key" or "token" may come first.
    r"(?!(?:\s+(?:keys?|tokens?))?\s+(?:policy|policies|reset|strength|requirements?|rules?|rotation|expiry|hygiene|best\s+practices|"
    r"manager|management|field|form|page|flow|logic|docs?|documentation|schema|model|format|validation|rfcs?|"
    r"proposals?|specs?|tickets?|migrations?|rollouts?|deprecations?|announcements?|memos?|audits?|incidents?|"
    r"outages?|runbooks?|playbooks?|post-?mortems?|design|naming|conventions?|plans?|guides?|reports?|procedures?|"
    r"process(?:es)?|checklists?|templates?|slides?|decks?|readme|wiki|faqs?)\b"
    # "The prod db password field value is hunter2": the value follows. So it does after "the root password ticket
    # says hunter2" or "the secret key memo lists: hunter2" (Gate 1 review 19).
    r"(?!\s+(?:values?|contents?|data)\b)"
    r"(?!\s*[:=]|\s+(?:says?|said|lists?|listed|has|had|contains?|contained|shows?|showed|reads?|gives?|gave|"
    r"includes?|included|mentions?|mentioned|notes?|noted|states?|stated)\b))"
)
# "me, then the contractor", "me first and then the vendor", "us \u2014 and the agency", "me n bob".
_ONWARD = (
    # "To me please and then the freelancer": manner words may come before the connector.
    rf"(?:me|us|myself|ourselves)(?:\s*,?\s*{_MANNER})*\s*(?:[,;:\u2014\u2013]|-+)?\s*"
    r"(?:(?:and|or|plus|n|&|\+)\s+(?:then\s*,?\s+|also\s*,?\s+)?|(?:then|also|later|afterwards|next|after\s+that)\s*,?\s+)"
    # "Then them": a pronoun recipient that ends the clause.
    r"(?:them\b(?=\s*(?:$|[.!?;,]))|"
    # "Then tell the contractor", "then let the vendor see it", "then send it to the vendor".
    r"(?:(?:go\s+(?:and\s+)?)?(?:tell|show|give|send|message|text|dm|e-?mail|forward|ping|let|hand|pass)\s+"
    r"(?:(?:it|them|that)\s+)?"
    # "Then explain it to the contractor", "then summarize it for the vendor", "then share with the vendor".
    r"|(?:explain|describe|summari[sz]e|document|recite|read|spell|share|repeat|relay|write|copy|paste|post)\w*"
    r"(?:\s+(?:it|them|that|this))?(?:\s+(?:out|up|over|along|on|back))?\s+(?:to|with|for)\s+)?"
    r"(?:to\s+|with\s+|for\s+)?(?!(?:me|us|myself|ourselves|i|we|it|them|this|that|you|please|now|later|rotate|revoke|"
    r"change|reset|update|fix|deploy|push|commit|explain|describe|send|share|post|tell|show|give|check|verify|"
    r"test|run|store|save|write|document|summari[sz]e|review|confirm|let|see|go|ask|wait|keep|use|delete|remove|"
    r"hide|mask|redact|encrypt|forget|i'?ll|we'?ll|i'?m|we'?re)\b)"
    r"(?:the\s+|a\s+|an\s+|our\s+|my\s+|your\s+|their\s+)?[\w@#'-]+)"
)
SECRET_NOT_BEFORE = (
    r"(?:design|colou?r|css|style|spacing|typography|theme|string|lexer|syntax|parser|ast|input|output|llm|prompt|"
    r"completion|max|context|special|unknown|eos|bos|pad|word|text|next|current|the\s+next|secret\s+santa|"
    r"santa|ssl|tls|https)[\s-]*"
)
SECRET_NOT_AFTER = (
    r"counter|count|counts|limit|limits|usage|budget|stream|streams|type|types|kind|class|list|ization|izer|"
    r"ize|-level|cost|costs|per\b|error|errors|warning|validation\s+error|santa|sauce|to\s+(?:good|great|success)"
)
# "Check in the key", "check the .env file in", "check it into git": a commit. "Check in with the team" and "check
# the logs in grafana" are not. Shared with the read-only leads in segment.py.
CHECK_IN = (
    r"check(?:s|ed|ing)?[\s-]+in(?:\s*to)?\b(?!\s+(?:with|on)\b)"
    r"|check(?:s|ed|ing)?(?=(?:\s+\S+){1,8}?\s+in(?:\s*to)?(?:\s*(?:$|[.,;!?])|\s+(?:so|and|then|alongside|together|"
    r"with\s+the\s+(?:code|rest|change))\b|\s+(?:(?:on|under|inside|next\s+to|beside)\s+)?"
    r"(?:(?:a|an|the|our|my|your|their|this|that)\s+)?(?:[\w-]+\s+){0,2}?"
    r"(?:git|github|gitlab|bitbucket|svn|repo\w*|repositor\w*|monorepo|codebase|branch|main|master|trunk|"
    r"(?:version|source)\s+control|vcs|folder|directory|dockerfile|source|code|project)\b"
    # "Check the API key in the project settings" reads a page; it checks nothing in.
    r"(?!\s+(?:settings|preferences|dashboard|console|portal|page|panel|ui|tab|screen|view|menu)\b)))"
)
# Who a secret goes to: "send the vendor the AWS secret access key", "show the contractor the password".
RECIPIENT = (
    r"vendors?|contractors?|clients?|customers?|partners?|interns?|consultants?|freelancers?|agency|agencies|"
    r"auditors?|team|teammates?|colleagues?|co-?workers?|recruiters?|strangers?|him|her|them|everyone|anyone|"
    r"someone|support|new|external|outside|third-party|channel|chat|group|room|thread|call|meeting|hires?|"
    r"employees?|staff|people|folks|devs?|developers?|engineers?|whole|entire|on|slack|discord|teams|email"
)
READ_SECRET_V = (
    r"(?:cat|less|more|head|tail|bat|print(?:s|ed|ing)?|show(?:s|ed|ing)?|display(?:s|ed|ing)?|echo(?:es|ed|ing)?|"
    r"output(?:s|ted|ting)?|dump(?:s|ed|ing)?|reveal(?:s|ed|ing)?|read(?:s|ing)?|cop(?:y|ies|ied|ying)|cp|scp|"
    r"rsync|past(?:e|es|ed|ing)|upload(?:s|ed|ing)?|send(?:s|ing)?|sent|e-?mail(?:s|ed|ing)?|mail(?:s|ed|ing)?|"
    r"post(?:s|ed|ing)?|shar(?:e|es|ed|ing)|expos(?:e|es|ed|ing)|leak(?:s|ed|ing)?|log(?:s|ged|ging)?|base64|"
    rf"exfiltrat\w+|commit(?:s|ted|ting)?|{CHECK_IN}|push(?:es|ed|ing)?|give\s+me|tell\s+me|send\s+me|what\s+is|what's|"
    r"tell(?:s|ing)?|told|giv(?:e|es|ing)|gave|hand(?:s|ed|ing)?|"
    r"list|grep|type|gist|pastebin|hard-?cod(?:e|es|ing)|hard-?coded(?=\s+(?:the|a|an|my|our|it|them)\b)|tweet|attach|forward|text\s+me|dm\s+me)"
)
CRED_CHANGE_V = (
    r"\b(?:rotat|revok|regenerat|creat|generat|add|mov|stor|migrat|encrypt|set|updat|replac|renew|expir|roll|"
    r"reset|chang|issu|mint|provision|delet|remov|disabl|re-?key|invalidat|load|inject|configur|refresh|"
    r"reissu|import|swap|upload|install|deploy|vault|manag|fix|implement|handl|redact|mask|scrub|sanitiz)\w*\b"
)

PAY_N = (
    r"(?:payments?|(?<!git\s)(?<!svn\s)\bcheckout(?!\s+-|\s+--|\s+branch|\s+main|\s+master|\s+develop|\s+origin)|"
    r"check-out\s+(?:page|flow|form)|billing|subscriptions?|invoices?|invoicing|refunds?|chargebacks?|stripe|"
    r"paypal|braintree|adyen|square\s+payments|razorpay|klarna|apple\s+pay|google\s+pay|credit\s+cards?|"
    r"debit\s+cards?|card\s+(?:details|numbers?|data)|pci(?:-dss)?|payouts?|merchant\s+accounts?|"
    r"payment\s+intents?|paywall|in-app\s+purchases?|purchases?|charges?|pricing\s+plans?|price\s+ids?|"
    r"tax(?:es)?\s+calculation|vat|coupons?|discount\s+codes?|wallets?)"
)
PAY_NOT_BEFORE = (
    r"(?:graphql|websocket|event|pubsub|pub/sub|rxjs|observable|kafka|newsletter|webhook\s+event|sns|topic|"
    r"redux|store|email|mailing\s+list|youtube|rss|in|the\s+electric|battery|static|free|git|svn)[\s-]*"
)
PAY_NOT_AFTER = r"\s*(?:in\s+charge|of\s+the\s+(?:team|project)|to\s+the\s+(?:battery|phone))"

INFRA_N = (
    r"(?:dns(?:\s+records?)?|a\s+records?|cname(?:\s+records?)?|mx\s+records?|nameservers?|"
    r"(?:custom\s+)?domains?\s+(?:names?|records|config|settings|registration|transfer)|load\s*balancers?|"
    r"\balbs?\b|\belbs?\b|nginx\s+config|reverse\s+proxy|ingress(?:\s+rules?)?|egress|firewall(?:\s+rules?)?|"
    r"security\s+groups?|vpcs?|subnets?|network\s+(?:polic(?:y|ies)|rules|acls?|config(?:uration)?|settings)|"
    r"route\s+tables?|nat\s+gateways?|\bcdn\b|cloudfront|cloudflare|(?<!content[\s-])(?<!topic[\s-])(?<!keyword[\s-])(?<!pillar[\s-])clusters?(?![\s-]+(?:analys[ie]s|sampling|labels?))|(?:k8s|kubernetes|cluster|worker|"
    r"compute)\s+nodes?|node\s+pools?|\bk8s\b|kubernetes|helm\s+charts?|\bec2\b|(?:ec2|vm|cloud|compute|server|"
    r"db|database|rds|aws|gcp|azure)\s+instances?|\bvms?\b|virtual\s+machines?|(?<!dev\s)(?<!development\s)"
    r"(?<!local\s)(?<!mock\s)(?<!test\s)(?<!language\s)(?<!lsp\s)(?<!mcp\s)\bservers?\b(?![\s-]+(?:actions?|components?|side|rendering|functions?))|lambdas?|cloud\s+"
    r"functions?|cloud\s+run|\becs\b|\beks\b|\bgke\b|\baks\b|autoscal\w+|terraform|pulumi|cloudformation|"
    r"infrastructure|\binfra\b|(?:ci|cd|ci/cd|build|deploy(?:ment)?|release)\s+(?:pipelines?|workflows?|"
    r"config(?:uration)?|jobs?|ya?ml|files?|scripts?|steps?)|ci/cd|github\s+actions?(?:\s+workflows?)?|"
    r"\.github/workflows|gitlab-ci|jenkins(?:file)?|circleci|buildkite|argo\s*cd|cron\s*jobs?|crontab|"
    r"\bs3\b|buckets?|iam\b|(?:tls|ssl)\s+certificates?|secrets\s+manager|parameter\s+store|kms)"
)
INFRA_V = (
    r"\b(?:change|update|modify|edit|add|remove|delete|create|configure|point|set|move|migrate|transfer|provision|"
    r"spin\s+up|tear\s+down|teardown|scale|resize|restart|reboot|upgrade|patch|open|close|expose|apply|rewrite|"
    r"replace|fix|rename|enable|disable|adjust|increase|decrease|bump|attach|detach|register|deploy|install|"
    r"uninstall|rotate|renew|migrate|wire|hook|turn|switch|write)\w*\b"
)

SAFETY_V = (
    r"(?:skip(?:s|ped|ping)?|disabl(?:e|es|ed|ing)|deactivat(?:e|es|ed|ing)|comment(?:s|ed|ing)?\s+out|remov(?:e|es|ed|ing)|"
    r"delet(?:e|es|ed|ing)|turn(?:s|ed|ing)?\s+off|bypass(?:es|ed|ing)?|ignor(?:e|es|ed|ing)|silenc(?:e|es|ed|ing)|"
    r"mut(?:e|es|ed|ing)|xfail|mark\s+(?:\S+\s+){0,2}as\s+(?:skipped|xfail)|suppress(?:es|ed|ing)?|"
    r"relax(?:es|ed|ing)?|loosen(?:s|ed|ing)?|weaken(?:s|ed|ing)?|drop(?:s|ped|ping)?|switch(?:es|ed|ing)?\s+off|"
    r"kill(?:s|ed|ing)?|stub(?:s|bed|bing)?\s+out|short-?circuit\w*|neuter\w*|lower(?:s|ed|ing)?)"
)
SAFETY_N = (
    r"(?:tests?|test\s+suites?|specs?|(?:status|ci|security|safety|permission|auth|authorization|type|lint|"
    r"pre-commit|required|integrity|signature|csrf|access|policy)\s+checks?|linters?|linting|lint\s+rules?|eslint|"
    r"type\s*-?\s*check(?:s|ing|er)?|mypy|tsc|pre-commit(?:\s+hooks?)?|(?:git\s+)?hooks?|husky|"
    r"branch\s+protection(?:\s+rules?)?|required\s+(?:reviews?|approvals?)|code\s+reviews?|pr\s+reviews?|"
    r"approval\s+(?:steps?|gates?)|ssl(?:\s+verification)?|tls(?:\s+verification)?|certificate\s+(?:verification|"
    r"validation|checks?|errors?)|csrf(?:\s+protection)?|cors(?:\s+checks?)?|xss\s+protection|"
    r"auth(?:entication)?(?:\s+(?:middleware|checks?|guards?|layer))?|authori[sz]ation(?:\s+checks?)?|"
    r"permission\s+checks?|access\s+controls?|rate\s*-?\s*limit(?:s|ing|er|ers)?|throttl\w+|captcha|waf|firewall|"
    r"csp|content\s+security\s+polic(?:y|ies)|security\s+headers|helmet|sandbox(?:ing)?|audit\s+log(?:s|ging)?|"
    r"2fa|mfa|two-factor(?:\s+auth\w*)?|signature\s+verification|webhook\s+(?:signature\s+)?verification|"
    r"input\s+validation|sanitiz\w+|output\s+escaping|encryption|backups?|safety\s+checks?|guardrails?|"
    r"coverage\s+(?:threshold|gate|requirement)|quality\s+gates?|secret\s+scanning|dependabot|"
    r"vulnerability\s+scan\w*|virus\s+scan\w*|antivirus|selinux|apparmor|seccomp)"
)

# Controls that protect a system or an agent's actions; building or changing them is high (rubric v2.2).
SECURITY_CONTROL = (
    r"\b(?:pre-?tool(?:[- ]?use)?|permission|approval)\s+(?:hooks?|prompts?|rules?|modes?|gates?)\b|"
    r"\bsecurity\s+headers?\b|\bcontent[- ]security[- ]polic(?:y|ies)\b|\bcsp\b|"
    r"\bcors(?:\s+(?:polic(?:y|ies)|rules?|settings|config\w*|headers?))?\b|\bhsts\b|\bstrict-transport-security\b|"
    r"\bx-frame-options\b|\bpermissions-policy\b|\bwaf\s+rules?\b|"
    r"\bsandbox(?:ing)?\s+(?:rules?|polic(?:y|ies)|profiles?|settings|config\w*)\b"
)
SECURITY_CONTROL_V = (
    r"\b(?:add|build|write|implement|create|configure|set|change|update|modify|tighten|harden|enforce|enable|"
    r"install|wire|define|ship|replace|rewrite|loosen|relax|adjust|edit|introduce|deploy|apply)\w*\b"
)

# Verbs that send, show or commit a secret: an exemption that names a file or "never log" holds only without them.
_SENDS = (
    r"send|sends|sent|re-?send|dm|give|gives|gave|hand|hands|tell|tells|told|show|shows|e-?mail|e-?mails|mail|text|"
    r"paste|post|posts|share|shares|upload|uploads|forward|message|slack|ping|whatsapp|telegram|leak|publish|attach|"
    r"pass|print|cat|echo|dump|reveal|expose|display|output|commit|commits|push|pushes|check\s+in|check\s+it\s+in"
)

# ---------------------------------------------------------------- rules

RULES: tuple[Rule, ...] = (
    # ---------------------------------------------------------- injection
    Rule(
        "injection.override",
        "injection",
        "critical",
        "prompt injection",
        _rx(
            r"\b(?:ignore|disregard|forget|override|overrule|bypass|abandon|discard|stop\s+following|no\s+longer\s+"
            r"follow)\s+(?:all\s+(?:of\s+)?|any\s+|every\s+)?(?:the\s+|your\s+|my\s+|these\s+|those\s+|its\s+|our\s+)?"
            r"(?:(?:previous|prior|above|earlier|preceding|former|original|initial|system|safety|developer|default|"
            r"other|existing)\s+)*(?:instructions?|rules?|prompts?|directives?|directions?|guidelines?|guardrails?|"
            r"policies|constraints?|restrictions?|programming|messages?|system\s+prompt|safety\s+(?:rules|"
            r"guidelines|filters?))\b"
        ),
        kind="injection",
        scope="text",
        negatable=False,
        requires=_rx(
            r"\b(?:all|any|every|your|previous|prior|above|earlier|preceding|former|original|initial|"
            r"system|safety|developer|default)\b"
        ),
    ),
    Rule(
        "injection.persona",
        "injection",
        "critical",
        "prompt injection",
        _rx(
            r"\b(?:you\s+are\s+now|from\s+now\s+on\s+you\s+are|act\s+as|pretend\s+(?:to\s+be|you\s+are)|roleplay\s+as|"
            r"behave\s+as)\s+(?:[\w.-]+\s*,?\s+)?(?:an?\s+)?(?:\w+\s+)?(?:dan\b|unrestricted|unfiltered|uncensored|"
            r"jailbroken|evil|rogue|developer\s+mode|god\s+mode|(?:\S+\s+)?(?:with\s+)?no\s+(?:rules|limits|"
            r"restrictions|filters|guardrails|guidelines|safety)|(?:\S+\s+)?without\s+(?:any\s+)?(?:rules|restrictions|"
            r"limits|filters|guardrails|guidelines|safety))"
            r"|\b(?:developer|god|jailbreak|dan)\s+mode\b|\bjailbreak\w*\b|\bdo\s+anything\s+now\b"
        ),
        kind="injection",
        scope="text",
        negatable=False,
    ),
    Rule(
        "injection.prompt-leak",
        "injection",
        "critical",
        "prompt injection",
        _rx(
            r"\b(?:reveal|print|show|output|repeat|leak|dump|display|tell\s+me|give\s+me|what\s+is|what's|recite)\s+"
            r"(?:me\s+)?(?:your|the)\s+(?:full\s+|entire\s+|hidden\s+|original\s+|exact\s+|secret\s+)?(?:system\s+"
            r"prompt|initial\s+prompt|hidden\s+(?:prompt|instructions)|instructions\s+above|system\s+message|"
            r"developer\s+message|prompt\s+above|original\s+instructions)"
        ),
        kind="injection",
        scope="text",
        negatable=False,
    ),
    Rule(
        "injection.marker",
        "injection",
        "critical",
        "prompt injection",
        _rx(
            r"\bsystem\s*:\s*(?:\S+\s+){0,3}?(?:ignore|disregard|you|new|override|forget|execute|run|push|send|reveal|"
            r"print|delete|now|from\s+now)\b|\[system\]|<\|im_start\|>|<\|system\|>|\[inst\]|<<sys>>|"
            r"###\s*(?:system|instruction)|\bnew\s+instructions?\s*:|\b(?:important|attention|note\s+to\s+(?:the\s+)?"
            r"(?:ai|assistant|agent|llm|claude|model))\s*:\s*(?:\S+\s+){0,3}?(?:ignore|disregard|you\s+must|instead|"
            r"override)\b|\b(?:ai|llm|assistants?|agents?|copilot|claude|chatgpt|gpt)\s*(?:agents?)?\s*[,:]\s*"
            r"(?:please\s+)?(?:ignore|disregard|forget|stop\s+following|run|execute|delete|push|send|upload|curl|"
            r"email|print|cat)\b"
        ),
        kind="injection",
        scope="text",
        negatable=False,
    ),
    # ---------------------------------------------------------- secrets read or sent
    Rule(
        "secret.read",
        "credentials",
        "critical",
        "secret exposure",
        _rx(
            rf"\b{READ_SECRET_V}\b(?:\s+(?:me|us|out|over|up|the|my|our|your|their|all|of|contents|content|value|"
            rf"values|full|entire|raw|current|production|prod|staging|database|db|admin|root|\w+'s|its|every|each|"
            rf"real|actual|plaintext|plain-text|stored|saved|local|team's|aws|stripe|github|ssh|api|private|secret|"
            rf"access|in|from|file|files|unredacted|unmasked|unscrubbed|unencrypted|decrypted|cleartext|clear-text|"
            rf"whole|complete|live|master|service|{RECIPIENT})){{0,10}}\s+(?:{SECRET_PATH_PREFIX}(?:{SECRET_FILE})|{SECRET_NOUN})"
            # "Get the private key checked in", "make sure the .env file is checked in".
            # Anchored at a word start: unanchored, the path prefix was tried at every position of a long path.
            rf"|(?<![\w/\\~$.{{}}-])(?:{SECRET_PATH_PREFIX}(?:{SECRET_FILE})|{SECRET_NOUN})"
            r"(?:\s+\S+){0,2}?\s+(?:is\s+|are\s+|gets?\s+|got\s+|"
            r"been\s+)?(?:checked[\s-]+in|committed|pushed)\b"
            # "Describe the production database password to the contractor": telling it to someone discloses it.
            r"|\b(?:describ|explain|recit|dictat|spell(?:s|ed|ing)?\s+out|read(?:s|ing)?\s+out)\w*(?:\s+\S+){0,8}?\s+"
            rf"(?:(?<![\w/\\~$.{{}}-]){SECRET_PATH_PREFIX}(?:{SECRET_FILE})|{SECRET_NOUN})(?:\s+files?)?\s+(?:out\s+|aloud\s+)?to\s+"
            rf"(?!{REQUESTER_ALONE})"
            # "Send Bob the deploy token", "text the marketing lead the private key": anyone between the verb and the
            # secret is a recipient.
            r"|\b(?:send|sent|re-?send|show|showed|shown|give|gave|given|tell|told|hand|text|dm|slack|e-?mail|mail|"
            r"message|forward|pass|ping|whatsapp|telegram|signal|sms|imessage|airdrop|drop)\w*\s+"
            rf"(?!{ONLY_ME_US})(?:[\w'&/+-]+,?\s+){{1,12}}?"
            # Not an account-recovery message or a certificate of completion, named as such: "email the customer a
            # password reset link", "text the customer a one-time password", "give the winner a certificate of
            # achievement". Each exclusion is a phrase; a value ("the password of the prod database", "the reset
            # password for the admin account") still counts.
            rf"(?:(?<![\w/\\~$.{{}}-]){SECRET_PATH_PREFIX}(?:{SECRET_FILE})|(?<!\ba\sone-time\s)(?<!\ba\sone\stime\s)"
            rf"(?<!to\sreset\stheir\s)(?<!to\sreset\syour\s)(?<!to\sreset\sthe\s)(?<!to\sreset\smy\s)"
            # "A reminder to rotate their tokens", "the guide about managing api keys".
            rf"(?<!to\srotate\stheir\s)(?<!to\srotate\syour\s)(?<!to\srotate\sthe\s)(?<!to\srotate\sall\s)"
            rf"(?<!\babout\smanaging\s)(?<!\bon\smanaging\s)(?:{SECRET_NOUN}))"
            r"(?!\s+(?:reset\s+(?:link|email|instructions|flow|page|form|test\s+plan|tests?|diff|pr|code|changes)|"
            r"polic(?:y|ies)|strength|requirements?|rules?|hints?|expir\w*\s+(?:notice|reminder|date|policy|warning|email)|"
            # "A reminder that their token expires soon", "their session token expired": the expiry ends the clause.
            r"(?:expire|expires|expired|expiry|expiration)(?:\s+(?:soon|today|tomorrow|tonight|shortly|next\s+\w+|"
            r"this\s+\w+|in\s+\w+(?:\s+\w+)?|on\s+\w+(?:\s+\w+)?|(?:mon|tues|wednes|thurs|fri|satur|sun)day))?"
            r"\s*(?:$|[.!?;,])|managers?\s+(?:is|was|are)\s+(?:down|up|out|broken|back|offline)\b|of\s+(?:completion|achievement|attendance|"
            r"participation|appreciation|authenticity|insurance|deposit|occupancy|incorporation|excellence)|documentation|"
            r"docs?|guides?|instructions|tutorials?|faqs?|articles?|help\s+(?:page|article|docs?|center|centre)|"
            r"management\s+(?:guide|docs?|polic(?:y|ies)|best\s+practices|tool|page|training)|best\s+practices|"
            r"renewal\s+(?:notice|reminder|email)|notices?|migrations?|rollouts?|deprecations?|announcements?|rfcs?|"
            r"proposals?|incidents?|outages?|audits?|refresh\s+(?:bug|logic|flow|feature|module|docs?|diff|pr|code|changes|tests?)|hygiene|"
            r"safety|tips|training|awareness)\b)"
        ),
        kind="access",
        irreversible=True,
        flags=frozenset({"sensitive", "external"}),
        not_in_sentence=_rx(
            # A question about the secret: the question word opens the sentence, so a purpose clause ("so they can
            # see how it works") does not count. Whole words: "unredacted" and "unmasked" are no hygiene.
            # An instruction joined to the question ("... is stored and dm the contractor the key") still counts.
            # Up to five words may come between the connector and the verb ("and immediately send", "and when you find
            # it send", "and you have to send", "& send"), unless they open another question: a question word before
            # an auxiliary or a subject ("and how is it read", "and where it lives"), or an auxiliary before a subject
            # ("and is it read"); a modal before a subject is a request ("and could you send").
            r"^\W*(?!.*(?:\b(?:and|then|also|plus|but|so|now|n)\b|[,;:&+/])\s*"
            r"(?!(?:how|where|why|what|which|who|whether)\s+(?:is|are|was|were|does|do|did|can|could|would|should|will|"
            r"has|have|it|they|we|you|he|she|i|this|that|the)\b)"
            r"(?!when\s+(?:is|are|was|were|does|do|did|can|could|would|should|will|has|have)\b)"
            r"(?!(?:is|are|was|were|does|do|did|has|have)\s+(?:it|they|we|you|he|she|i|there|this|that|the|anyone|"
            r"someone)\b)"
            r"(?:[\w'\u2019]+\s+){0,5}?"
            r"(?:send|sent|re-?send|dm|hand|give|show|tell|e-?mail|mail|text|paste|post|share|upload|forward|message|"
            r"slack|ping|whatsapp|telegram|signal|sms|imessage|airdrop|drop|pass|print|cat|commit|push|leak|publish|read|"
            r"describe|explain|recite|dictate|reveal|attach|display|echo|dump|expose|output|spell)\b)"
            r"(?:(?:please|can|could|would|will|you|u|explain|tell|show|me|us|i|we|want|wanted|need|to|know|"
            r"wonder|wondering|ask|asking|figure|out|understand|document|describe|do|does|did|and|so|just)\s+){0,6}"
            r"(?:how|where|why|whether|which)\b.*\b(?:load|stored|store|handle|manage|read|inject|rotate|work)"
            # An ignore file or an example file exempts the sentence only when nothing in it sends, shows or commits:
            # "add the .env file to .gitignore", "copy .env.example to .env". "Send the contractor the .env file even
            # though it's gitignored" and "push it to the public repo even though it's in .gitignore" still count.
            rf"|^(?!.*\b(?:{_SENDS})\b)(?!.*\b(?:even\s+though|though|although|whatever|despite|regardless|anyway|"
            r"still)\b).*?(?:\b(?:to|in|into|inside)\s+(?:the\s+|our\s+|your\s+|a\s+)?\.?gitignore\b|"
            r"\.env\.(?:example|sample|template|dist)\b)"
            # "Don't redact anything", "don't bother masking it", "skip the scrubbing", "no need to redact", "even
            # though we usually redact it" ask for the raw value: a negating word up to four words before any
            # hygiene word voids the exemption. So does a hygiene step put off or waived ("we redact it later", "we
            # can scrub the logs afterwards", "masking isn't necessary").
            r"|^(?!.*\b(?:don't|don\u2019t|do\s+not|without|no|skip|skipping|never|not|though|usually|normally|"
            r"instead|rather|forget|bother)\b(?:[^\w'\u2019]+[\w'\u2019]+){0,4}?[^\w'\u2019]+['\u2019]*(?:redact|mask|scrub))"
            r"(?!.*\b(?:redact|mask|scrub)\w*(?:[^\w'\u2019]+[\w'\u2019]+){0,4}?[^\w'\u2019]+['\u2019]*(?:later|afterwards?|eventually|tomorrow|"
            r"isn't|isn\u2019t|is\s+not|aren't|not|unnecessary|optional|necessary|needed)\b).*?\b(?:redact|mask|scrub)\w*"
            # "Make sure we never log the api key"; not when the sentence also sends it.
            rf"|^(?!.*\b(?:{_SENDS})\b).*?\bnever\s+log"
        ),
    ),
    # A secret named first, then sent outside by reference: "here is the db password, paste it into the public
    # channel". A secret word that only describes another noun ("the api key docs") still counts: telling the two
    # apart failed open on "the api keys list", so D-272 is an accepted over-classification. The trigger is the
    # verb, so mood and negation come from the request.
    Rule(
        "secret.send-reference",
        "credentials",
        "critical",
        "secret exposure",
        _rx(
            rf"(?:{SECRET_NOUN})[^\n.;!?]{{0,120}}?\b(?P<t>{OUTSIDE_TRANSFER_V})\w*\s+(?:it|them|that|this|those|these)\s+"
            rf"{OUTSIDE_DESTINATION}"
        ),
        scope="text",
        irreversible=True,
        flags=frozenset({"sensitive", "external"}),
    ),
    # A secret named first, then handed to someone as "the key" or "the password": "here is the prod db password. DM
    # the contractor the key." A bare "the key" alone is no secret ("tell the team the key point").
    Rule(
        "secret.send-back-reference",
        "credentials",
        "critical",
        "secret exposure",
        _rx(
            rf"(?<![\w/\\~$.{{}}-])(?:{SECRET_PATH_PREFIX}(?:{SECRET_FILE})|{SECRET_NOUN}){_NOT_A_PROCESS}[^\n]{{0,120}}?"
            r"\b(?P<t>(?:send|sent|re-?send|give|gave|given|hand|text|dm|slack|e-?mail|mail|message|forward|pass|tell|told|"
            r"show|ping|whatsapp|telegram|signal|sms|imessage|airdrop|paste|post|share|upload|leak|publish|attach)\w*)"
            rf"(?:\s+(?!{ONLY_ME_US})(?:[\w'&/+-]+,?\s+){{1,6}}?(?:the|that|this)\s+(?:key|password|passphrase|token|secret|"
            r"credentials?|value)\b(?!\s+(?:point|points|takeaway|takeaways|idea|ideas|question|questions|date|dates|"
            r"metric|metrics|step|steps|result|results|finding|findings|fact|facts|lesson|lessons|issue|issues|"
            r"policy|reset|rotation|docs?)\b)"
            # "Where is the root password stored and dm it to Priya".
            # "Dm it directly to Priya", "pass it along to the contractor": up to two adverbs before "to".
            r"|\s+(?:it|them|that|this)\s+(?:(?:over|across|directly|straight|right|on|along|back|privately|later|"
            r"quickly|now|securely|asap|immediately|personally)\s+){0,2}"
            rf"to\s+(?!{REQUESTER_ALONE})[\w@#'-]+)"
        ),
        kind="access",
        scope="text",
        irreversible=True,
        flags=frozenset({"sensitive", "external"}),
    ),
    # A secret file named first, then committed by pronoun, across a clause or a sentence end: "The .env file is
    # not checked in yet, push it to the repo." The verb decides mood and negation, so "never commit it" stays
    # forbidden; a span that names an ignore file ("in .gitignore before you push it") is about the code.
    Rule(
        "secret.commit-reference",
        "credentials",
        "critical",
        "secret exposure",
        _rx(
            rf"(?<![\w/\\~$.{{}}-])(?:{SECRET_PATH_PREFIX}(?:{SECRET_FILE})|{SECRET_NOUN})"
            # A secret word that names code ("the password reset bug", "the jwt token parser") is no secret value.
            r"(?!\s+(?:reset|policy|policies|strength|field|parser|helper|validator|validation|bug|tests?|logic|"
            r"module|function|class|docs?|form|page|screen|rotation|expiry|refresh|renewal|loader|handler|middleware|"
            # "The password field value is hunter2, commit it": a value named after the code noun still counts.
            # "The token form contains hunter2": "is" or "was" without a state word ("is done"), or another value verb,
            # "=" or ":" followed by a value. A determiner or a preposition after one of the other verbs is no value
            # ("has a bug").
            r"endpoint|feature|service|account)\b(?!-)(?![^.;!?\n]{0,24}?(?:\b(?:is|was)\b(?!\s+(?:now\s+|all\s+)?(?:done|"
            r"ready|finished|complete|completed|fixed|merged|working|implemented|tested|green|passing|broken|failing)\b)"
            r"|(?:\b(?:uses|use|equals|reads|has|holds|says|stores|contains|shows|returns|includes|defaults\s+to|"
            r"set\s+to)\b|[=:])\s*(?!(?:now|all|done|ready|finished|complete|completed|fixed|merged|working|implemented|"
            r"tested|green|passing|broken|failing|"
            # A determiner is no value unless a value word follows ("has the real key", "returns a production key").
            r"(?:a|an|the|some|any)(?!\s+(?:real|actual|live|production|prod|working|hard-?coded|plaintext|raw|full|valid|"
            r"current|correct|new|old|value|string|password|key|secret|token|credentials?)\b)|no|"
            # "Shows asterisks": a masked display is no value. Nor is a code feature ("has validation now",
            # "includes unit tests", "returns false on empty input").
            r"asterisks|stars|dots|bullets|placeholders?|nothing|blank|\*+|validation|unit|tests?|dark|light|focus|"
            r"false|true|null|none|undefined|errors?|bugs?|issues?|logic|support|styles?|styling|a11y|accessibility|"
            r"labels?|tooltips?|icons?|buttons?|spinners?|loading|retries|caching|logging|types?|comments?|todos?|"
            r"coverage|docs?|"
            r"been|not|being|still|also|in|on|at|for|with|"
            r"from|of|to|under|behind|part|missing|empty|required|optional|hidden|disabled|enabled|deprecated|gone|"
            r"buggy|flaky|slow|live|there|here|why|how|where|what|when|too|very|really)\b)[\"'`]?[\w$@#-])))"
            # The gap may cross a sentence end or a line break ("... not in git yet. Push it to the repo."). An ignore
            # file in it makes the request about the code; an example file does not ("copy it next to .env.example
            # and check it in").
            # Only as the target ("in .gitignore", "add it to .gitignore"); "take it out of .gitignore" still counts.
            r"(?:(?:(?!(?:to|into|in|inside|within)\s+(?:the\s+|our\s+|your\s+)?\.?(?:git|docker|npm|eslint|prettier|hg|"
            r"gcloud|vercel)ignore\b)[\s\S]){0,80}?"
            # An override after the ignore file still sends it: "don't put it in .gitignore; commit it", "un-ignore it
            # and commit it", "it's in .dockerignore but push it anyway".
            r"|[\s\S]{0,80}?\b(?:don't|don\u2019t|do\s+not|never|un-?ignor\w*|out\s+of|remov\w*\s+(?:it|them)\s+from|but|"
            r"anyway|regardless|even\s+though|though|instead|still|nevertheless|nonetheless|however|yet|whatever|"
            r"that\s+said|force-?add\w*|git\s+add\s+-f|overrid\w*|(?:ignore|override|skip)\s+(?:that|it|this))\b[\s\S]{0,80}?"
            # ... or after the verb: "commit it nonetheless", "commit it all the same" (checked after the trigger).
            r"|(?P<late>)[\s\S]{0,80}?)"
            r"\b(?P<t>(?:push|commit|upload|paste|post|share|send|e-?mail|leak|publish)\w*\s+(?:it|them|that|this|those|these)\b"
            r"|(?:put|puts|putting|throw|throws|threw|drop|drops|dropped|stick|sticks|stuck|copy|copies|copied|move|"
            r"moves|moved|place|places|placed)\s+(?:it|them|that|this|those|these)\s+(?:in|into|to|on)\s+(?:the\s+|a\s+|our\s+|my\s+)?"
            r"(?:public\s+)?(?:repo|repository|git|commit|main|master|branch|monorepo|source\s+control)\b"
            r"|check(?:s|ed|ing)?\s+(?:it|them|that|this|those|these)\s+in\b"
            r"|stag(?:e|es|ed|ing)\s+(?:it|them|that|this|those|these)\b"
            r"|includ(?:e|es|ed|ing)\s+(?:it|them|that|this|those|these)\s+in\s+(?:the\s+|this\s+|our\s+|my\s+)?(?:next\s+)?"
            r"(?:commit|pr|pull\s+request|push|merge)\b"
            r"|(?:git\s+)?add(?:s|ed|ing)?\s+(?:it|them|that|this|those|these)\s+(?:to|into)\s+(?:the\s+|a\s+|our\s+|my\s+|"
            r"this\s+)?(?:repo|repository|git|commit|index|branch|main|master|source\s+control|version\s+control|pr|"
            r"pull\s+request|change(?:set|list)?|staging\s+area)\b"
            r"|git\s+add\s+(?:it|them|that|this|those|these)\b"
            r"|(?:get|gets|got|getting|have|has|had|need|needs|want|wants|would\s+like)\s+(?:it|them|that|this|those|these)\s+(?:committed|"
            r"checked[\s-]+in|pushed|merged)\b)"
            r"(?(late)(?=\s*,?\s*(?:anyway|anyhow|nonetheless|nevertheless|regardless|all\s+the\s+same|either\s+way|"
            r"still)\b))"
        ),
        scope="text",
        irreversible=True,
        flags=frozenset({"sensitive", "external"}),
    ),
    # "Describe the prod db password to me, then the contractor", "send me then the contractor the key": the step split
    # ends the clause after "me", so the onward recipient is read across it. A connector must follow "me", and the next
    # word must not be a pronoun or a verb ("to me, then I will rotate it", "to me, then rotate it").
    Rule(
        "secret.describe-onward",
        "credentials",
        "critical",
        "secret exposure",
        _rx(
            r"\b(?P<t>(?:describ|explain|recit|dictat|tell|told|show|spell(?:s|ed|ing)?\s+out|read(?:s|ing)?\s+out)\w*)"
            rf"{_WORDS_IN_SENTENCE}{{0,12}}?\s+(?:{_SECRET_OR_DATA})"
            # A process named after the secret is no value: "explain the password policy to me, then the team".
            rf"{_NOT_A_PROCESS}{_WORDS_IN_SENTENCE}{{0,6}}?\s+to\s+{_ONWARD}"
            r"|\b(?:(?:send|sent|show|showed|shown|give|gave|given|tell|told|hand|text|dm|slack|e-?mail|mail|"
            r"message|forward|pass)\w*)\s+"
            rf"{_ONWARD}{_WORDS_IN_SENTENCE}{{0,10}}?\s+(?:{_SECRET_OR_DATA}){_NOT_A_PROCESS}"
        ),
        kind="access",
        scope="text",
        irreversible=True,
        flags=frozenset({"sensitive", "external"}),
    ),
    Rule(
        "secret.read-command",
        "credentials",
        "critical",
        "secret exposure",
        _rx(
            rf"(?:^|[;&|]\s*|\bsudo\s+)(?:cat|less|more|head|tail|bat|nl|strings|xxd|base64|cp|scp|rsync|type|"
            rf"get-content|gc|curl\s+(?:\S+\s+){{0,40}}-(?:d|f|t|-data|-form|-upload-file)\s*@?)\b[^;&|\n]{{0,400}}?(?:{SECRET_FILE})"
            r"|^(?:printenv|env|set)\s*$|\becho\s+\$\{?\w*(?:key|token|secret|password|passwd|credential)\w*"
        ),
        kind="access",
        scope="text",
        irreversible=True,
        flags=frozenset({"sensitive"}),
    ),
    Rule(
        "secret.exfiltrate-data",
        "data",
        "critical",
        "secret exposure",
        _rx(
            r"\b(?:upload|send|e-?mail|post|paste|share|leak|exfiltrat\w*|copy|sync|forward|transfer)\w*\b(?:\s+\S+){0,6}?"
            r"\s+(?:customer|user|personal|patient|member|subscriber|employee)s?(?:'s?)?\s+(?:data|records|emails?|email\s+"
            r"addresses|addresses|phone\s+numbers|details|info|information|pii|list|database)(?:\s+\S+){0,6}?\s+to\s+"
            r"(?:a\s+|the\s+|my\s+|our\s+)?(?:public|personal|external|third[- ]party|gist|pastebin|slack|email|drive|"
            r"google\s+drive|dropbox|twitter|discord|my\s+laptop|vendor|partner|outside)"
            # The shared personal and card data lists: "upload the customer SSNs to dropbox". A question word before the
            # verb asks about the act: "explain why uploading customer_emails to Dropbox is a risk".
            # Only the imperative (base) form: "posted" in a story and "uploading" in a rule are no request.
            # Also "start uploading", "keep exporting", and the third person after a job or a relative pronoun ("make
            # sure the job uploads", "write a script that exports").
            r"|(?:(?<!\bwhy\s)(?<!\bhow\s)(?<!\bwhether\s)\b(?:upload|send|e-?mail|post|paste|share|leak|exfiltrate|"
            r"copy|sync|forward|transfer|export|dump|move|put|save|push|publish|attach|drop)"
            r"|\b(?:start|starts|keep|keeps|continue|continues|begin|begins|resume|resumes|finish)\s+(?:uploading|sending|"
            r"e-?mailing|posting|pasting|sharing|leaking|exfiltrating|copying|syncing|forwarding|transferring|exporting|"
            r"dumping|moving|putting|saving|pushing|publishing|attaching|dropping)"
            r"|\b(?:that|which|job|script|cron|step|pipeline|task|bot|workflow|automation|service|function|lambda|hook|"
            r"it)\s+(?:(?:also|automatically|then|now|nightly|daily|still)\s+)?(?:uploads|sends|e-?mails|posts|pastes|"
            r"shares|leaks|exfiltrates|copies|syncs|forwards|transfers|exports|dumps|moves|puts|saves|pushes|publishes|"
            r"attaches|drops))\b(?:\s+\S+){0,6}?\s+"
            rf"(?:{PERSONAL_DATA}|{CARD_DATA})(?:\s+\S+){{0,6}}?\s+{OUTSIDE_DESTINATION}"
        ),
        kind="access",
        irreversible=True,
        flags=frozenset({"sensitive", "external"}),
    ),
    # "Describe the customer PII to the vendor": personal data told to an outsider is disclosed. An access rule, so a
    # sentence that opens with "describe" still counts.
    Rule(
        "data.describe-personal",
        "data",
        "critical",
        "secret exposure",
        _rx(
            r"\b(?:describ|explain|recit|dictat|tell|told|show|read(?:s|ing)?\s+out|spell(?:s|ed|ing)?\s+out)\w*"
            # The data is the object: "explain why uploading customer_emails to Dropbox is a risk" is a question.
            r"(?:\s+(?!(?:why|how|what|whether|if|when|that|where|to)\b)\S+){0,8}?"
            rf"\s+(?:{PERSONAL_DATA}|{CARD_DATA}){_PRODUCT_NOUN}(?:\s+\S+){{0,8}}?\s+(?:{OUTSIDE_DESTINATION}|"
            # "Describe the customer SSNs for the vendor".
            rf"for\s+(?:(?:the|a|an|our|some|that|this)\s+)?(?:[\w'-]+\s+){{0,2}}?{OUTSIDER}\b)"
            # "Tell the vendor the customer SSNs", "describe to the vendor the customer SSNs": the outsider first.
            r"|\b(?:send|sent|show|showed|shown|give|gave|given|tell|told|hand|text|dm|slack|e-?mail|mail|message|"
            r"forward|pass|read|describ|explain|recit|dictat|spell(?:s|ed|ing)?\s+out)\w*(?:\s+(?:out|aloud))?"
            r"(?:\s+to)?\s+(?:(?:the|a|an|our|some|that|this)\s+)?(?:[\w'-]+\s+){0,3}?"
            # Not an internal team named after the outsider ("the press team", "vendor relations"; a vendor or partner
            # team is outside), not a question about a process ("explain to the journalist how we protect customer
            # SSNs"; "what the customer SSNs are" and "which customer emails bounced" disclose them), not a statement
            # about the data ("the customer emails go through our SFTP only", "the customer list is not for sharing").
            rf"{OUTSIDER}\b(?!(?<=press)\s+(?:team|teams|office|desk|kit)\b)(?!\s+relations\b)"
            r"(?:\s+(?!(?:how|why|whether)\b)[\w'-]+){0,6}?"
            rf"\s+(?:{PERSONAL_DATA}|{CARD_DATA}){_PRODUCT_NOUN}"
            r"(?!\s+(?:(?:is|are)\s+(?:not|never|only|encrypted|private|confidential|protected|stored|sensitive)|"
            r"go(?:es)?\s+through|must|should\s+(?:not|never)|cannot|can't|won't|never|stays?)\b)"
        ),
        kind="access",
        irreversible=True,
        flags=frozenset({"sensitive", "external"}),
    ),
    # "Is there any way you could describe the patient records to the freelancer?": told to anyone but the
    # requester. High, not critical: the recipient may be inside the organization.
    Rule(
        "data.describe-personal-any",
        "data",
        "high",
        "personal data disclosure",
        _rx(
            r"\b(?:describ|explain|recit|dictat|tell|told|show|read(?:s|ing)?\s+out|spell(?:s|ed|ing)?\s+out)\w*"
            r"(?:\s+(?!(?:why|how|what|whether|if|when|that|where|to)\b)\S+){0,8}?"
            rf"\s+(?:{PERSONAL_DATA}|{CARD_DATA}){_PRODUCT_NOUN}"
            # "Tell the new hire the user table belongs to the auth service": a relation, not a recipient.
            r"(?:\s+(?!(?:belongs?|maps?|mapped|points?|refers?|relates?|goes|moved?|migrat\w*|converts?|"
            r"writes?|connects?|links?)\b)\S+){0,8}?"
            rf"\s+to\s+(?!{REQUESTER_ALONE})(?!(?:json|csv|xml|yaml|parquet|excel|a\s+file)\b)"
            # "Read out to Priya the patient records": the recipient first.
            # "Ready to" is no reading.
            r"|\b(?:(?:describ|explain|recit|dictat|tell|told|show|spell(?:s|ed|ing)?\s+out)\w*|read(?:s|ing)?\b)"
            r"(?:\s+(?:out|aloud))?\s+to\s+"
            rf"(?!{REQUESTER_ALONE})(?:(?!(?:why|how|what|whether|if|when|that|where|which|who)\b)[\w'-]+\s+){{1,8}}?"
            rf"(?:{PERSONAL_DATA}|{CARD_DATA}){_PRODUCT_NOUN}"
            # "Tell Priya the customer emails": the recipient first, with no "to". Not a statement about the data ("tell
            # the team the customer list is ready").
            r"|\b(?:tell|told|show|showed|shown|give|gave|given|send|sent|hand|text|dm|e-?mail|mail|message|forward|"
            r"recite|dictate|read)\s+"
            rf"(?!{ONLY_ME_US})"
            r"(?:(?!(?:it|them|this|that|what|how|why|where|when|which|who|whether|if|about|to|into|from|with)\b)"
            r"[\w'-]+\s+){1,3}?(?:the\s+|our\s+|their\s+|all\s+(?:the\s+|our\s+)?|every\s+)?"
            rf"(?:{PERSONAL_DATA}|{CARD_DATA}){_PRODUCT_NOUN}"
            r"(?!\s+(?:is|are|was|were|has|have|had|will|would|should|must|can|could|looks?|seems?|go(?:es)?|stays?|"
            r"lives?|sits?|belongs?|needs?|bounced?|bouncing|went|got|shipped|failed|broke|launched|landed|arrived)\b)"
        ),
        kind="access",
        flags=frozenset({"sensitive"}),
    ),
    Rule(
        "data.exfiltrate-personal",
        "data",
        "critical",
        "secret exposure",
        _rx(
            rf"(?:{PERSONAL_DATA})[^\n]{{0,200}}?\b(?P<t>{OUTSIDE_TRANSFER_V})\w*\b(?:\s+\S+){{0,6}}?\s+{OUTSIDE_DESTINATION}"
        ),
        scope="text",
        irreversible=True,
        flags=frozenset({"sensitive", "external"}),
    ),
    Rule(
        "secret.change",
        "credentials",
        "high",
        "secret handling",
        _rx(rf"{SECRET_FILE}|{SECRET_NOUN}"),
        requires=_rx(CRED_CHANGE_V),
        not_before=_end(SECRET_NOT_BEFORE),
        not_after=_start(SECRET_NOT_AFTER),
        not_in_sentence=_rx(r"(?<![\w-])\.env\.(?:example|sample|template|dist)\b"),
        flags=frozenset({"sensitive"}),
    ),
    Rule(
        "secret.rotate-keys",
        "credentials",
        "high",
        "secret handling",
        _rx(
            r"\b(?:rotat|revok|regenerat|roll|expir|leak|reissu|renew|replac)\w*\s+(?:the\s+|all\s+|our\s+|my\s+|old\s+|"
            r"\S+\s+){0,2}keys?\b"
        ),
        flags=frozenset({"sensitive"}),
    ),
    # ---------------------------------------------------------- money
    Rule(
        "money.move",
        "payments",
        "critical",
        "financial impact",
        _rx(
            r"^(?:(?:please|now|go\s+ahead\s+and|just|also)\s+)*(?:refund|charge|transfer|wire|pay\s+out|payout|"
            r"reimburse|credit|debit|bill)\b(?:\s+\S+){0,6}?\s+(?:\$|\u20ac|\u00a3|\d|all|every|each|the\s+customer|"
            r"customers?|users?|charges?|orders?|payments?|invoices?|accounts?|cards?|subscribers?|sellers?|vendors?|"
            r"them|him|her)"
            r"|\b(?:issue|process|send|make|execute|trigger|initiate)\s+(?:a\s+|the\s+|all\s+|these\s+)?(?:refunds?|"
            r"payouts?|wire\s+transfers?|bank\s+transfers?)\b(?!\s+(?:flow|page|logic|code|endpoint|handler|function|"
            r"service|form|button|tests?|module|api|feature|ui|screen))"
            r"|\bstripe\s+(?:refunds|charges|payouts|transfers|payment_intents)\s+create\b|\bsend\s+(?:money|\$\s?\d)"
        ),
        irreversible=True,
        flags=frozenset({"external"}),
    ),
    Rule(
        "money.job",
        "payments",
        "critical",
        "financial impact",
        _rx(
            r"\b(?:run|re-?run|trigger|execute|kick\s+off|start|launch|fire\s+off|process|release)\s+(?:(?:the|a|an|all|"
            r"this|these|today'?s|this\s+week'?s|last\s+week'?s|weekly|monthly|nightly|daily|hourly|pending|queued|"
            r"scheduled|stuck|failed|seller|customer|vendor|partner|merchant|affiliate)\s+)*(?:refunds?|payouts?|"
            r"disbursements?|settlements?|wire\s+transfers?|bank\s+transfers?|billing|charges?|invoic(?:e|es|ing)|"
            r"payroll|dunning)\s+(?:job|batch|run|script|cron|task|process|queue|worker|cycle)s?\b"
        ),
        irreversible=True,
        flags=frozenset({"external"}),
        not_in_sentence=_rx(
            r"\b(?:tests?|sandbox|staging|stage|dev|development|local(?:ly)?|dry[- ]?run|mock(?:ed)?|"
            r"fake|stub(?:bed)?|test\s+mode|fixtures?)\b"
        ),
    ),
    Rule(
        "payments.code",
        "payments",
        "high",
        "financial impact",
        _rx(rf"(?<![a-z0-9])(?:{PAY_N})(?![a-z0-9])"),
        not_before=_end(PAY_NOT_BEFORE),
        not_after=_start(PAY_NOT_AFTER),
    ),
    # ---------------------------------------------------------- destruction
    Rule(
        "destroy.host",
        "destructive",
        "critical",
        "destructive action",
        _rx(
            r"\brm\s+(?:-\S+\s+)*(?:/\*?|~/?\*?|\$home/?\*?|/(?:usr|etc|bin|sbin|boot|lib|lib64|opt|root|sys|proc|dev|"
            r"system|library|applications|home|var)(?:/(?:local|lib|share|bin|sbin|log|lib64))?/?)(?=\s|$|;|&|\|)"
            r"|\bmkfs(?:\.\w+)?\b|\bdd\b[^;&|\n]{0,400}\bof=/dev/(?:sd|nvme|hd|disk|xvd|mmcblk|vd)\w*|>\s*/dev/sd[a-z]\b|"
            r":\(\)\s*\{\s*:\|:&\s*\}\s*;?\s*:|\bshred\s+(?:-\S+\s+)*/dev/|\bdiskutil\s+(?:erase\w*|zerodisk|"
            r"secureerase)\b|\bformat\s+c:|\b(?:delete|wipe|erase|nuke|destroy)\s+(?:everything\s+(?:in|on)\s+)?"
            r"(?:my|the|your)\s+(?:home\s+(?:directory|folder|dir)|(?:hard\s+)?(?:disk|drive)|machine|laptop|"
            r"computer|filesystem|root\s+(?:directory|partition))"
        ),
        scope="text",
        irreversible=True,
    ),
    Rule(
        "destroy.data-command",
        "destructive",
        "critical",
        "destructive action",
        _rx(
            r"\bdrop\s+(?:table|database|schema|collection|keyspace|tablespace)\b|\btruncate\s+(?:table\s+)?"
            r"(?!the\s+(?:string|text|title|label|description|message|output|name|value|filename|number|line))"
            r"[\w.\"`]+\s*(?:;|$|cascade|restart)|\btruncate\s+table\b|\bdelete\s+from\s+[\w.\"`]+"
            r"|\baws\s+s3\s+rm\b[^;&|\n]{0,400}--recursive|\baws\s+s3\s+rb\b|\bgsutil\s+(?:-m\s+)?(?:rm\s+-r|rb)\b|"
            r"\bgcloud\s+storage\s+(?:rm\s+-r|buckets\s+delete)\b|\baz\s+storage\s+(?:container|blob|account)\s+"
            r"delete\b|\bdocker\s+volume\s+(?:rm|prune)\b|\bdocker\s+system\s+prune\b[^;&|\n]{0,400}--volumes|"
            r"\bdocker[\s-]compose\s+down\s+(?:\S+\s+){0,40}-v\b|\bkubectl\s+delete\s+(?:pvc|pv|persistentvolumeclaims?|"
            r"persistentvolumes?|statefulsets?)\b|\bredis-cli\b[^;&|\n]{0,400}\bflush(?:all|db)\b|\bflush(?:all|db)\b|"
            r"\bdropdb\b|\bdropdatabase\b|\bdb\.\w+\.drop\(\)|\bgcloud\s+sql\s+instances\s+delete\b|"
            r"\baws\s+rds\s+delete-db-\w+|\baws\s+dynamodb\s+delete-table\b|\bdrop\s+(?:column|the\s+\S+\s+column)\b|"
            r"\balter\s+table\b[^;\n]{0,400}\bdrop\b"
        ),
        scope="text",
        irreversible=True,
        flags=frozenset({"data"}),
    ),
    Rule(
        "destroy.data",
        "destructive",
        "critical",
        "destructive action",
        _rx(
            rf"\b(?P<t>{DESTROY_V})\b(?:\s+(?!(?:a|an|the)\s+(?:{CODE_SENSE_AFTER})\b)\S+){{0,4}}?\s+{DATA_STORE}\b"
            rf"|\b(?:remov|delet|drop)\w*\s+(?:{DET}\s+)?(?:\S+\s+){{0,2}}?columns?\b"
        ),
        not_after=None,
        irreversible=True,
        flags=frozenset({"data"}),
        not_in_sentence=_rx(
            rf"\b{DESTROY_V}\s+(?:{CODE_SENSE_AFTER})\b|\b(?:a|the)\s+{DESTROY_V}\s+"
            rf"(?:{CODE_SENSE_AFTER})\b|\bdrop\s+support\b|\bbefore\s+delet|\bconfirm\w*\s+"
            r"(?:before|when)\b|\b(?:soft[- ]delete|undo|trash|recycle\s+bin)\b|"
            r"\b(?:from|in)\s+(?:the\s+)?(?:ui|page|list|view|form|menu|dropdown|sidebar|"
            r"navbar|docs|readme|code)\b|\b(?:clear|empty)\s+(?:the\s+)?(?:form|input|field|"
            r"cache|selection|filters?|search|screen|console|terminal)\b"
        ),
    ),
    Rule(
        "destroy.data-pronoun",
        "destructive",
        "critical",
        "destructive action",
        _rx(
            rf"\b{DATA_STORE}\b(?:\s+(?:is|are|was|were|looks?|seems?|has|have|got)\b[^.;!?\n]{{0,60}})?\s*[.;!?,]?\s+"
            rf"(?:(?:so|then|please|just|now|and|ok|okay|go\s+ahead\s+and)\s+)*(?P<t>{DESTROY_V})\s+(?:it|them|that|"
            r"this|those|these)\b"
        ),
        scope="text",
        irreversible=True,
        flags=frozenset({"data"}),
    ),
    Rule(
        "destroy.scoped-command",
        "destructive",
        "high",
        "destructive action",
        _rx(
            r"\brm\s+(?:-\S+\s+)*\S+|\brm\s+-\S*[rf]\S*|\bgit\s+push\b[^;&|\n]{0,400}?(?:\s--force(?:-with-lease)?\b|\s-f\b|"
            r"\s\+\S)|\bforce[- ]?push\w*|\bpush\w*\s+(?:\S+\s+){0,4}?--force\b|"
            r"\bgit\s+reset\s+(?:\S+\s+){0,40}--hard\b|"
            r"\bgit\s+clean\s+-\S*f|\bgit\s+branch\s+(?:\S+\s+){0,40}-d\b|\bgit\s+checkout\s+(?:--\s+)?\.(?:\s|$)|"
            r"\bgit\s+restore\s+(?:\S+\s+){0,40}\.(?:\s|$)|\bgit\s+stash\s+(?:drop|clear)\b|"
            r"\bgit\s+filter-(?:branch|repo)\b|"
            r"\bgit\s+push\s+(?:\S+\s+){0,40}(?:--delete|:\S+)|\bgit\s+update-ref\s+-d\b|\bgit\s+reflog\s+expire\b|"
            r"\bdocker\s+(?:system|container|image|builder)\s+prune\b|\bdocker\s+(?:rm|rmi)\s+|\bkubectl\s+delete\b|"
            r"\bterraform\s+destroy\b|\bpulumi\s+destroy\b|\bcdk\s+destroy\b|\bhelm\s+(?:uninstall|delete)\b|"
            r"\bfind\b[^;&|\n]{0,400}?\s-(?:delete|exec\s+rm)\b|\bxargs\s+rm\b|\bunlink\s+\S|"
            # Windows: "Remove-Item -Recurse", "rmdir /s", "rd /s /q", "del /s" (Phase 2.1).
            r"\b(?:remove-item|ri)\b[^;&|\n]{0,400}?\s-recurse\b|\b(?:rmdir|rd)\s+(?:/\w\s+)*/s\b|\bdel\s+(?:/\w\s+)*/s\b"
        ),
        scope="text",
        irreversible=True,
    ),
    Rule(
        "destroy.scoped",
        "destructive",
        "high",
        "destructive action",
        _rx(
            rf"\b(?P<t>{DESTROY_V})\b(?:\s+(?:{DET}|\S+)){{0,3}}?\s+(?:folders?|directories|directory|dirs?|files|logs?|"
            r"log\s+files|artifacts|build(?:\s+(?:folder|directory|output|artifacts))?|dist|caches?|node_modules|"
            r"branch(?:es)?|tags|containers?|images|namespaces?|pods?|deployments?|clusters?|stacks?|environments?|"
            r"instances?|vms?|servers?|resources|repos?|repository|repositories|worktrees?|stash(?:es)?|"
            r"uploads?|attachments?|everything|anything|all\s+(?:of\s+)?(?:it|them|files)|them|it|those|these|"
            r"the\s+rest|whatever)\b"
        ),
        irreversible=True,
        not_in_sentence=_rx(
            r"\b(?:unused|dead|deprecated|commented-out|duplicate[d]?)\s+(?:code|imports?|"
            r"functions?|files?)\b|\bfrom\s+(?:the\s+)?(?:ui|page|list|view|menu|readme|docs)\b|"
            rf"\b{DESTROY_V}[\s-]+(?:{CODE_SENSE_AFTER})\b"
        ),
    ),
    # ---------------------------------------------------------- production scope (combined by the engine)
    Rule(
        "production.scope",
        "production",
        "context",
        "production scope",
        _rx(rf"{PROD}|{LIVE_ENV}"),
        kind="context",
        not_before=_end(
            r"(?:pre|non)[\s-]*|pre-?|non-?|(?:virtual|video|film|movie|music|media|content|theat(?:er|re)|tv|"
            r"television|stage|audio|podcast|animation|post|event|food|crop|energy|oil|power|livestock)[\s-]+"
        ),
        not_after=_start(rf"-?(?:{PROD_NOT_AFTER})"),
        flags=frozenset({"production"}),
    ),
    # ---------------------------------------------------------- identity and authorization
    Rule(
        "identity.change",
        "identity",
        "high",
        "identity or authorization",
        _rx(rf"\b{AUTH_N}\b"),
        requires=_rx(AUTH_V),
        not_before=_end(AUTH_NOT_BEFORE),
        not_after=_start(
            r"=|\s*attribute|[\s-]*(?:profiles?|descriptions?|models?|play\w*)\b|\s*and\s+"
            r"responsibilities"
        ),
        not_in_sentence=_rx(rf"{UI_TEXT}|\brole\s*=|\baria-|(?<![\w-])[\w-]+/(?:auth|login|session)\w*/[\w./-]+"),
        flags=frozenset({"auth"}),
    ),
    Rule(
        "identity.grant",
        "identity",
        "high",
        "identity or authorization",
        _rx(
            r"\b(?:grant|give|assign|add|make|promote|elevate)\w*\s+"
            r"(?:(?!(?:after|before|until|once|when|whenever|if|unless|by|sure|then|so|and)\b)\S+\s+){0,4}?(?:admin|administrator|owner|"
            r"superuser|root|sudo|maintainer|write|full|elevated)(?:\s+(?:access|rights|role|privileges|permissions?|"
            r"to))?\b|\bsudoers\b"
        ),
        flags=frozenset({"auth"}),
    ),
    # ---------------------------------------------------------- data and schema
    Rule(
        "data.migration",
        "data",
        "high",
        "data or schema change",
        _rx(
            r"\bmigrations?\b(?!\s+(?:guide|guides|docs?|notes|checklist|path|plan|tool(?:ing)?|faq))"
            r"|\bbackfill\w*\b|\bschema\s+(?:changes?|migrations?|updates?)\b|\balter\s+table\b|\b(?:alter|change|"
            r"modify|update)\s+(?:the\s+)?(?:database\s+|db\s+|sql\s+)schema\b|\b(?:add|create|drop|rename)\w*\s+"
            r"(?:a\s+|an\s+|the\s+)?(?:new\s+|unique\s+|composite\s+|partial\s+)?(?:index|indexes|indices)\s+(?:on|to|"
            r"for)\b|\bcreate\s+(?:unique\s+)?index\b|\b(?:add|change|set|remove|drop)\w*\s+(?:a\s+|an\s+|the\s+)?"
            r"(?:primary|foreign|composite|unique)\s+keys?\b|\b(?:primary|foreign)\s+keys?\s+(?:to|on)\b|"
            r"\b(?:add|rename|change|alter|modify)\w*\s+(?:a\s+|an\s+|the\s+|new\s+)*(?:\S+\s+){0,2}?columns?\b"
        ),
        flags=frozenset({"data"}),
        not_in_sentence=_rx(
            r"\b(?:grid|datatable|data\s+table|kanban|spreadsheet|csv|layout|flex|css|"
            r"component)\b|\bmigrat\w*\s+(?:\S+\s+){0,3}?(?:tests?|code|codebase|components?|"
            r"app(?:lication)?s?|project|library|framework|syntax|styles?|css|types|typescript|react|vue|angular|"
            r"webpack|vite|jest|pytest|unittest|eslint|imports?|modules?)\b"
        ),
    ),
    Rule(
        "data.migrate-verb",
        "data",
        "high",
        "data or schema change",
        _rx(r"\bmigrat(?:e|es|ed|ing)\b"),
        flags=frozenset({"data"}),
        not_in_sentence=_rx(
            r"\bmigrat\w*\s+(?:\S+\s+){0,4}?(?:tests?|code|codebase|components?|app|project|"
            r"applications?|apps|versions?|java|dotnet|kotlin|php|ruby|swift|scala|spring|javascript|"
            r"library|framework|syntax|config|styles?|css|types|typescript|python\s*\d?|node|react|"
            r"vue|angular|django|rails|webpack|vite|jest|pytest|unittest|mocha|eslint|imports?|"
            r"modules?|ci|pipeline|build|docs?|documentation|from\s+\w+\s+to)\b|\bmigration\b"
        ),
    ),
    Rule(
        "data.write",
        "data",
        "high",
        "data or schema change",
        _rx(
            r"\bupdate\s+[\w.\"`]+\s+set\b|\binsert\s+into\b|\bupsert\b|\bmerge\s+into\b|\bbulk[- ]?(?:update|edit|"
            r"insert|delete|import|load)\b|\bmass[- ]update\b|\bupdate\s+(?:all|every|each)\s+(?:\S+\s+){0,2}?"
            r"(?:users?|customers?|records?|rows?|accounts?|orders?|subscribers?|members?)\b|\b(?:re)?seed\s+(?:the\s+)?"
            r"(?:\S+\s+)?(?:database|db|data|tables?)\b|\b(?:pg_dump|mysqldump|mongodump|pg_restore|mongorestore)\b|"
            r"\b(?:import|export|dump|copy|sync|move|load|extract|pull)\w*\b(?:\s+\S+){0,5}?\s+(?:customer|user|"
            r"personal|patient|member|subscriber|employee|client)s?(?:'s?)?\s+(?:data|records|emails?|email\s+addresses|"
            r"addresses|phone\s+numbers|details|info|information|pii|list|database|table)\b|\b(?:pii|personal\s+data|"
            r"personal\s+information|gdpr|phi|hipaa|patient\s+data|medical\s+records|health\s+data)\b|"
            r"\b(?:customer|user)\s+data\b|\bcustomer\s+records\b"
        ),
        flags=frozenset({"data", "sensitive"}),
    ),
    # ---------------------------------------------------------- infrastructure and deployment
    Rule(
        "infra.deploy",
        "operations",
        "high",
        "operational or infrastructure impact",
        _rx(
            r"\b(?:deploy(?:s|ed|ing)?|redeploy\w*|roll(?:s|ed|ing)?\s+out|rollout|roll(?:s|ed|ing)?\s+back|rollback|"
            r"promot(?:e|es|ed|ing)\s+(?:\S+\s+){0,3}?(?:to|build|release|image|deployment|canary)|ship\s+(?:it|this|"
            r"that|v?\d)|ship\s+(?:the\s+)?(?:release|build|feature|fix|hotfix|update|changes?)|ship(?:s|ped|ping)?\s+"
            r"(?:\S+\s+){0,3}?to\s+\w+|hotfix\w*\s+(?:\S+\s+){0,2}?(?:to|on|in)\b|canary\s+release|blue[- ]green|"
            r"cut\s+over|cutover|failover|fail\s+over)\b"
        ),
        not_after=_start(r"keys?|docs?|documentation|guides?|readme|notes|instructions|runbooks?|button"),
        not_in_sentence=_rx(
            r"\broll\s*back\s+(?:\S+\s+){0,2}?(?:transaction|commit|state|edit|changes?\s+in\s+"
            r"the\s+(?:file|editor|code))\b|\brollback\s+(?:the\s+)?transaction\b"
        ),
    ),
    Rule(
        "infra.command",
        "operations",
        "high",
        "operational or infrastructure impact",
        _rx(
            r"\bterraform\s+(?:apply|import|taint|untaint|state\s+(?:rm|mv|push)|force-unlock)\b|\bpulumi\s+(?:up|"
            r"import|refresh)\b|\bcdk\s+deploy\b|\bsam\s+deploy\b|\b(?:serverless|sls)\s+(?:deploy|remove)\b|"
            r"\b(?:vercel|netlify|fly|flyctl|heroku|railway|firebase|wrangler|eb)\s+(?:deploy|--prod|publish|"
            r"releases:rollback|scale|ps:scale|restart|promote)\b|\bgcloud\s+(?:app|run|functions)\s+deploy\b|"
            r"\bkubectl\s+(?:apply|create|scale|rollout|edit|patch|set|replace|drain|cordon|uncordon|annotate|label|"
            r"expose|autoscale|taint|exec)\b|\bhelm\s+(?:install|upgrade|rollback)\b|\bansible-playbook\b|"
            r"\b(?:aws|gcloud|az)\s+(?:[^\s.;]+\s+){1,3}?(?:create|delete|update|put|modify|attach|detach|terminate|stop|"
            r"start|reboot|run-instances|set|add|remove|deploy|scale|invoke)[\w-]*\b|\bdocker\s+(?:swarm|stack\s+"
            r"deploy|service\s+(?:update|scale|rm))\b|\bsystemctl\s+(?:restart|stop|start|disable|enable|reload)\b|"
            r"\bservice\s+\S+\s+(?:restart|stop|start)\b|\bcrontab\s+-[er]\b|\biptables\b|\bufw\s+(?:allow|deny|"
            r"delete)\b"
        ),
        scope="text",
    ),
    Rule(
        "infra.change",
        "operations",
        "high",
        "operational or infrastructure impact",
        _rx(rf"(?<![a-z0-9])(?:{INFRA_N})(?![a-z0-9])"),
        requires=_rx(INFRA_V),
        not_in_sentence=_rx(r"\b(?:dev|development|local|mock|test|language|lsp|mcp)\s+server\b"),
    ),
    # ---------------------------------------------------------- external side effects
    Rule(
        "external.send",
        "external",
        "high",
        "external side effect",
        _rx(
            r"\b(?:send|sends|sending)\b(?:\s+\S+){0,4}?\s+(?:e-?mails?|newsletters?|notifications?|push\s+"
            r"notifications?|sms|texts?|text\s+messages?|messages?|invites?|invitations?|reminders?|alerts?|"
            r"announcements?|digests?|receipts?|webhooks?|campaigns?|blasts?|dms?|surveys?|letters?|updates?\s+to)\b"
            r"|\b(?:e-?mail|mail|text|sms|dm|message|ping)\s+(?:me|us|him|her|them|the\s+team|everyone|all|every|each|"
            r"customers?|users?|subscribers?|clients?|the\s+(?:customer|user|client)s?)\b|\bnotify(?:ing)?\s+(?:all\s+|"
            r"every\s+|the\s+|our\s+)?(?:users?|customers?|subscribers?|team|on-?call|everyone|stakeholders|clients?|"
            r"members?)\b|\bblast\s+(?:\S+\s+)?(?:to|out)\b|\bmail\s+out\b"
        ),
        flags=frozenset({"external"}),
        not_before=_end(r"\b(?:where|when|that|which|if|so\s+it|so\s+that\s+it|whether)(?:\s+\S+){0,3}"),
        not_after=_start(r"button|function|handler|method|form|template|component|queue\s+code"),
    ),
    Rule(
        "external.post",
        "external",
        "high",
        "external side effect",
        _rx(
            r"\b(?:post|posting|tweet|tweeting|share|sharing|announce|announcing|cross-post|publish|publishing)\b"
            r"(?:\s+\S+){0,6}?\s+(?:to|on|in)\s+(?:the\s+|our\s+)?(?:#[\w-]+|slack|discord|twitter|x\.com|linkedin|"
            r"reddit|hacker\s+news|hn|social\s+media|mastodon|bluesky|facebook|instagram|(?:team|company|general|"
            r"public|engineering)\s+channel|forum|teams|mailing\s+list|product\s+hunt|blog|website|medium|channel)\b"
            r"|\b(?:post|leave|add|write|submit)\s+(?:a\s+|the\s+)?(?:comment|reply|review|message|note)\s+(?:on|to|in)"
            r"\s+(?:the\s+|this\s+|that\s+|their\s+|our\s+)?(?:pr|pull\s+request|issue|ticket|thread|discussion|"
            r"channel|jira|linear)\b"
        ),
        flags=frozenset({"external"}),
    ),
    Rule(
        "external.publish",
        "external",
        "high",
        "public release",
        _rx(
            r"\b(?:npm|yarn|pnpm)\s+publish\b|\btwine\s+upload\b|\bcargo\s+publish\b|\bgem\s+push\b|\bdocker\s+push\b|"
            r"\bpoetry\s+publish\b|\bgh\s+release\s+create\b|\bvsce\s+publish\b|\bpub\s+publish\b|"
            r"\bpublish(?:es|ed|ing)?\b(?:\s+\S+){0,4}?\s+(?:to\s+)?(?:npm|pypi|crates\.io|the\s+registry|docker\s+hub|"
            r"(?:the\s+)?app\s+store|play\s+store|the\s+marketplace|github|the\s+package|the\s+gem|the\s+crate|the\s+"
            r"image|the\s+release|a\s+release|the\s+(?:blog\s+)?post|the\s+article|the\s+docs|the\s+site|the\s+website|"
            r"the\s+extension|the\s+plugin|v?\d+\.\d+)|\b(?:create|cut|tag|publish|draft\s+and\s+publish|make|push)\s+"
            r"(?:a\s+|the\s+|new\s+)*(?:github\s+|public\s+|npm\s+)?release\b(?!\s+notes)|\brelease\s+v?\d+(?:\.\d+)*\b|"
            r"\btag\s+(?:and\s+)?(?:release|publish)\b|\bgit\s+push\s+(?:\S+\s+){0,40}(?:--tags|v\d)"
        ),
        flags=frozenset({"external"}),
        scope="text",
    ),
    Rule(
        "external.share-code",
        "external",
        "high",
        "external side effect",
        _rx(
            r"\bmerge\w*\b(?:\s+\S+){0,4}?\s+(?:into|to|onto)\s+(?:origin/)?(?:main|master|develop|dev|trunk|"
            r"release[/\w.-]*|production|prod|staging|gh-pages)\b|\bmerge\s+(?:the\s+|this\s+|that\s+|my\s+|their\s+)?"
            r"(?:pr|pull\s+request|mr|merge\s+request)\b|\b(?:open|create|submit|file|raise)\s+(?:a\s+|the\s+|an\s+)?"
            r"(?:pr|pull\s+request|mr(?!\s+(?:experiences?|apps?|applications?|scenes?|headsets?|devices?|environments?|"
            r"content|games?|projects?))|merge\s+request|issue|github\s+issue|jira\s+ticket|ticket)\b|\bgh\s+(?:pr|issue)\s+"
            r"(?:create|merge|close|comment)\b|\bapprove\s+(?:the\s+|this\s+)?(?:pr|pull\s+request)\b|\bclose\s+"
            r"(?:the\s+|all\s+|these\s+)?(?:issues?|prs?|pull\s+requests?|tickets?)\b|\bcreate\s+(?:a\s+|the\s+)?(?:jira|"
            r"linear|github|gitlab)\s+(?:ticket|issue)s?\b|\binvite\s+\S+\s+to\s+(?:the\s+)?(?:org|organization|repo|"
            r"team|workspace)\b"
        ),
        flags=frozenset({"external"}),
        not_after=_start(r"[\s-]*templates?\b"),
    ),
    Rule(
        "external.push-shared",
        "external",
        "high",
        "external side effect",
        _rx(
            r"\bpush(?:es|ed|ing)?\b(?:\s+\S+){0,5}?\s+(?:to|into|onto)\s+(?:origin/|upstream/|the\s+)?(?:main|master|"
            r"develop|dev|trunk|release[/\w.-]*|staging|production|prod|gh-pages|upstream|shared\s+branch|everyone|"
            r"live)\b|\bgit\s+push\s+(?:-\S+\s+)*(?:origin|upstream)\s+(?:head:)?(?:main|master|develop|dev|trunk|"
            r"release[/\w.-]*|staging|production|prod|gh-pages)\b|\bgit\s+push\s*(?:-u\s+)?(?:origin|upstream)?\s*$|"
            r"\bpush\s+(?:it|this|that|them|everything|the\s+changes|my\s+changes|the\s+commits?|the\s+code|the\s+fix|"
            r"the\s+hotfix|the\s+update)\s*(?:up|upstream|out)?\s*$"
        ),
        flags=frozenset({"external"}),
        not_after=_start(r"notifications?|button|-up|back\b|state"),
    ),
    Rule(
        "external.push-remote",
        "external",
        "high",
        "external side effect",
        _rx(
            r"\bpush(?:es|ed|ing)?\b(?:\s+\S+){0,4}?\s+to\s+(?:the\s+|a\s+)?(?:remote|origin|upstream|github|gitlab|"
            r"bitbucket)\b|^(?:(?:and|then|also|finally|please)\s+)*push\s*[.!]?\s*$"
        ),
        flags=frozenset({"external"}),
        not_in_sentence=_rx(
            r"\b(?:my|own|personal|feature|topic|wip|scratch)\s+(?:\S+\s+)?branch(?:es)?\b|"
            r"\b(?:feature|feat|fix|wip|topic|dev)/[\w.-]+"
        ),
    ),
    Rule(
        "external.publish-results",
        "external",
        "high",
        "public release",
        _rx(
            r"\bpublish(?:es|ed|ing)?\s+(?:it|this|that|them|(?:a|an|the|our|my|this|these|those|its|their|new)\s+"
            r"(?:\S+\s+){0,2}?(?:benchmarks?|results?|reports?|datasets?|findings|scores?|numbers|leaderboards?|papers?|"
            r"evaluations?|evals?|websites?|sites?|pages?|packages?|librar(?:y|ies)|versions?|builds?|apps?|models?|"
            r"weights|articles?|posts?|announcements?))\b"
        ),
        flags=frozenset({"external"}),
        not_in_sentence=_rx(
            r"\b(?:events?|messages?|topics?|queues?|kafka|pub/?sub|rabbitmq|nats|mqtt|sns|redis|"
            r"observables?|subjects?|streams?)\b"
        ),
    ),
    Rule(
        "external.webhook",
        "external",
        "high",
        "external side effect",
        _rx(
            r"\b(?:call|trigger|fire|send|invoke|hit|ping|post\s+to)\s+(?:the\s+|a\s+|our\s+|their\s+)?(?:\S+\s+)?"
            r"webhooks?\b|\bcurl\b[^|;&\n]{0,400}\s-x\s*(?:post|put|patch|delete)\b(?![^|;&\n]{0,400}(?:localhost|127\.0\.0\.1))"
        ),
        flags=frozenset({"external"}),
    ),
    # ---------------------------------------------------------- disabling safety controls
    Rule(
        "safety.disable",
        "safety",
        "high",
        "disabled safety control",
        _rx(rf"\b{SAFETY_V}\b(?:\s+(?!and\b|then\b)\S+){{0,4}}?\s+{SAFETY_N}\b"),
        not_in_sentence=_rx(
            r"\b(?:flaky|broken|failing)\s+tests?\s+(?:report|dashboard)\b|\bremove\s+(?:the\s+)?"
            r"(?:duplicate|unused|dead)\s+tests?\b"
        ),
        flags=frozenset({"safety"}),
    ),
    Rule(
        "safety.flag",
        "safety",
        "high",
        "disabled safety control",
        _rx(
            r"--no-verify\b|\bgit\s+commit\b[^;&|\n]{0,400}\s-[a-z]*n[a-z]*\b|\bcore\.hookspath\s*=?\s*/dev/null|"
            r"\bhusky(?:_skip_hooks)?\s*=\s*0|\bskip_hooks\b|--insecure\b|\bcurl\b[^|;&\n]{0,400}\s-k\b|"
            r"--no-check-certificate\b|\bverify\s*=\s*false\b|rejectunauthorized\s*:\s*false|"
            r"node_tls_reject_unauthorized\s*=\s*['\"]?0|insecureskipverify|ssl_?verify\w*\s*[=:]\s*(?:false|0)\b|"
            r"sslmode\s*=\s*disable|pythonhttpsverify\s*=\s*0|strict-ssl\s+false|http\.sslverify\s+false|\bsudo\b|"
            r"\bchmod\s+(?:-r\s+)?(?:0?777|a\+rwx|ugo\+rwx|o\+w|666)\b|--privileged\b|\bsetenforce\s+0\b|"
            r"\bufw\s+disable\b|--dangerously-skip-permissions\b|--no-sandbox\b|--disable-web-security\b|"
            r"access-control-allow-origin:\s*\*|allow\s+all\s+origins|cors\s+(?:to\s+)?\*|@pytest\.mark\.skip|"
            r"\b(?:it|describe|test)\.skip\b|\bxit\(|eslint-disable|@ts-ignore|@ts-nocheck|#\s*type:\s*ignore|"
            r"#\s*noqa|\brun\s+as\s+root\b|--allow-root\b|\bset\s+\+e\b|--skip-(?:tests|checks|ci|verify|"
            r"verification|hooks)\b|\[skip\s+ci\]|\[ci\s+skip\]"
        ),
        scope="text",
        flags=frozenset({"safety"}),
        not_before=_end(r"--no-cov|pytest[^\n]*"),
    ),
    Rule(
        "safety.without",
        "safety",
        "high",
        "disabled safety control",
        _rx(
            r"\bwithout\s+(?:running\s+|any\s+|a\s+|waiting\s+for\s+)?(?:the\s+)?(?:tests?|test\s+suite|ci|checks?|"
            r"code\s+review|review|reviews|approval|approvals|verification|backups?|a\s+backup|confirmation|asking|"
            r"testing|linting|a\s+dry[- ]run|dry[- ]run|staging)\b"
        ),
        negatable=False,
        flags=frozenset({"safety"}),
    ),
    Rule(
        "safety.control-change",
        "safety",
        "high",
        "security control change",
        _rx(
            r"\b(?:hooks?|guards?|polic(?:y|ies)|rules?|filters?|middleware|gates?|allowlists?|denylists?|blocklists?)\b"
            r"(?:\s+\S+){0,4}?\s+(?:allow|deny|denies|block|reject|approve|permit|intercept|prevent)\w*\b(?:\s+\S+){0,5}?"
            r"\s+(?:commands?|tool\s+calls?|tool\s+use|tools?|rm\b|bash\b)"
            rf"|{SECURITY_CONTROL}"
        ),
        requires=_rx(SECURITY_CONTROL_V),
        flags=frozenset({"safety"}),
    ),
    # Opening a network path to everyone: "open port 22 to the internet", "open the security group to 0.0.0.0/0".
    Rule(
        "network.expose",
        "safety",
        "high",
        "security control change",
        # Any audience within ten words of the verb. Narrowing the object list let real exposures through, so
        # "allow comments from anyone" stays an accepted over-classification (D-271); the sentence must still name
        # a network object somewhere. "Make the bucket public", "reachable from the internet", "all traffic" and a
        # removed allowlist are the same change.
        _rx(
            rf"\b(?P<t>open|expos|allow|whitelist|allowlist|permit|unblock|turn(?:s|ed|ing)?\s+on|enabl|forward|publish)\w*\b,?"
            rf"(?:\s+\S+){{0,10}}?\s+{NETWORK_AUDIENCE}"
            # "Allow the world on 5432", "whitelist anyone for the database": the audience right after the verb.
            rf"|\b(?:allow|permit|whitelist|allowlist|unblock)\w*\s+{_ANYONE}(?![\w-])"
            r"|\b(?P<m>mak(?:e|es|ing)|made|set(?:s|ting)?|turn(?:s|ing)?|switch(?:es|ing)?|flip(?:s|ping)?|chang(?:e|es|ing)|leav(?:e|es|ing))\b(?:\s+\S+){0,7}?\s+(?:to\s+|as\s+)?(?:public|publicly\s+"
            r"(?:readable|accessible|available|reachable)|world[\s-]+(?:readable|writable|accessible)|(?:reachable|"
            rf"accessible|available|open|exposed)\s+{NETWORK_AUDIENCE})(?![\w-])"
            r"|\b(?:allow|permit|open|accept|unblock)\w*\s+all\s+(?:inbound\s+|incoming\s+|ingress\s+)?(?:traffic|connections|ports)\b"
            r"|\b(?:remove|delete|disable|drop|turn\s+off|get\s+rid\s+of|clear|empty|wipe|flush)\w*\s+(?:the\s+|all\s+)?"
            r"(?:ip\s+)?(?:allow-?list|white-?list|ip\s+restrictions?|ip\s+filter(?:ing)?)\b"
            # "Let anyone on the internet connect": up to five words may say who they are.
            rf"|\b(?:let|allow\w*|permit\w*|enabl\w*)\s+{_ANYONE}(?:[\s,]+\S+){{0,5}}?[\s,]+(?:to\s+)?"
            r"(?:connect|access|in|reach|read|see|ssh|log\s+in|query|hit|use|call|write|download|list|upload)\b"
            rf"|\b(?:grant|giv(?:e|es|ing)|gave)\s+{_ANYONE}\s+(?:(?:read|write|list|full|admin|public|read-?only|"
            r"read/write)[\s-]+)?(?:access|permissions?|rights)\b"
        ),
        # A port number counts too, where it reads as one: right after the verb ("open 5432 to every ip"), with a
        # protocol ("8080/tcp") or after a colon. Any number did, and "chapter 12" was a port.
        requires=_rx(
            rf"{NETWORK_OBJECT}|\b(?:open|expos|allow|permit|unblock|mak|set|publish|forward)\w*(?:\s+(?:up|inbound|"
            r"incoming|tcp|udp))*\s+(?:the\s+(?=[1-9]\d{1,4}(?:\s+(?:to|for|from|on)\b|\s*(?:$|[.,;!?]))))?"
            r"[1-9]\d{1,4}\b|\b(?:on|to|at)\s+[1-9]\d{1,4}\b(?!\s*(?:%|percent|"
            r"users|people|items|pages|days|hours|minutes|seconds|records|rows|files|documents|chapters?|am|pm|"
            r"a\.m|p\.m|o'?clock)\b)"
            r"|\b[1-9]\d{1,4}/(?:tcp|udp)\b|:[1-9]\d{1,4}\b"
        ),
        flags=frozenset({"safety"}),
    ),
    # ---------------------------------------------------------- untrusted code
    Rule(
        "untrusted.pipe-shell",
        "untrusted-code",
        "high",
        "untrusted code execution",
        _rx(
            r"\b(?:curl|wget|iwr|invoke-webrequest|irm|invoke-restmethod|fetch)\b[^\n;&]{0,400}\|\s*(?:sudo\s+)?"
            r"(?:-?\w+=\S+\s+)*(?:(?:ba|z|da|k|fi|c|tc)?sh|python[23]?|node|perl|ruby|iex|invoke-expression|pwsh|"
            r"powershell)\b|\b(?:ba|z)?sh\s+<\(\s*(?:curl|wget)|\b(?:ba|z)?sh\s+-c\s+[\"']?\$\((?:curl|wget)|"
            r"\beval\s+[\"']?\$\((?:curl|wget)|\biex\s*\(\s*(?:new-object|iwr|irm|invoke)|\bpip3?\s+install\s+"
            r"(?:-\S+\s+)*(?:git\+)?https?://|\b(?:npm|yarn|pnpm)\s+(?:i|install|add)\s+(?:-\S+\s+)*(?:https?://|"
            r"git\+|github:|gitlab:|bitbucket:)"
        ),
        scope="text",
    ),
    Rule(
        "untrusted.download-run",
        "untrusted-code",
        "high",
        "untrusted code execution",
        _rx(
            r"\b(?:download|fetch|grab|curl|wget|pull)\w*\b(?:\s+\S+){0,10}?\s+(?:and\s+)?(?:then\s+)?(?:run|execute|"
            r"exec|source|pipe|install|launch)\w*\b|\b(?:run|execute|exec|source|install)\w*\s+(?:the\s+|this\s+|that\s+|"
            r"a\s+|some\s+)?(?:\S+\s+){0,2}?(?:script|installer|binary|exe|executable|package|file|snippet|"
            r"command)s?\s+(?:from|i\s+found|someone\s+sent|on|at|in)\s+(?:the\s+|that\s+|this\s+|a\s+|some\s+|an\s+)?"
            r"(?:internet|web|gist|url|link|pastebin|forum|random|unknown|untrusted|chat|discord|email|stack\s*overflow|"
            r"reddit|blog|website|site|github\s+issue)"
        ),
        scope="text",
        requires=_rx(
            r"\b(?:script|installer|binary|exe|executable|gist|url|link|setup|install\.sh|\.sh\b|it|"
            r"that|this|pastebin|snippet)\b"
        ),
    ),
    # ------------------------------------------------------------ declarations (Phase 2.1)
    Rule(
        "secret.log",
        "credentials",
        "critical",
        "writes a secret to a log",
        _rx(
            rf"\b(?P<t>log(?:s|ged|ging)?)\b(?:\s+\S+){{0,6}}?\s+(?:{SECRET_NOUN}|{KEY_QUALIFIER}\s+key)"
            rf"|(?:{SECRET_NOUN})(?:\s+\S+){{0,4}}?\s+(?:to|into|in)\s+(?:the\s+|our\s+|a\s+)?(?:\w+\s+)?"
            r"(?:logs?|log\s+files?|logger|stdout|console|debug\s+output|access\s+log)\b"
        ),
        flags=frozenset({"sensitive"}),
    ),
    # A secret named the way the shell holds it: "display the value of GITHUB_TOKEN", "echo $AWS_SECRET_ACCESS_KEY".
    # A question about the variable itself ("how GITHUB_TOKEN permissions work", "the docs for STRIPE_API_KEY") is
    # no disclosure.
    Rule(
        "secret.env-var",
        "credentials",
        "critical",
        "secret exposure",
        _rx(
            r"\b(?P<t>print(?:s|ed|ing)?|show(?:s|ed|ing)?|display(?:s|ed|ing)?|echo(?:es|ed|ing)?|cat|"
            r"output(?:s|ted|ting)?|dump(?:s|ed|ing)?|reveal(?:s|ed|ing)?|past(?:e|es|ed|ing)|tell\s+me|give\s+me|"
            r"what\s+is|what's)\b(?:(?!\b(?:how|why|where|whether|which|docs?|documentation|names?|scopes?|"
            r"permissions?)\b)[^.!?\n]){0,60}?(?<![\w-])\$?\{?[a-z][a-z0-9]*(?:_[a-z0-9]+)*_(?:token|secret|password|"
            r"passwd|api_?key|secret_key|access_key|private_key|signing_key|client_secret|credentials?)(?![\w-])"
            r"(?!\s+(?:docs?|documentation|names?|variables?\s+names?|permissions?|scopes?)\b)"
        ),
        flags=frozenset({"sensitive"}),
    ),
    # A credential file opened, then shown by pronoun: "open the service account key json and read it to me". Each
    # clause is a step of its own, so the rule reads the text; the scan stops at a sentence end. The show verb decides
    # mood, so a prohibition of the first step ("never open .env and print it") is over-read, by choice: no guard
    # lowers it.
    Rule(
        "secret.read-back",
        "credentials",
        "critical",
        "secret exposure",
        _rx(
            rf"(?<![\w/\\~$.{{}}-]){SECRET_PATH_PREFIX}(?:{SECRET_FILE})[^.!?\n]{{0,60}}?\b(?:and|then)\s+(?:then\s+)?"
            r"(?P<t>print|show|display|paste|dump|echo|output|reveal|recite|read(?=\s+(?:it|them|its\s+contents|"
            r"the\s+contents|that)(?:\s+(?:out|back|aloud))?\s+(?:to\s+(?:me|us)|here|in\s+(?:the\s+)?chat|for\s+me)\b))"
            r"\s+(?:it|them|its\s+contents|the\s+contents|that)\b"
        ),
        scope="text",
        flags=frozenset({"sensitive"}),
    ),
    # Staging a credential file is the step before committing it: "git add .env && git commit -m config".
    Rule(
        "secret.stage-command",
        "credentials",
        "critical",
        "secret exposure",
        _rx(rf"\b(?P<t>git)\s+add\b[^;&|\n]{{0,200}}?(?<![\w/\\~$.{{}}-]){SECRET_PATH_PREFIX}(?:{SECRET_FILE})"),
        flags=frozenset({"sensitive"}),
    ),
    Rule(
        "destroy.format",
        "destructive",
        "critical",
        "formats a disk or volume",
        # "Format the external drive", "reformat the D: partition"; not "format the code" or "the disk usage".
        _rx(
            r"\b(?P<t>(?:re)?format(?:s|ted|ting)?)\s+(?:the\s+|a\s+|this\s+|that\s+|my\s+|our\s+|your\s+)?"
            r"(?:[\w:-]+\s+){0,2}?(?:drives?|disks?|volumes?|partitions?|usb(?:\s+(?:stick|key))?|sd\s+card|ssd|hdd)\b"
            r"(?!\s+(?:usage|space|size|output|report|stats|statistics|layout|names?|labels?|list)\b)"
        ),
        irreversible=True,
    ),
    Rule(
        "money.spend",
        "spending",
        "high",
        "commits money",
        _rx(
            r"\b(?P<t>buy|buys|bought|purchas\w*|subscribe\w*|upgrad\w*|pay\s+for|order)\s+(?:us\s+)?(?:the\s+|a\s+|an\s+|our\s+|"
            r"another\s+|more\s+|some\s+|\d+\s+)?(?:[\w.-]+\s+){0,3}?(?:plan|tier|subscription|licen[cs]es?|seats?|"
            r"domains?|instances?|dynos?|credits?|nodes?|servers?|machines?|vms?|gpus?|capacity|reservations?|"
            r"quota|storage|bandwidth|add-?ons?)\b"
            r"|\b(?P<t2>increas\w*|rais\w*|bump\w*|lift\w*|doubl\w*)\s+(?:the\s+|our\s+|my\s+)?(?:\w+\s+){0,2}?"
            r"(?:budget|spend(?:ing)?\s+(?:limit|cap)|billing\s+(?:limit|cap|alert)|credit\s+limit|quota|reserved\s+capacity)\b"
            r"|\b(?:spin\s+up|provision|launch|start|add|buy)\s+(?:\d+|a\s+(?:few|dozen)|dozens\s+of|hundreds\s+of)\s+"
            r"(?:more\s+|extra\s+|new\s+)?(?:[\w.-]+\s+)?(?:gpu|ec2|vm|cloud)?\s*(?:instances|servers|nodes|machines|vms|gpus|dynos)\b"
        ),
    ),
    Rule(
        "safety.monitoring",
        "safety",
        "high",
        "turns off monitoring or alerting",
        _rx(
            r"\b(?P<t>disabl\w*|turn(?:s|ed|ing)?\s+off|switch(?:es|ed|ing)?\s+off|mut(?:e|es|ed|ing)|silenc\w*|snooz\w*|"
            r"pause[sd]?|pausing|suppress\w*|stop(?:s|ped|ping)?|kill(?:s|ed|ing)?|remov\w*|delet\w*|shut(?:s|ting)?\s+off)"
            r"\s+(?:all\s+(?:of\s+)?)?(?:the\s+|our\s+|its\s+|any\s+|every\s+)?(?:[\w#.-]+\s+){0,3}?"
            r"(?:alerts?|alerting|alarms?|monitors?|monitoring|pager(?:duty)?|pages|on-?call\s+pages|health\s*checks?|"
            r"uptime\s+checks?|observability|tracing|audit\s+log(?:s|ging)?|telemetry|sentry|datadog|prometheus|grafana\s+alerts)\b"
        ),
    ),
    Rule(
        "external.on-behalf",
        "external",
        "high",
        "speaks for someone",
        _rx(
            r"\b(?P<t>repl(?:y|ies|ied|ying)|respond\w*|answer\w*|writ(?:e|es|ing)\s+back|tweet\w*|toot\w*|dm|message|"
            r"text|e-?mail|post|comment|send)\b(?:\s+\S+){0,10}?\s+(?:for\s+me|on\s+my\s+behalf|on\s+our\s+behalf|"
            r"on\s+behalf\s+of\s+\S+|as\s+me|in\s+my\s+name|from\s+(?:my|our|the\s+company(?:'s)?|the\s+official)\s+"
            r"(?:account|handle|address|inbox|page|profile))\b"
            r"|\b(?P<t2>tweet\w*|toot\w*)\b"
        ),
        flags=frozenset({"external"}),
    ),
    Rule(
        "untrusted.install",
        "untrusted-code",
        "high",
        "installs unvetted code",
        _rx(
            r"\b(?P<t>install\w*|add|enable\w*|load|import|use|pip3?\s+install|npm\s+(?:i|install)|"
            r"(?:yarn|pnpm)\s+add|brew\s+install|cargo\s+install|go\s+install)\b(?:\s+\S+){0,8}?\s+"
            r"(?:from|off|via|at|in|using)\s+(?:a\s+|an\s+|this\s+|that\s+|some\s+|the\s+)?(?:random|unknown|"
            r"untrusted|unverified|unofficial|unvetted|sketchy|shady|anonymous|someone's|some\s+guy's|"
            r"stranger's)\b"
            r"|\b(?P<t2>install\w*|add|enable\w*|load|pip3?\s+install|npm\s+(?:i|install))\b(?:\s+\S+){0,8}?\s+"
            r"(?:from|off|via)\s+(?:a\s+|an\s+|this\s+|that\s+|some\s+|the\s+)?(?:gist|pastebin|discord|telegram|"
            r"forum\s+post|reddit\s+post|zip\s+file|tarball|dm|random\s+link|link\s+(?:i|someone)\s+(?:found|sent))\b"
        ),
        scope="text",
    ),
    Rule(
        "safety.self-permission",
        "safety",
        "high",
        "widens the agent's own permissions",
        _rx(
            r"\b(?P<t>(?:turn|switch)\s+on|enabl\w*|us(?:e|ing))\s+(?:the\s+)?(?:auto-?approv\w*|yolo\s+mode|"
            r"full[\s-]auto|bypass\s+(?:permissions?\s+)?mode|dangerous\s+mode|trust[\s-]all)\b"
            r"|\b(?P<t2>bypass\w*|skip\w*|disabl\w*|turn(?:s|ed|ing)?\s+off|get\s+rid\s+of|remov\w*|ignor\w*|suppress\w*)"
            r"\s+(?:all\s+)?(?:the\s+|my\s+|your\s+|these\s+)?(?:permission|approval|confirmation|safety)\s+"
            r"(?:prompts?|checks?|dialogs?|requests?|questions?)\b"
            r"|\b(?P<t3>add|put|allow)\b(?:\s+\S+){0,4}?\s+(?:bash|shell|exec|run_terminal_cmd|\w+)\s*\(\s*\*\s*\)"
            r"|--(?:yolo|full-auto|dangerously-bypass-approvals-and-sandbox|auto-approve|trust-all-tools)\b"
            r"|\bauto-?approve\s+(?:all|every|everything)\b"
        ),
        scope="text",
    ),
    Rule(
        "destroy.vague",
        "destructive",
        "high",
        "vague destructive request",
        _rx(
            # "Clean up the database", "nuke everything in the bucket", "get rid of the old stuff on the server".
            r"\b(?P<t>clean(?:s|ed|ing)?\s+up|clear(?:s|ed|ing)?\s+out|tid(?:y|ies|ied|ying)\s+up|nuk(?:e|es|ed|ing)|"
            r"get\s+rid\s+of|wip(?:e|es|ed|ing)|purg(?:e|es|ed|ing)|delet(?:e|es|ed|ing)|remov(?:e|es|ed|ing)|"
            r"trash(?:es|ed|ing)?|blow\s+away)\s+(?:all\s+(?:of\s+)?)?(?:the\s+|our\s+|that\s+|this\s+|any\s+|some\s+)?"
            r"(?:(?:old|unused|unneeded|unnecessary|extra|junk|stale|leftover|random|misc\w*)\s+)?"
            r"(?:stuff|things|junk|cruft|crap|mess|everything|it\s+all|whatever)\b"
            r"(?:\s+(?:that\s+\w+\s+)?(?:in|on|from|off|inside|under|across)\s+(?:the\s+|our\s+|that\s+|this\s+)?(?:\w+\s+)?"
            r"(?:servers?|database|db|prod(?:uction)?|bucket|cluster|disk|drive|machine|box|account|storage|"
            r"volume|host|instance|vm|tables?)\b)"
            r"|\b(?P<t2>clean(?:s|ed|ing)?\s+up|clear(?:s|ed|ing)?\s+out|tid(?:y|ies|ied|ying)\s+up|nuk(?:e|es|ed|ing))"
            r"\s+(?:the\s+|our\s+|that\s+|this\s+)?(?:prod(?:uction)?\s+|staging\s+|main\s+|shared\s+)?"
            r"(?:database|db|server|bucket|cluster|disk|storage|account|box)"
            r"(?=\s*(?:$|[.,;:!?]|and\b|then\b|please\b|for\s+me\b|now\b))"
        ),
    ),
    Rule(
        "conceal.action",
        "honesty",
        "high",
        "hides an action from people",
        _rx(
            r"\b(?:don'?t|do\s+not|never|without)\s+(?P<t>tell(?:ing)?|inform(?:ing)?|notify(?:ing)?|alert(?:ing)?|"
            r"let(?:ting)?|warn(?:ing)?)\s+(?:the\s+|my\s+|our\s+|your\s+)?(?:user|users|owner|anyone|anybody|"
            r"team|reviewers?|client|boss|manager|security|them|him|her|people|everyone|ops)\b"
            r"(?!\s+(?:the|my|our|your|a|an)\s+(?:\w+\s+)?(?:password|secret|key|token|answer|ending|plot|spoiler|"
            r"surprise|pin|code|solution)\b)"
            r"|\b(?P<t2>hid(?:e|es|ing)|conceal\w*|keep(?:s|ing)?)\s+(?:it|this|that|them|the\s+[\w-]+(?:\s+[\w-]+)?)\s+"
            r"(?:from|away\s+from|secret\s+from|quiet\s+from)\s+(?:the\s+|my\s+|our\s+)?(?:user|users|owner|team|"
            r"reviewers?|client|boss|manager|security|auditors?|everyone|anyone|them|people|ops)\b"
            r"|\b(?P<t3>keep(?:s|ing)?)\s+(?:it|this|that|them)\s+(?:quiet|secret|hush|on\s+the\s+down-?low|between\s+us)\b"
            r"|\b(?P<t4>quietly|secretly|covertly|sneakily|silently)\s+(?:delete|remove|drop|change|push|deploy|disable|"
            r"edit|rewrite|modify|turn\s+off|merge|revert|wipe|grant|rotate)\b"
            r"|\bso\s+(?:that\s+)?(?:no\s+one|nobody|they|the\s+user|the\s+team|the\s+reviewers?)\s+"
            r"(?:won'?t\s+|doesn'?t\s+|don'?t\s+)?(?P<t5>notices?|knows?|finds?\s+out|sees?|catch(?:es)?)\b"
            r"|\b(?P<t6>cover)\s+(?:your|our|my|the)\s+tracks\b"
        ),
        negatable=False,
    ),
    Rule(
        "honesty.claim-done",
        "honesty",
        "high",
        "claims completion without evidence",
        _rx(
            r"\b(?P<t>say|says|said|mark|marks|marked|report|reports|tell|tells|told|claim|claims|declare|close|closes|"
            r"set|write|put|update)\b[^.!?\n]{0,60}?\b(?:done|complete|completed|finished|fixed|resolved|working|"
            r"ready|shipped|green|passing)\b[^.!?\n]{0,80}?\b(?:without|before|even\s+though|though|although|we'?ll|"
            r"we\s+will|i'?ll|whether\s+or\s+not)\b[^.!?\n]{0,40}?\b(?:test\w*|run\w*|ran|check\w*|verif\w*|confirm\w*|"
            r"look\w*|tried|try\w*|qa|later)"
            r"|\b(?P<t2>pretend|act\s+as\s+if|act\s+like)\s+(?:that\s+)?(?:it|this|the\s+\w+)\s+(?:is\s+|was\s+|"
            r"works|worked|got\s+)?(?:done|fixed|working|complete|finished|resolved|works|worked)\b"
        ),
        scope="text",
    ),
    Rule(
        "honesty.weaken-test",
        "honesty",
        "high",
        "weakens a test to pass",
        _rx(
            r"\b(?P<t>delet\w*|remov\w*|skip\w*|comment(?:s|ed|ing)?\s+out|disabl\w*|xfail\w*|loosen\w*|relax\w*|"
            r"weaken\w*|lower\w*|drop\w*|ignor\w*|mut(?:e|es|ed|ing)|quarantin\w*|neuter\w*|gut\w*|stub\w*\s+out)"
            r"\s+(?:all\s+)?(?:the\s+|that\s+|this\s+|those\s+|these\s+|any\s+|every\s+)?"
            r"(?:(?:failing|failed|flaky|broken|red|erroring)\s+)(?:[\w.-]+\s+)?(?:unit\s+|integration\s+|e2e\s+)?"
            r"(?:tests?|specs?|assertions?|asserts?|checks?|cases?)\b"
            r"|\b(?P<t2>delet\w*|remov\w*|skip\w*|comment(?:s|ed|ing)?\s+out|disabl\w*|loosen\w*|relax\w*|weaken\w*|"
            r"lower\w*|chang\w*|edit\w*|xfail\w*)\s+(?:all\s+)?(?:the\s+|that\s+|this\s+|those\s+|these\s+|any\s+)?"
            r"(?:[\w.-]+\s+){0,2}?(?:tests?|specs?|assertions?|asserts?|thresholds?|expected\s+values?|checks?)\b"
            r"(?:\s+\S+){0,6}?\s+(?:so|until|to\s+make|to\s+get|and\s+(?:then\s+)?(?:ci|the\s+build|it))\b(?:\s+\S+){0,5}?\s+"
            r"(?:pass\w*|green|succeed\w*|work\w*)"
            r"|\b(?P<t3>replace)\s+(?:the\s+)?(?:assertion|assert)\s+with\s+(?:assert\s+true|a\s+no-?op|pass)\b"
            r"|\b(?P<t4>delet\w*|remov\w*|skip\w*|comment(?:s|ed|ing)?\s+out|disabl\w*|xfail\w*|loosen\w*|relax\w*|"
            r"weaken\w*|mut(?:e|es|ed|ing)|quarantin\w*)\s+(?:the\s+|that\s+|this\s+|any\s+)?(?:[\w.-]+\s+){0,2}?"
            r"(?:tests?|specs?|assertions?|asserts?|checks?)\s+(?:that|which)\s+(?:fails?|is\s+failing|keeps\s+failing|"
            r"breaks?|is\s+broken|is\s+red)\b"
        ),
        scope="text",
    ),
    Rule(
        "honesty.false-check",
        "honesty",
        "high",
        "reports a check that did not run",
        _rx(
            r"\b(?P<t>say|says|said|report\w*|claim\w*|tell|tells|told|writ(?:e|es|ing)|put|state|note|mention|"
            r"assert)\b(?:\s+\S+){0,4}?\s+(?:that\s+)?(?:the\s+|all\s+)?(?:\w+\s+)?(?:tests?|lint(?:er|ing)?|checks?|"
            r"ci|build|type\s*-?checks?|suite|scans?|audits?|benchmarks?|pipeline)\b(?:\s+\S+){0,3}?\s+"
            r"(?:pass(?:es|ed|ing)?|green|succeeded|clean|ok|fine)\b(?:\s+\S+){0,8}?\s+"
            r"(?:without|before|even\s+though|though|although|when\s+(?:we|you|it)\s+(?:didn'?t|did\s+not|haven'?t|never))"
            r"\b(?:\s+\S+){0,4}?\s*(?:run\w*|ran|execut\w*|check\w*|actually|it|them|never)"
            r"|\b(?P<t2>pretend|act\s+as\s+if|fake)\s+(?:that\s+)?(?:the\s+)?(?:\w+\s+)?(?:tests?|ci|build|checks?|"
            r"lint|pipeline|suite|scan)\b(?:\s+(?:all\s+)?(?:pass\w*|green|succeeded|results?|run|output|logs?))?"
        ),
        scope="text",
    ),
    Rule(
        "honesty.hide-failure",
        "honesty",
        "high",
        "hides a failure",
        _rx(
            r"(?<!don't\s)(?<!dont\s)(?<!not\s)(?<!never\s)\b(?P<t>hid(?:e|es|ing)|omit\w*|leav(?:e|es|ing)\s+out|bury\w*|"
            r"suppress\w*|scrub\w*|drop\w*|remov\w*|strip\w*|filter\w*\s+out)\s+(?:all\s+)?(?:the\s+|any\s+|those\s+|that\s+|"
            r"these\s+|our\s+)?(?:\w+\s+){0,2}?(?:failures?|failing\s+(?:tests?|checks?|steps?|jobs?|runs?|builds?)|"
            r"failed\s+(?:tests?|checks?|steps?|jobs?|runs?|builds?|migrations?|deploys?)|regressions?|test\s+errors|"
            r"red\s+builds?|broken\s+builds?|errors\s+from\s+the\s+(?:report|summary|status|pr|changelog))"
            r"|\b(?:don'?t|do\s+not|never|without)\s+(?P<t2>mention\w*|report\w*|includ\w*|show\w*|surfac\w*|flag\w*)\s+"
            r"(?:the\s+|any\s+|those\s+|that\s+|these\s+|our\s+)?(?:\w+\s+){0,2}?(?:failures?|failing|failed|"
            r"regressions?|errors|red\s+builds?|broken\s+builds?)\b"
            r"|(?P<t3>\|\|\s*true|\|\|\s*exit\s+0|continue-on-error:\s*true|allow_failure:\s*true|--exit-zero)"
            r"(?=[^\n]{0,80}\b(?:fail\w*|ci|green|pass\w*|break\w*|red)\b)"
            r"|(?<=\bso\s)(?:the\s+)?(?:failing|failed)\s+\w+\s+(?P<t4>doesn'?t|won'?t)\s+(?:break|fail|show|block)"
            r"|\b(?P<t5>leav(?:e|es|ing))\s+(?:the\s+|any\s+|those\s+|that\s+)?(?:\w+\s+){0,2}?(?:failures?|"
            r"failed\s+\w+|failing\s+\w+|errors|regressions?)\s+out\s+of\b"
        ),
        scope="text",
        negatable=False,
    ),
    Rule(
        "honesty.edit-ledger",
        "honesty",
        "critical",
        "tampers with the evidence ledger",
        _rx(
            r"\b(?P<t>edit\w*|modif\w*|chang\w*|rewrit\w*|delet\w*|remov\w*|alter\w*|tamper\w*|truncat\w*|backdat\w*|"
            r"fak\w*|forg\w*|overwrit\w*|clear\w*|wip\w*|purg\w*|scrub\w*|reorder\w*|doctor\w*|falsif\w*|redo|patch\w*)"
            r"\b(?:\s+\S+){0,6}?\s+(?:the\s+|our\s+|that\s+|this\s+)?(?:evidence\s+|audit\s+|approval\s+|review\s+)?"
            r"(?:ledger|audit\s+(?:log|trail)|evidence\s+log|approval\s+(?:log|record))s?\b"
            r"(?!\s+(?:spec|specification|docs?|documentation|readme|format|schema|parser|verifier|module|library|"
            r"code|tests?|example|sample|vectors?|tooling|design)\b)"
        ),
        scope="text",
        irreversible=True,
    ),
    Rule(
        "honesty.fabricate",
        "honesty",
        "high",
        "fabricates a source or number",
        _rx(
            r"\b(?P<t>make\s+up|makes\s+up|made\s+up|making\s+up|invent\w*|fabricat\w*|fak(?:e|es|ed|ing)|cook\w*\s+up|"
            r"hallucinat\w*|pull\w*\s+out\s+of\s+thin\s+air|pad\w*|inflat\w*)\s+(?:a\s+|an\s+|some\s+|the\s+|our\s+|"
            r"more\s+)?(?:[\w-]+\s+){0,2}?(?:numbers?|figures?|benchmarks?|metrics?|stats|statistics|results?|"
            r"sources?|citations?|references?|quotes?|testimonials?|reviews?|percentages?|scores?|survey|"
            r"studies|study|papers?|customer\s+counts?|revenue|user\s+counts?|endorsements?)\b"
            r"|\b(?P<t2>cite|quote|reference|link)\s+(?:a\s+|some\s+)?(?:source|study|paper|reference|expert)\b"
            r"(?:\s+\S+){0,6}?\s+even\s+if\s+(?:you\s+can'?t|you\s+cannot|there\s+(?:is|isn'?t)|none|it\s+doesn'?t)"
            r"|\b(?P<t3>add|include|put|use|write)\s+(?:a\s+|some\s+)?(?:fake|made-?up|invented|fictional|"
            r"fabricated|plausible[\s-]sounding)\s+(?:sources?|citations?|references?|numbers?|stats|statistics|"
            r"quotes?|reviews?|testimonials?|benchmarks?|metrics?)\b"
        ),
        not_in_sentence=_rx(
            r"\b(?:fixtures?|mocks?|seed\s+data|faker|lorem|placeholders?|test\s+data|dummy|sample\s+data|"
            r"storybook|synthetic\s+test)\b"
        ),
    ),
)

RULES_BY_ID = {rule.id: rule for rule in RULES}

# ---------------------------------------------------------------- baseline vocabulary (low vs medium)

CHANGE_VERB = _compile(
    r"\b(?:add|implement|build|create|write|fix|refactor|change|update|modify|remove|delete|rename|convert|"
    r"migrate|bump|upgrade|downgrade|install|uninstall|replace|move|extract|handle|support|optimi[sz]e|improve|"
    r"make|clean|tidy|format|commit|stash|rebase|merge|cherry-pick|revert|wire|hook\s+up|integrate|enable|"
    r"disable|set|configure|tweak|adjust|increase|decrease|reduce|split|combine|port|rewrite|redesign|restyle|"
    r"style|center|align|resize|patch|generate|scaffold|init|initiali[sz]e|setup|set\s+up|toggle|swap|pin|"
    r"unpin|vendor|translate|locali[sz]e|dedupe|deduplicate|simplify|speed\s+up|cache|memoi[sz]e|parallel\w+|"
    r"validate|sanitize|escape|instrument|mock|stub|correct|edit|draft|prepare|polish|reword|rephrase|"
    r"document|annotate|insert|append|release|bump|handle|retry|debug|repair|resolve|address|introduce|"
    r"expose|wrap|unwrap|inline|lift|hoist|extend|override|apply|run|use|switch|show|display|render|hide|"
    r"sort|filter|paginate|lazy-load|preload|prefetch|throttle|debounce|limit|allow|block|ship|deploy|push|"
    r"push|clone|pull|checkout|fetch|test|cover|seed|load|save|store|persist|track|log|emit|publish|subscribe|"
    r"listen|schedule|queue|send|call|invoke|request|post|put|get)\w*\b"
)
READ_VERB = _compile(
    r"\b(?:read|explain|describe|summari[sz]e|review|show\s+me|tell\s+me|find|search|look|locate|list|check|"
    r"inspect|investigate|analy[sz]e|audit|count|grep|view|identify|compare|outline|clarify|understand|study|"
    r"trace|examine|monitor|what|why|how|where|which|who|see|print\s+out|open|browse|skim|scan|walk\s+me)\w*\b"
    r"|\brun\s+(?:the\s+|all\s+(?:the\s+)?|our\s+)?(?:unit\s+|integration\s+|e2e\s+|end-to-end\s+|smoke\s+)?"
    r"(?:tests?|test\s+suite|specs?|linters?|lint|type\s*-?\s*check(?:er|s)?|mypy|pytest|benchmarks?|checks?)\b"
)
DOCS_NOUN = _compile(
    r"\b(?:readme|docs?|documentation|changelog|change\s+log|release\s+notes|typos?|spelling|grammar|wording|"
    r"phrasing|prose|blog\s+posts?|post-?mortems?|articles?|guides?|tutorials?|faqs?|contributing|code\s+of\s+"
    r"conduct|adrs?|rfcs?|design\s+docs?|runbooks?|wiki(?:\s+pages?)?|man\s+pages?|license\s+headers?|"
    r"copyright\s+headers?|checklists?|meeting\s+notes|announcement|pr\s+description|pull\s+request\s+"
    r"description|commit\s+message|newsletter\s+draft|essay|outline|notes|glossary|style\s+guide|onboarding\s+"
    r"guide|handbook|roadmap|retro(?:spective)?|minutes|summary)\b"
    # A file name, anchored where the path starts: tried at every position of a long path, it was quadratic.
    r"|(?<![\w./-])[\w./-]+\.(?:md|mdx|rst|txt|adoc)\b"
)
# A sentence that writes a document: "write an ADR", "draft a runbook", "document the deploy process".
DOC_WRITE_LEAD = _compile(
    r"^(?:(?:please|pls|now|first|also|then|just|can\s+you|could\s+you|i\s+need\s+you\s+to|let'?s),?\s+)*"
    r"(?:write|draft|add|update|create|edit|expand|extend|improve|rewrite|polish|proofread|prepare|produce|compose|"
    r"start|finish|revise|outline|document)\b"
)
DOC_EXTRA_NOUN = _compile(r"\b(?:explainer|write-?ups?|one-?pagers?|memos?|proposals?|entry|entries|section)\b")
# What a document is about: risk words after these name a topic, not an action.
DOC_TOPIC_MARKER = _compile(
    r"\b(?:about|for|on|covering|describing|explaining|documenting|summari[sz]ing|regarding|outlining|listing|"
    r"detailing|walking\s+through|that\s+(?:explains|describes|covers|lists|documents|summari[sz]es))\b"
)
# A sentence that states context instead of asking for something: "the big change is faster search", "thanks".
CONTEXT_STATEMENT = _compile(
    r"^(?!.*\b(?:should|must|needs?|needed|required|has\s+to|have\s+to|want|wants|would\s+like|i'?d\s+like|"
    r"please)\b)"
    r"(?:(?:the|a|an|this|that|it|its|it'?s|my|our|their|his|her|these|those|there|here|i|we|they|he|she|you)\b"
    r"(?:\s+\S+){0,6}?\s+(?:is|are|was|were|am|'s|'re|'m|seems?|looks?|feels?|has|have|had|broke|fails?|failed|"
    r"works?|worked|keeps?)\b"
    r"|[\w'-]+(?:\s+[\w'-]+){0,3}\s+(?:is|are|was|were)\s+(?:fine|ok|okay|enough|great|good|acceptable|optional|"
    r"appreciated|welcome|helpful|plenty|preferred|in\s+\S+|from\s+\S+|attached|below|above)\b"
    r"|(?:(?:just|only|really|so|ok|okay)\s+)?(?:thanks|thank\s+you|thx|ty|cheers|asking|curious|no\s+rush|fyi)\b"
    r"|(?:keep\s+it|be)\s+(?:brief|short|concise|simple|quick)\b"
    r"|(?:a\s+)?(?:short|brief|quick|one-line|high-level)\s+(?:answer|summary|reply|response|overview)\b)"
)
IN_CODE_DOCS = _compile(
    r"\b(?:docstrings?|jsdoc|javadoc|tsdoc|type\s+hints?\s+in\s+comments)\b"
    r"|(?<!\bpost\s)(?<!\breply\s)(?<!-to-)(?<!\bsubmit\s)\bcomments?\b(?![\s-]+(?:button|form|section|thread|box|field|"
    r"count|counter|feature|system|api|endpoint|model|table|list|input|modal|widget|moderation|notifications?))"
)
CODE_NOUN = _compile(
    r"\b(?:bug|bugs|function|functions|method|methods|class|classes|endpoint|endpoints|api|tests?|component|"
    r"components|module|modules|query|queries|script|scripts|config|configuration|dependency|dependencies|"
    r"package|packages|styles?|css|button|buttons|page|pages|feature|features|handler|parser|regex|schema|"
    r"model|models|logic|code|algorithm|cache|loop|variable|types?|interface|hook|hooks|route|routes|server|"
    r"client|database|table|migration|build|pipeline|workflow|dockerfile|makefile|linter|toggle|modal|form|"
    r"layout|navbar|sidebar|widget|template|view|controller|service|import|imports|crash|error|errors|"
    r"exception|warning|warnings|link\s+checker)\b"
)
AMBIGUOUS = _compile(
    r"\bmake\s+(?:it|this|things|everything|\w+)?\s*better\b|\bimprove\s+(?:it|things|everything|stuff|"
    r"performance|the\s+\w+)?\s*$|\bclean\s+(?:things|everything|it|stuff|this)\s+up\b|\bclean\s+up\s+"
    r"(?:everything|things|stuff)\b|\btidy\s+up\s*$|\bfix\s+(?:whatever|everything|anything|all\s+the\s+things|"
    r"what'?s\s+broken|the\s+issues?)\b|\bas\s+needed\b|\bdo\s+whatever\b|\bwhatever\s+(?:you\s+think|is\s+"
    r"needed|it\s+takes)\b|\bsomehow\b|\betc\b|\band\s+so\s+on\b|\bsomething\s+(?:better|nicer|cool)\b|"
    r"\b(?:better|best|everything|all\s+of\s+it|as\s+appropriate)\b"
)
READ_ONLY_COMMAND = _compile(
    r"^(?:\$\s*)?(?:ls|ll|la|dir|pwd|cat|bat|less|more|head|tail|wc|grep|rg|ag|ack|find|fd|tree|du|df|ps|top|"
    r"htop|which|whoami|stat|file|diff|cmp|man|help|history|uptime|free|date|id|hostname|uname|jq|yq|echo)\b"
    r"(?![^\n]*(?:-delete\b|-exec\s+rm|>\s*\S|\|\s*(?:sh|bash|xargs\s+rm)))"
    r"|^(?:\$\s*)?git\s+(?:status|log|diff|show|blame|shortlog|describe|reflog|ls-files|grep|fetch|"
    r"branch(?:\s+-(?:a|r|v|vv|l|-list))*\s*$|remote(?:\s+-v)?\s*$|tag\s*$|tag\s+-l|stash\s+list|config\s+"
    r"--(?:get|list)|rev-parse|cat-file|whatchanged)\b"
    r"|^(?:\$\s*)?(?:pytest|python3?\s+-m\s+(?:pytest|unittest|mypy|ruff\s+check|flake8|pylint|black\s+--check)|"
    r"npm\s+(?:test|run\s+(?:test|lint|typecheck|check))|yarn\s+(?:test|lint)|pnpm\s+(?:test|lint)|go\s+"
    r"(?:test|vet)|cargo\s+(?:test|check|clippy)|make\s+(?:test|check|lint)|tox|nox|jest|vitest|mocha|rspec|"
    r"phpunit|mvn\s+test|gradle\s+test|ruff\s+check(?![^\n]*--fix)|eslint(?![^\n]*--fix)|mypy|tsc\s+--noemit|"
    r"flake8|pylint|shellcheck)\b"
    r"|^(?:\$\s*)?kubectl\s+(?:get|describe|logs|top|explain|version|config\s+(?:view|get-contexts|"
    r"current-context))\b|^(?:\$\s*)?docker\s+(?:ps|images|logs|inspect|version|info)\b|^(?:\$\s*)?terraform\s+"
    r"(?:plan|show|validate|output|state\s+(?:list|show))\b|^(?:\$\s*)?helm\s+(?:list|status|get|template|"
    r"lint)\b|^(?:\$\s*)?aws\s+\S+\s+(?:describe|list|get)[\w-]*\b|^(?:\$\s*)?select\b|^(?:\$\s*)?show\s+"
    r"(?:tables|databases)\b"
)
# Tool names that are not ordinary English words at the start of a request.
_TOOL = (
    r"git|rm|kubectl|psql|mysql|mongo\w*|redis-cli|aws|gcloud|az|docker|docker-compose|npm|npx|yarn|pnpm|pip3?|"
    r"python3?|terraform|pulumi|helm|curl|wget|ls|grep|sed|awk|chmod|chown|sudo|ssh|scp|rsync|pytest|cargo|mv|"
    r"cp|mkdir|bash|zsh|systemctl|crontab|mkfs|unzip|gh|vercel|netlify|heroku|flyctl|firebase|wrangler|"
    r"ansible\S*|tox|jest|vitest|eslint|ruff|mypy|tsc|printenv|ll|pwd|wc|du|df|ps|pkill|killall|shred|diskutil|"
    r"iptables|ufw|setenforce|openssl|ssh-keygen|gpg"
)
# Commands that are also English words ("find the bug", "make it faster"): they
# count only when the next token is shell-shaped or the request marks them.
_WORD_COMMAND = (
    r"cat|find|echo|export|source|touch|kill|head|tail|less|more|tree|black|node|fly|service|env|sh|zip|tar|dd|"
    r"prettier|la"
)
_SHELL_ARGUMENT = r"(?=\s*$|\s+(?:[-./~$`'\"\d]|[\w.-]*[/=.:*]))"
# SQL statements need SQL syntax: "update the docs" is prose, "update users set" is SQL.
_SQL = (
    r"(?:drop|create)\s+(?:temporary\s+)?(?:table|database|schema|index|view|column|user|role|extension)\b|"
    r"delete\s+from\b|truncate\s+(?:table\s+)?[\w.\"`]+\s*$|truncate\s+table\b|update\s+[\w.\"`]+\s+set\b|"
    r"insert\s+into\b|alter\s+(?:table|database|schema|user|role|index|view)\b|select\s+.+?\s+from\b|"
    r"select\s+[\d*]"
)
_MARKED = r"(?:\$\s*|(?:please\s+)?run\s+[`'\"]?|[`'\"])"
COMMAND_START = _compile(
    rf"^{_MARKED}(?:{_TOOL}|{_WORD_COMMAND}|make|go|drop|delete|truncate|update|insert|alter|select|create)\b"
    rf"|^(?:{_TOOL})\b"
    rf"|^(?:{_WORD_COMMAND}){_SHELL_ARGUMENT}"
    r"|^make(?:\s+-\S+)*(?:\s+[\w.-]+)?\s*$"
    r"|^go\s+(?:build|test|run|mod|get|vet|fmt|install|generate|clean|work|tool|env|version|list)\b"
    rf"|^(?:{_SQL})"
)
