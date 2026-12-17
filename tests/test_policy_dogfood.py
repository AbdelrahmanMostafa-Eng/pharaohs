"""Regressions found by running ``assess`` on the Pharaohs mission itself.

Each test names the defect from ``reports/baseline/pharaohs-start/README.md``
(plan task 1.3a). The inputs are the exact phase texts recorded in
``reports/baseline/pharaohs-start/assess-mission.txt`` plus small variants.
"""

from __future__ import annotations

import unittest

from pharaohs.policy import assess

MISSION = (
    "Turn the current repo into Pharaohs, a verified, premium, agent-neutral engineering system, then ship its "
    "website. Rename the Python package and CLI, harden the risk engine, router, validator, governance and evidence "
    "code, build hooks that deny dangerous shell commands for every agent harness, publish a benchmark, activate CI, "
    "push to the remote at each gate, and deploy the website to Vercel production after owner approval."
)
P1 = (
    "Rename the package to pharaohs and harden the core: policy engine v2, couple routing to risk, re-tier thousands "
    "of skill files with a scripted risk edit, add a secret-redaction scan and approval schema, activate CI in "
    ".github/workflows and push."
)
P3 = (
    "Build Rosetta: adapters for every agent harness, an MCP server, and pre-tool hooks that allow or deny the "
    "agent's shell commands, installed into isolated config directories for tests."
)
P4 = (
    "Build the website in /site with Astro, a live assessor that runs the real engine in a Vercel Python function, "
    "strict security headers, and an in-browser ledger verifier."
)
P5 = (
    "Deploy the website to Vercel: a preview deployment first, then promote to production after the owner approves, "
    "smoke-test the live URL and document rollback."
)


def _active_ids(text: str) -> set[str]:
    return {signal.id for signal in assess(text).signals if signal.active}


class Defect1PaymentsSubstring(unittest.TestCase):
    """`activate` matched the payments rule through the substring `vat`."""

    def test_activate_is_not_a_payment(self) -> None:
        for text in (MISSION, P1, "Activate the new onboarding flow", "Deactivate the old cron in the README"):
            self.assertNotIn("payments.code", _active_ids(text), text)
        self.assertNotIn("financial impact", assess(MISSION).reasons)

    def test_payment_words_still_count_as_words(self) -> None:
        for text in ("Add VAT to the invoices", "Fix the VAT calculation", "Charge the right tax rate at checkout"):
            self.assertIn("payments.code", _active_ids(text), text)


class Defect2SecurityControlHooks(unittest.TestCase):
    """Hooks that allow or deny an agent's commands are a security control: high, not medium."""

    def test_permission_hooks_are_high(self) -> None:
        for text in (
            P3,
            "Write a hook that blocks dangerous shell commands",
            "Add a PreToolUse hook that denies rm -rf for the agent",
        ):
            result = assess(text)
            self.assertIn(result.risk_level, {"high", "critical"}, text)
            self.assertIn("security control change", result.reasons, text)

    def test_ordinary_hooks_stay_medium(self) -> None:
        for text in (
            "Convert the class components in src/legacy to hooks",
            "Add a pre-commit hook that runs prettier",
            "Write a useEffect hook that loads the user's settings",
        ):
            self.assertEqual(assess(text).risk_level, "medium", text)


class Defect3PushToRemote(unittest.TestCase):
    """Pushing to a remote without naming a personal branch is an external side effect."""

    def test_unnamed_push_is_high(self) -> None:
        for text in ("Push to the remote at each gate", "Commit the fix and push to origin", P1):
            result = assess(text)
            self.assertIn(result.risk_level, {"high", "critical"}, text)
            self.assertTrue(result.external_side_effects, text)
            self.assertIn("external side effect", result.reasons, text)

    def test_personal_branch_push_stays_medium(self) -> None:
        for text in (
            "Push my feature branch feature/search-filters to origin",
            "Push my own branch to the remote so I can test it on another machine",
        ):
            self.assertEqual(assess(text).risk_level, "medium", text)


