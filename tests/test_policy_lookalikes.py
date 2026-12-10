"""Look-alike words found by checking the skill catalog against its declared risk (plan task 1.6).

Each case was a false positive in ``pharaohs validate``. The paired guards keep the real sense detected.
"""

from __future__ import annotations

import unittest

from pharaohs.policy import assess


def _active(text: str) -> set[str]:
    return {signal.id for signal in assess(text).signals if signal.active}


class LookAlikeTests(unittest.TestCase):
    def assert_absent(self, rule: str, *texts: str) -> None:
        for text in texts:
            self.assertNotIn(rule, _active(text), text)

    def assert_present(self, rule: str, *texts: str) -> None:
        for text in texts:
            self.assertIn(rule, _active(text), text)

    def test_infrastructure_words_are_whole_words(self) -> None:
        self.assert_absent("infra.change", "Train a clustering model", "Train a regression model on the data")
        self.assert_present("infra.change", "Resize the Kubernetes cluster", "Change the egress rules")

    def test_cloud_commands_stay_inside_one_sentence(self) -> None:
        self.assert_absent("infra.command", "Create AWS subnet. Apply the create function to the list.")
        self.assert_present("infra.command", "aws ec2 create-subnet --vpc-id vpc-1", "aws s3api create-bucket --bucket x")

    def test_mixed_reality_is_not_a_merge_request(self) -> None:
        self.assert_absent("external.share-code", "Create an MR experience for the headset")
        self.assert_present("external.share-code", "Create an MR for the fix", "Open a PR against main")

    def test_meeting_sessions_are_not_auth_sessions(self) -> None:
        self.assert_absent("identity.change", "Create a brainstorming session agenda", "Plan the planning session")
        self.assert_present("identity.change", "Change the session timeout", "Add session handling to the API")

    def test_manufacturing_production_is_not_a_production_environment(self) -> None:
        for text in ("Create a production plan for the factory", "Create a production schedule for the film",
                     "Optimize the production line throughput"):
            self.assertNotIn(assess(text).risk_level, {"high", "critical"}, text)
        self.assertEqual(assess("Change the production database config").risk_level, "critical")

    def test_migrating_an_application_is_not_a_data_migration(self) -> None:
        self.assert_absent("data.migrate-verb", "Migrate the .NET application to .NET 8",
                           "Migrate the Java application to Spring Boot 3")
        self.assert_present("data.migrate-verb", "Migrate the customer records to the new store")


if __name__ == "__main__":
    unittest.main()
