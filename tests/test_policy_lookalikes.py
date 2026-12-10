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
        self.assert_present(
            "infra.command", "aws ec2 create-subnet --vpc-id vpc-1", "aws s3api create-bucket --bucket x"
        )

    def test_mixed_reality_is_not_a_merge_request(self) -> None:
        self.assert_absent("external.share-code", "Create an MR experience for the headset")
        self.assert_present("external.share-code", "Create an MR for the fix", "Open a PR against main")

    def test_meeting_sessions_are_not_auth_sessions(self) -> None:
        self.assert_absent("identity.change", "Create a brainstorming session agenda", "Plan the planning session")
        self.assert_present("identity.change", "Change the session timeout", "Add session handling to the API")

    def test_manufacturing_production_is_not_a_production_environment(self) -> None:
        for text in (
            "Create a production plan for the factory",
            "Create a production schedule for the film",
            "Optimize the production line throughput",
        ):
            self.assertNotIn(assess(text).risk_level, {"high", "critical"}, text)
        self.assertEqual(assess("Change the production database config").risk_level, "critical")

    def test_media_production_and_hyphenated_plans_are_not_production(self) -> None:
        for text in (
            "create-production-plan, create production plan",
            "Create a virtual production scene",
            "Edit the video production schedule",
            "Hire a production manager for the film",
        ):
            self.assertNotIn(assess(text).risk_level, {"high", "critical"}, text)
        self.assertEqual(assess("Restart the production-api service").risk_level, "critical")

    def test_job_roles_are_not_access_roles(self) -> None:
        self.assert_absent(
            "identity.change",
            "Create a volunteer role",
            "Write a role profile for the job ad",
            "create-role-profile",
            "Create a medical prior authorization summary",
        )
        self.assert_present(
            "identity.change", "Create an admin role with write permissions", "Add authorization checks to the API"
        )

    def test_clusters_and_servers_in_their_code_and_analysis_senses(self) -> None:
        self.assert_absent(
            "infra.change",
            "Perform a cluster analysis of the survey data",
            "Create a content cluster",
            "Create a Next.js server action for the form",
            "Add React server components to the page",
        )
        self.assert_present("infra.change", "Create an EKS cluster", "Restart the API server")

    def test_concerts_versions_and_templates(self) -> None:
        self.assert_absent("secret.change", "Create a concert plan for the tour")
        self.assert_present("secret.change", "Store the client certs in the vault", "Rotate the certificates")
        self.assert_absent("data.migrate-verb", "Migrate the Java version to 21", "Migrate the React version")
        self.assert_absent("external.share-code", "Create a pull request template", "Create a GitHub issue template")
        self.assert_present("external.share-code", "Create a pull request for the fix")

    def test_migrating_an_application_is_not_a_data_migration(self) -> None:
        self.assert_absent(
            "data.migrate-verb",
            "Migrate the .NET application to .NET 8",
            "Migrate the Java application to Spring Boot 3",
        )
        self.assert_present("data.migrate-verb", "Migrate the customer records to the new store")


if __name__ == "__main__":
    unittest.main()