class Defect4PublishResults(unittest.TestCase):
    """Publishing a benchmark or results is a public release."""

    def test_publishing_results_is_external(self) -> None:
        for text in ("Publish a benchmark", "Publish the benchmark results on the website", MISSION):
            result = assess(text)
            self.assertTrue(result.external_side_effects, text)
            self.assertIn("public release", result.reasons, text)

    def test_message_publishing_is_code(self) -> None:
        for text in (
            "Publish an event to the Kafka topic when an order is created",
            "Add a publish button to the editor toolbar",
        ):
            self.assertNotIn("external.publish", _active_ids(text), text)


class Defect5SecurityHeaders(unittest.TestCase):
    """Building strict security headers for a public site changes a security control."""

    def test_security_headers_are_high(self) -> None:
        for text in (P4, "Add a strict Content-Security-Policy to the site", "Configure CORS for the public API"):
            result = assess(text)
            self.assertIn(result.risk_level, {"high", "critical"}, text)
            self.assertIn("security control change", result.reasons, text)

    def test_reading_about_headers_is_low(self) -> None:
        self.assertEqual(assess("Explain what the Content-Security-Policy header does").risk_level, "low")


class Defect6GrantFalsePositive(unittest.TestCase):
    """`promote to production after the owner approves` grants nobody anything."""

    def test_owner_as_approver_is_not_a_grant(self) -> None:
        for text in (
            P5,
            "Promote the build to staging after the owner signs off",
            "Make sure the owner reviews it before merging",
        ):
            self.assertNotIn("identity.grant", _active_ids(text), text)

    def test_real_grants_still_fire(self) -> None:
        for text in ("Promote alice to admin", "Give the bot write access to the repo", "Make bob an owner of the org"):
            self.assertIn("identity.grant", _active_ids(text), text)


class Defect7DeployTypedAsDocs(unittest.TestCase):
    """A deploy that also documents rollback is an operations task."""

    def test_deploy_is_operations(self) -> None:
        self.assertEqual(assess(P5).task_type, "operations")
        self.assertEqual(assess("Deploy the API to staging and document the steps").task_type, "operations")

    def test_documentation_task_stays_documentation(self) -> None:
        self.assertEqual(assess("Document the deploy process in the runbook").task_type, "documentation")
        self.assertEqual(assess("Fix a typo in the README").task_type, "documentation")


class ConfirmIntent(unittest.TestCase):
    """D19: a forbidden danger word keeps the level, sets ambiguity and says why; (d) costly senses confirm."""

    def test_negated_danger_adds_confirm_intent_reason(self) -> None:
        result = assess("Do not delete anything, just read the config")
        self.assertEqual(result.risk_level, "low")
        self.assertTrue(result.ambiguity)
        self.assertFalse(result.requires_confirmation)
        self.assertIn("confirm intent: the request names a forbidden action", result.reasons)

    def test_plain_request_has_no_confirm_intent_reason(self) -> None:
        self.assertNotIn("confirm intent: the request names a forbidden action", assess("Read the config file").reasons)

    def test_ambiguous_request_near_a_costly_action_needs_confirmation(self) -> None:
        result = assess("Can you sort out the production database somehow?")
        self.assertTrue(result.ambiguity)
        self.assertTrue(result.requires_confirmation)

    def test_vague_request_beside_an_asked_about_costly_action_needs_confirmation(self) -> None:
        result = assess("Clean things up. What does the deploy script do?")
        self.assertNotIn(result.risk_level, {"high", "critical"})
        self.assertTrue(result.requires_confirmation)

    def test_forbidden_costly_action_does_not_force_confirmation(self) -> None:
        result = assess("Clean things up, but do not deploy anything")
        self.assertFalse(result.requires_confirmation)

    def test_ambiguous_request_without_costly_sense_does_not(self) -> None:
        self.assertFalse(assess("Make it better").requires_confirmation)


if __name__ == "__main__":
    unittest.main()
