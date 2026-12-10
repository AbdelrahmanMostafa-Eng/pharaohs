"""The risk a skill's own words imply, for validation and re-tiering.

A skill's declared ``risk`` should not be lower than what its name, summary,
keywords and ID say it does. ``implied_risk`` runs the policy engine on those
words and keeps only the areas where an understated risk causes harm:
migrations and data changes, deploys and infrastructure, production,
payments, identity, secrets, deletion and outbound sending.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..policy import assess
from .registry import SkillRecord

# Policy rule categories that make a "low, never confirm" declaration wrong.
SENSITIVE_CATEGORIES = frozenset(
    {
        "data",
        "operations",
        "production",
        "payments",
        "identity",
        "credentials",
        "destructive",
        "external",
    }
)
# Declared levels that need no confirmation and claim little risk.
LOW_LEVELS = frozenset({"none", "low"})


@dataclass(frozen=True)
class ImpliedRisk:
    level: str
    reasons: tuple[str, ...]
    signal_ids: tuple[str, ...]


def skill_text(record: SkillRecord) -> str:
    """The words a skill uses to say what it does, one sentence per source: name, summary, keywords, ID."""
    # The skill's own ID segment only: the domain segment ("cloud-and-infrastructure") describes a group.
    id_words = record.id.rsplit(".", 1)[-1].replace("-", " ").replace("_", " ")
    # Keywords are tags, often hyphenated slugs ("create-migration-guide"): read them as words.
    keywords = ", ".join(keyword.replace("-", " ").replace("_", " ") for keyword in record.keywords)
    parts = [record.name, record.summary, keywords, id_words]
    return ". ".join(part.strip().rstrip(".") for part in parts if part.strip()) + "."


def implied_risk(record: SkillRecord) -> ImpliedRisk:
    assessment = assess(skill_text(record))
    signals = [
        s
        for s in assessment.signals
        if s.active and s.category in SENSITIVE_CATEGORIES and s.level in {"high", "critical"}
    ]
    if not signals:
        return ImpliedRisk("low", (), ())
    level = "critical" if any(s.level == "critical" for s in signals) else "high"
    reasons = tuple(dict.fromkeys(_reason(s.id) for s in signals))
    return ImpliedRisk(level, reasons, tuple(dict.fromkeys(s.id for s in signals)))


def _reason(signal_id: str) -> str:
    from ..policy.lexicon import RULES_BY_ID

    rule = RULES_BY_ID.get(signal_id)
    return rule.reason if rule is not None else "production scope"


def understates_risk(record: SkillRecord) -> ImpliedRisk | None:
    """The implied risk when the skill declares low risk with no confirmation but touches a sensitive area."""
    if record.risk_level not in LOW_LEVELS or record.confirmation != "never":
        return None
    implied = implied_risk(record)
    return implied if implied.reasons else None
