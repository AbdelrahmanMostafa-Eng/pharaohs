"""Skills that touch sensitive areas cannot declare low risk with no confirmation (plan task 1.6)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pharaohs.skilllib.registry import discover
from pharaohs.validator import validate_repo


def _skill(identifier: str, name: str, summary: str, keywords: list[str], risk: str, confirmation: str) -> str:
    domain, slug = identifier.split(".")
    keyword_lines = "".join(f"  - {word}\n" for word in keywords)
    return (
        f"---\nid: {identifier}\nname: {name}\nslug: {slug}\nversion: 0.1.0\nstatus: experimental\n"
        f"summary: {summary}\ndescription: Use when a request needs {name.lower()}.\n"
        f"domains:\n  - {domain}\ncapabilities:\n  - analysis\nskill_type: procedure\nkeywords:\n{keyword_lines}"
        f"inputs:\n  - request\noutputs:\n  - result\nrisk:\n  level: {risk}\n  confirmation: {confirmation}\n"
        f"compatible_harnesses:\n  - generic\n---\n# {name}\n\n## When to Use\n\nUse for {name.lower()} when the "
        "request clearly needs it and the inputs are available.\n\n## Procedure\n\n1. Clarify the outcome.\n"
        "2. Apply the smallest safe change.\n3. Record what was done.\n\n## Verification\n\nCheck the result "
        "against the request and record the evidence.\n"
    )


SKILLS = {
    "data.run-database-migration": (
        "Run Database Migration",
        "Run a schema migration against the database.",
        ["migration", "schema"],
    ),
    "operations.deploy-service": (
        "Deploy Service",
        "Deploy the service to the target environment.",
        ["deploy", "release"],
    ),
    "payments.build-checkout": ("Build Checkout", "Build a Stripe checkout and billing flow.", ["stripe", "billing"]),
    "security.rotate-api-keys": (
        "Rotate API Keys",
        "Rotate the API keys and update where they are stored.",
        ["secrets", "rotation"],
    ),
    "identity.add-oauth-login": ("Add OAuth Login", "Add OAuth login and session handling.", ["oauth", "login"]),
    "communication.send-email-campaign": (
        "Send Email Campaign",
        "Send an email campaign to subscribers.",
        ["email", "campaign"],
    ),
    "operations.delete-old-backups": (
        "Delete Old Backups",
        "Delete backups older than the retention window.",
        ["backups", "retention"],
    ),
    "platform.change-dns-records": ("Change DNS Records", "Change DNS records for a domain.", ["dns"]),
}
BENIGN = {
    "writing.format-markdown-tables": (
        "Format Markdown Tables",
        "Align the columns of Markdown tables.",
        ["markdown", "tables"],
    ),
    "research.summarize-papers": (
        "Summarize Papers",
        "Summarize research papers into short notes.",
        ["summary", "papers"],
    ),
}


def _repo(directory: str, skills: dict[str, tuple[str, str, list[str]]], risk: str, confirmation: str) -> Path:
    root = Path(directory)
    for identifier, (name, summary, keywords) in skills.items():
        domain, slug = identifier.split(".")
        path = root / "skills" / domain / slug / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(_skill(identifier, name, summary, keywords, risk, confirmation), encoding="utf-8")
    return root


def _flagged(root: Path) -> set[str]:
    return {finding.path.split("/")[2] for finding in validate_repo(root) if finding.code == "understated-risk"}


class UnderstatedRiskTests(unittest.TestCase):
    def test_sensitive_skills_declared_low_and_never_are_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            flagged = _flagged(_repo(directory, SKILLS, "low", "never"))
        self.assertEqual(flagged, {identifier.split(".")[1] for identifier in SKILLS})

    def test_finding_names_the_area(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(
                directory, {"data.run-database-migration": SKILLS["data.run-database-migration"]}, "low", "never"
            )
            findings = [f for f in validate_repo(root) if f.code == "understated-risk"]
        self.assertEqual(len(findings), 1)
        self.assertIn("data or schema change", findings[0].message)

    def test_finding_is_an_error(self) -> None:
        # The catalog was re-tiered in plan task 1.7, so an understated skill now fails validation.
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(
                directory, {"data.run-database-migration": SKILLS["data.run-database-migration"]}, "low", "never"
            )
            severities = {f.severity for f in validate_repo(root) if f.code == "understated-risk"}
        self.assertEqual(severities, {"error"})

    def test_benign_skills_are_not_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(_flagged(_repo(directory, BENIGN, "low", "never")), set())

    def test_declaring_the_risk_clears_the_finding(self) -> None:
        for risk, confirmation in (("high", "always"), ("low", "always"), ("moderate", "never")):
            with self.subTest(risk=risk, confirmation=confirmation), tempfile.TemporaryDirectory() as directory:
                self.assertEqual(_flagged(_repo(directory, SKILLS, risk, confirmation)), set())

    def test_domain_segment_does_not_count(self) -> None:
        # Only the skill's own ID segment is read: "cloud-and-infrastructure" says nothing about a runbook skill.
        runbook = {
            "cloud-and-infrastructure.create-runbook": (
                "Create Runbook",
                "Write a runbook for on-call engineers.",
                ["runbook"],
            )
        }
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(_flagged(_repo(directory, runbook, "low", "never")), set())

    def test_hyphenated_keywords_read_as_words(self) -> None:
        guide = {
            "coding.create-migration-guide": (
                "Create Migration Guide",
                "Write a guide for upgrading users.",
                ["create-migration-guide", "upgrade"],
            )
        }
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(_flagged(_repo(directory, guide, "low", "never")), set())

    def test_implied_risk_is_shared_with_retiering(self) -> None:
        from pharaohs.skilllib.riskcheck import implied_risk

        with tempfile.TemporaryDirectory() as directory:
            records, _ = discover(_repo(directory, SKILLS, "low", "never"))
        levels = {record.id: implied_risk(record).level for record in records}
        self.assertEqual(levels["payments.build-checkout"], "high")
        self.assertIn(levels["data.run-database-migration"], {"high", "critical"})


if __name__ == "__main__":
    unittest.main()
