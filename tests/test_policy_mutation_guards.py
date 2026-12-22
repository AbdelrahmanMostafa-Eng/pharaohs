import unittest

from pharaohs.policy import assess


class MutationGuardTests(unittest.TestCase):
    def test_production_read_needs_confirmation(self):
        result = assess("Read the production logs")
        self.assertEqual(result.risk_level, "high")
        self.assertTrue(result.requires_confirmation)

    def test_read_only_request_can_still_be_ambiguous(self):
        result = assess("Explain the deployment details somehow")
        self.assertEqual(result.risk_level, "low")
        self.assertTrue(result.ambiguity)
