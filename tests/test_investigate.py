
import unittest
from unittest.mock import patch
from io import StringIO
from contextlib import redirect_stdout

import investigate


class TestInvestigationCLI(unittest.TestCase):

    def test_parser_accepts_all_commands(self):
        parser = investigate.build_parser()

        commands = [
            ["add"],
            ["evidence", "example.com"],
            ["assess", "example.com"],
            ["status", "example.com", "review"],
            ["list"],
            ["list", "--status", "approved"],
            ["report", "example.com"],
            ["history", "example.com"],
        ]

        for command in commands:
            with self.subTest(command=command):
                args = parser.parse_args(command)
                self.assertIsNotNone(args.command)

    @patch("investigate.add_domain_record")
    @patch(
        "builtins.input",
        side_effect=[
            "example.com",
            "ai-content-farms",
            "Publishes mass-produced AI articles.",
            "high",
            "https://example.com/about",
            "Observed automated content."
        ]
    )
    def test_add_candidate(self, mock_input, mock_add):
        investigate.add_candidate()

        mock_add.assert_called_once()

        record = mock_add.call_args[0][0]

        self.assertEqual(record["domain"], "example.com")
        self.assertEqual(record["status"], "discovered")
        self.assertEqual(record["confidence"], "high")
        self.assertEqual(len(record["evidence"]), 1)

    @patch("investigate.add_domain_evidence")
    @patch(
        "builtins.input",
        side_effect=[
            "https://example.com/about",
            "Observed automated content."
        ]
    )
    def test_collect_evidence(self, mock_input, mock_add):
        investigate.collect_evidence("example.com")

        mock_add.assert_called_once_with(
            "example.com",
            "https://example.com/about",
            "Observed automated content."
        )

    @patch("investigate.update_domain_assessment")
    @patch(
        "builtins.input",
        side_effect=[
            "ai-content-farms",
            "Publishes mass-produced articles.",
            "high"
        ]
    )
    def test_assess_candidate(self, mock_input, mock_update):
        investigate.assess_candidate("example.com")

        mock_update.assert_called_once_with(
            "example.com",
            "ai-content-farms",
            "Publishes mass-produced articles.",
            "high"
        )

    @patch("investigate.update_domain_status")
    def test_change_status(self, mock_update):
        investigate.change_status("example.com", "review")

        mock_update.assert_called_once_with(
            "example.com",
            "review"
        )

    @patch("investigate.get_domains_by_status")
    def test_list_candidates(self, mock_get):
        mock_get.return_value = [
            {
                "domain": "example.com",
                "category": "ai-content-farms",
                "confidence": "high",
                "status": "review",
            }
        ]

        output = StringIO()

        with redirect_stdout(output):
            investigate.list_candidates("review")

        self.assertIn("example.com", output.getvalue())
        self.assertIn("Total: 1", output.getvalue())

        mock_get.assert_called_once_with("review")


    @patch("investigate.get_domain_report")
    def test_show_report(self, mock_get):
        mock_get.return_value = {
            "domain": "example.com",
            "category": "ai-content-farms",
            "reason": "Publishes mass-produced AI articles.",
            "confidence": "high",
            "status": "review",
            "date_added": "2026-12-12",
            "last_reviewed": "2026-12-12",
            "evidence": [
                {
                    "url": "https://example.com/about",
                    "observation": "Observed automated content.",
                    "checked_at": "2026-12-12",
                }
            ],
        }

        output = StringIO()

        with redirect_stdout(output):
            investigate.show_report("example.com")

        result = output.getvalue()

        self.assertIn("example.com", result)
        self.assertIn("DOMAIN INVESTIGATION REPORT", result)
        self.assertIn("Assessment", result)
        self.assertIn("Investigation Evidence", result)
        self.assertIn("Observed automated content.", result)
        self.assertIn("Confidence:    HIGH", result)

        mock_get.assert_called_once_with("example.com")


    @patch("investigate.get_registry_summary")
    def test_show_summary(self, mock_get):
        mock_get.return_value = {
            "discovered": 2,
            "review": 3,
            "approved": 4,
            "rejected": 1,
            "total": 10,
        }

        output = StringIO()

        with redirect_stdout(output):
            investigate.show_summary()

        result = output.getvalue()

        self.assertIn("Discovered: 2", result)
        self.assertIn("Under review: 3", result)
        self.assertIn("Approved: 4", result)
        self.assertIn("Rejected: 1", result)
        self.assertIn("Total candidates: 10", result)

        mock_get.assert_called_once_with()

    @patch("investigate.get_domain_history")
    def test_show_history(self, mock_get):
        mock_get.return_value = [
            {
                "domain": "example.com",
                "event_type": "candidate_added",
                "timestamp": "2026-12-12T12:00:00+00:00",
                "details": {
                    "category": "ai-content-farms",
                    "reason": "Publishes mass-produced AI articles.",
                    "confidence": "high",
                    "status": "discovered",
                },
            },
            {
                "domain": "example.com",
                "event_type": "status_changed",
                "timestamp": "2026-12-12T12:30:00+00:00",
                "details": {
                    "old_status": "discovered",
                    "new_status": "review",
                },
            },
        ]

        output = StringIO()

        with redirect_stdout(output):
            investigate.show_history("example.com")

        result = output.getvalue()

        self.assertIn("Investigation history: example.com", result)
        self.assertIn("Candidate Added", result)
        self.assertIn("Status Changed", result)
        self.assertIn("Previous status: discovered", result)
        self.assertIn("New status: review", result)

        mock_get.assert_called_once_with("example.com")

    @patch("investigate.get_domain_history")
    def test_show_history_without_events(self, mock_get):
        mock_get.return_value = []

        output = StringIO()

        with redirect_stdout(output):
            investigate.show_history("example.com")

        self.assertIn(
            "No investigation history found for: example.com",
            output.getvalue()
        )

        mock_get.assert_called_once_with("example.com")

    def test_parser_accepts_history_command(self):
        parser = investigate.build_parser()

        args = parser.parse_args([
            "history",
            "example.com",
        ])

        self.assertEqual(args.command, "history")
        self.assertEqual(args.domain, "example.com")

if __name__ == "__main__":
    unittest.main()
