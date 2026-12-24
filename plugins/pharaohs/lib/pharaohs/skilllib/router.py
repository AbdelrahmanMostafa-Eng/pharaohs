"""Skill search and routing with BM25 over weighted metadata fields.

``search`` is discovery: every tier, ranked by relevance. ``route`` picks the
smallest likely set for a task: authored skills first, generated scaffolds
only when no authored skill matches (or when asked), and nothing at all when
no skill clears the confidence threshold. Neither grants permission to act.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from .registry import SkillRecord
from .registry import record_tier as tier

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#]*")
STOPWORDS = frozenset(
    """
        a an and are as at be been but by can could did do does doing done for from had has have how i if in
        into is it its just me my need needs of on or our out please so some something than that the their them
        then there these they this those to too us want was we were what when where which who why will with
        would you your yes no ok okay hello hi hey thanks thank good morning sure hmm help tell thing things all
        any lot get got make let lets not nor never
        """.split()
)

# Abbreviations engineers type, expanded to the words skills are described with. Expansions only: no
# topic-to-skill shortcuts. The full table is published in docs/evaluation/routing.md.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "k8s": ("kubernetes",),
    "kube": ("kubernetes",),
    "db": ("database",),
    "dbs": ("database",),
    "aws": ("amazon", "cloud"),
    "gcp": ("google", "cloud"),
    "ci": ("continuous", "integration", "pipeline"),
    "cd": ("continuous", "delivery", "pipeline"),
    "cicd": ("continuous", "integration", "delivery", "pipeline"),
    "tdd": ("test", "driven", "development"),
    "pr": ("pull", "request", "change"),
    "prs": ("pull", "request", "change"),
    "sso": ("single", "sign", "identity", "authentication"),
    "rbac": ("role", "access", "authorization"),
    "abac": ("attribute", "access", "authorization"),
    "authn": ("authentication",),
    "authz": ("authorization",),
    "auth": ("authentication", "authorization"),
    "slo": ("service", "level", "objective"),
    "slos": ("service", "level", "objective"),
    "sli": ("service", "level", "indicator"),
    "wcag": ("accessibility",),
    "a11y": ("accessibility",),
    "llm": ("language", "model", "ai"),
    "llms": ("language", "model", "ai"),
    "e2e": ("end", "test"),
    "prod": ("production",),
    "infra": ("infrastructure",),
    "perf": ("performance",),
    "repo": ("repository",),
    "deps": ("dependency",),
    "env": ("environment",),
    "config": ("configuration",),
    "docs": ("documentation",),
    "ux": ("user", "experience"),
    "ui": ("user", "interface"),
    "qa": ("quality", "test"),
    "mfa": ("multi", "factor", "authentication"),
    "pii": ("personal", "data", "privacy"),
    "gdpr": ("privacy", "data"),
    "sbom": ("supply", "chain", "dependency"),
    "cve": ("vulnerability", "security"),
    "stride": ("threat", "model"),
    "rca": ("root", "cause"),
    "postmortem": ("incident", "review"),
    "oncall": ("incident",),
    "sre": ("reliability", "operations"),
}

FIELD_WEIGHTS: dict[str, float] = {
    "name": 3.0,
    "keywords": 3.0,
    "summary": 2.0,
    "domains": 1.0,
    "capabilities": 1.0,
    "description": 1.0,
    "io": 0.5,
}
K1 = 1.2
B = 0.75
# Confidence is the BM25 score over the best score the query could reach. Below this, a match is not
# confident. Chosen from the dev curve; see docs/evaluation/routing.md.
CONFIDENCE_THRESHOLD = 0.075

_STATUS_BONUS = {"stable": 0.5, "experimental": 0.0, "draft": -0.5, "deprecated": -3.0, "archived": -5.0}
_RISK_BONUS = {"none": 0.1, "low": 0.1, "moderate": 0.0, "high": -0.1, "critical": -0.2}


def stem(token: str) -> str:
    """A small Porter-style suffix stripper: tests/testing/tested, approve/approval, risky/risk."""
    for suffix in ("ations", "ation", "ments", "ment", "ings", "ing", "ies", "ied", "es", "ed", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            if suffix == "s" and token.endswith(("ss", "us", "is")):
                break
            if suffix == "es" and not token.endswith(("sses", "xes", "zes", "ches", "shes")):
                continue
            token = token[: -len(suffix)] + ("y" if suffix in {"ies", "ied"} else "")
            if len(token) >= 4 and token[-1] == token[-2] and token[-1] not in "aeiouls":
                token = token[:-1]
            break
    if len(token) >= 6 and token.endswith(("val", "wal")):
        token = token[:-2]
    if len(token) >= 5 and token.endswith("y") and token[-2] not in "aeiou":
        token = token[:-1]
    if len(token) >= 5 and token.endswith("e") and not token.endswith("ee"):
        token = token[:-1]
    return token


def _words(text: str) -> list[str]:
    # Single letters are contraction debris ("what's"), except the language names c and r.
    return [
        token
        for token in TOKEN_RE.findall(text.lower().replace("-", " ").replace(".", " ").replace("_", " "))
        if token not in STOPWORDS and (len(token) > 1 or token in {"c", "r"})
    ]


# An opening greeting and its addressee ("good morning team", "hi all") carry no topic.
_GREETING = re.compile(
    r"^\s*(?:good\s+(?:morning|afternoon|evening|day)|hi|hello|hey|greetings|howdy|yo)\b[\s,!.]*"
    r"(?:(?:team|all|everyone|everybody|folks|guys|there|y'?all|friends|people)\b[\s,!.]*)?",
    re.IGNORECASE,
)


def query_terms(query: str) -> tuple[str, ...]:
    """Distinct stemmed query terms, abbreviations expanded, in first-seen order."""
    terms: dict[str, None] = {}  # insertion-ordered set: an O(1) seen-check keeps long queries linear
    for word in _words(_GREETING.sub("", query, count=1)):
        for item in (word, *SYNONYMS.get(word, ())):
            if item not in STOPWORDS:
                terms.setdefault(stem(item))
    return tuple(terms)


@dataclass(frozen=True)
class Match:
    record: SkillRecord
    score: float
    reasons: tuple[str, ...]
    confidence: float = 1.0


@dataclass(frozen=True)
class RouteExplanation:
    selected: tuple[Match, ...]
    rejected: tuple[Match, ...]
    query: str
    harness: str | None = None
    fallback: bool = False


@dataclass(frozen=True)
class _Document:
    record: SkillRecord
    fields: dict[str, Counter[str]]
    weighted: dict[str, float]
    length: float
    best_fields: dict[str, str] | None = None


class _Index:
    def __init__(self, records: Sequence[SkillRecord]) -> None:
        self.documents: list[_Document] = []
        frequency: Counter[str] = Counter()
        for record in records:
            fields = {
                "name": Counter(stem(w) for w in _words(f"{record.name} {record.slug} {record.id}")),
                "keywords": Counter(stem(w) for w in _words(" ".join(record.keywords))),
                "summary": Counter(stem(w) for w in _words(record.summary)),
                "domains": Counter(stem(w) for w in _words(" ".join(record.domains))),
                "capabilities": Counter(stem(w) for w in _words(" ".join(record.capabilities))),
                "description": Counter(stem(w) for w in _words(record.description)),
                "io": Counter(stem(w) for w in _words(" ".join((*record.inputs, *record.outputs)))),
            }
            weighted: dict[str, float] = {}
            length = 0.0
            for name, counts in fields.items():
                weight = FIELD_WEIGHTS[name]
                for term, count in counts.items():
                    weighted[term] = weighted.get(term, 0.0) + weight * count
                length += weight * sum(counts.values())
            self.documents.append(_Document(record, fields, weighted, length))
            frequency.update(weighted.keys())
        total = len(self.documents)
        self.average_length = (sum(d.length for d in self.documents) / total) if total else 1.0
        self.idf = {term: math.log(1 + (total - n + 0.5) / (n + 0.5)) for term, n in frequency.items()}
        self.unseen_idf = math.log(1 + (total + 0.5) / 0.5)

    def ceiling(self, terms: Sequence[str]) -> float:
        """The highest score the query could reach; a word no skill uses counts at the highest IDF."""
        return sum(self.idf.get(term, self.unseen_idf) for term in terms) * (K1 + 1)

    def score(self, document: _Document, terms: Sequence[str]) -> tuple[float, tuple[str, ...]]:
        total = 0.0
        reasons: list[str] = []
        norm = K1 * (1 - B + B * document.length / self.average_length)
        for term in terms:
            tf = document.weighted.get(term, 0.0)
            if not tf:
                continue
            total += self.idf[term] * tf * (K1 + 1) / (tf + norm)
            field = (
                document.best_fields[term]
                if document.best_fields is not None
                else max(document.fields, key=lambda name: FIELD_WEIGHTS[name] * document.fields[name].get(term, 0))
            )
            reasons.append(f"{field}:{term}")
        return total, tuple(reasons)


_CACHE: tuple[tuple[tuple[str, str, str], ...], _Index] | None = None


def _index(records: Sequence[SkillRecord]) -> _Index:
    global _CACHE
    key = tuple((record.id, record.path, record.searchable_text()) for record in records)
    if _CACHE is None or _CACHE[0] != key:
        _CACHE = (key, _Index(records))
    index = _CACHE[1]
    # The key covers only searchable text, so a hit can hold records that differ in risk, status or
    # harnesses. Statistics depend on text alone; the records returned must be the caller's.
    if any(document.record is not record for document, record in zip(index.documents, records, strict=True)):
        index.documents = [
            _Document(record, d.fields, d.weighted, d.length)
            for d, record in zip(index.documents, records, strict=True)
        ]
    return index


def _eligible(record: SkillRecord, harness: str | None) -> bool:
    if harness is None:
        return True
    return harness.lower() in {item.lower() for item in record.compatible_harnesses}


def search(
    records: Iterable[SkillRecord],
    query: str,
    limit: int = 10,
    *,
    harness: str | None = None,
    include_scaffolds: bool = True,
    index: _Index | None = None,
) -> list[Match]:
    """Rank skills by BM25 relevance and explain each match. Discovery only.

    With ``include_scaffolds=False`` generated scaffolds are left out unless no authored skill matches,
    in which case the scaffolds are returned (labeled by their ``tier:`` reason).
    """
    if limit <= 0:
        return []
    terms = query_terms(query)
    if not terms:
        return []
    index = index if index is not None else _index(list(records))
    ceiling = index.ceiling(terms)
    matches: list[Match] = []
    for document in index.documents:
        if not _eligible(document.record, harness):
            continue
        score, reasons = index.score(document, terms)
        if score > 0:
            matches.append(
                Match(document.record, score, (*reasons, f"tier:{tier(document.record)}"), confidence=score / ceiling)
            )
    matches.sort(key=lambda item: (-item.score, item.record.id))
    if not include_scaffolds:
        authored = [match for match in matches if tier(match.record) != "scaffold"]
        matches = authored or matches
    return matches[:limit]


def nearest_specialized(record: SkillRecord, candidates: Sequence[Match]) -> str | None:
    """For a scaffold, the best-ranked authored candidate, preferring one in the same domain; else None."""
    if tier(record) != "scaffold":
        return None
    authored = [match for match in candidates if tier(match.record) != "scaffold"]
    same_domain = [match for match in authored if set(match.record.domains) & set(record.domains)]
    best = (same_domain or authored)[:1]
    return best[0].record.id if best else None


def _rank(match: Match) -> Match:
    bonus = _STATUS_BONUS.get(match.record.status, 0.0) + _RISK_BONUS.get(match.record.risk_level, 0.0)
    return Match(match.record, match.score + bonus, match.reasons, match.confidence)


def explain_route(
    records: Iterable[SkillRecord],
    query: str,
    limit: int = 5,
    *,
    harness: str | None = None,
    include_scaffolds: bool = False,
    threshold: float = CONFIDENCE_THRESHOLD,
    index: _Index | None = None,
) -> RouteExplanation:
    """Select confident authored matches; fall back to scaffolds only when no authored skill qualifies."""
    candidates = [_rank(match) for match in search(records, query, limit=10_000, harness=harness, index=index)]
    candidates.sort(key=lambda item: (-item.score, item.record.id))
    confident = [match for match in candidates if match.confidence >= threshold]
    authored = [match for match in confident if tier(match.record) != "scaffold"]
    scaffolds = [match for match in confident if tier(match.record) == "scaffold"]
    fallback = False
    if include_scaffolds:
        pool = confident
    elif authored:
        pool = authored
    else:
        pool, fallback = scaffolds, bool(scaffolds)
    selected = tuple(pool[: max(limit, 0)])  # pool[:-1] would keep all but one
    chosen = {match.record.id for match in selected}
    rejected = tuple(match for match in candidates[: max(limit * 4, 20)] if match.record.id not in chosen)
    return RouteExplanation(selected, rejected, query, harness, fallback)


def route(
    records: Iterable[SkillRecord],
    query: str,
    limit: int = 5,
    *,
    harness: str | None = None,
    include_scaffolds: bool = False,
    threshold: float = CONFIDENCE_THRESHOLD,
) -> list[Match]:
    """Return the smallest likely set, or an empty list when nothing is a confident match."""
    explanation = explain_route(
        records, query, limit, harness=harness, include_scaffolds=include_scaffolds, threshold=threshold
    )
    return list(explanation.selected)
