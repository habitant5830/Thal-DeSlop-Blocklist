import unittest
from datetime import datetime, timezone
from list_sources import (
    extract_host,
    deduplicate_rules,
    sort_rules,
    generate_header_lines,
    fetch_source_lines,
    load_allowed_hosts,
    write_blocklist,
    main,
    is_allowed_host,
)
import os
import tempfile
from unittest.mock import patch, MagicMock
from urllib.error import URLError

class TestExtractHost(unittest.TestCase):

    def test_adblock_domain(self):
        self.assertEqual(
            extract_host("||example.com^"),
            "example.com"
        )

    def test_http_url(self):
        self.assertEqual(
            extract_host("https://www.example.com/path"),
            "example.com"
        )

    def test_comment(self):
        self.assertIsNone(
            extract_host("# this is a comment")
        )

    def test_empty_line(self):
        self.assertIsNone(
            extract_host("")
        )

    def test_ip_address(self):
        self.assertIsNone(
            extract_host("127.0.0.1")
        )

    def test_single_word(self):
        self.assertIsNone(
            extract_host("localhost")
        )

    def test_deduplicate_rules(self):
        lines = [
            "! Source: example.txt",
            "||example.com^",
            "||example.org^",
            "||example.com^",
        ]

        expected = [
            "! Source: example.txt",
            "||example.com^",
            "||example.org^",
        ]

        self.assertEqual(deduplicate_rules(lines), expected)

    def test_sort_rules(self):
        lines = [
            "||zebra.com^",
            "! === example.txt ===",
            "||zebra.com^",
            "||apple.com^",
        ]

        expected = [
            "! === example.txt ===",
            "||apple.com^",
            "||zebra.com^",
        ]

        self.assertEqual(sort_rules(lines), expected)

    def test_generate_header_lines(self):
        now = datetime(2026, 12, 3, 5, 30, tzinfo=timezone.utc)

        result = generate_header_lines(now, 100)

        self.assertIn("[Adblock Plus]", result)
        self.assertIn("! Title: Tux-Terminal-DeSlop-Blocklist", result)
        self.assertIn("! Number of entries: 100", result)
        self.assertIn("! Last modified: 03 Dec 2026 05:30 UTC", result)
        self.assertIn("! Version: 2026.1203.0530.00", result)

    def test_fetch_source_lines_local_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                os.makedirs("sources")
                with open("sources/test.txt", "w", encoding="utf-8") as f:
                    f.write("||example.com^\n||another.com^\n")

                expected = [
                    ("sources/test.txt", "||example.com^\n"),
                    ("sources/test.txt", "||another.com^\n"),
                ]

                self.assertEqual(
                    fetch_source_lines(["sources/test.txt"])[0],
                    expected,
                )
            finally:
                os.chdir(original_dir)

    def test_fetch_source_lines_missing_local_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                result = fetch_source_lines(["missing.txt"])[0]

                self.assertEqual(result, [])
            finally:
                os.chdir(original_dir)

    def test_fetch_source_lines_remote_url(self):
        mock_response = MagicMock()
        mock_response.read.return_value = (
            b"||example.com^\n||another.com^\n"
        )

        with patch("list_sources.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value = mock_response

            result = fetch_source_lines(["https://example.com/list.txt"])[0]

        expected = [
            ("https://example.com/list.txt", "||example.com^"),
            ("https://example.com/list.txt", "||another.com^"),
        ]

        self.assertEqual(result, expected)
        mock_urlopen.assert_called_once_with(
            "https://example.com/list.txt",
            timeout=15,
        )

    def test_fetch_source_lines_network_error(self):
        with patch(
            "list_sources.urlopen",
            side_effect=URLError("Connection failed"),
        ):
            result = fetch_source_lines(
                ["https://example.com/list.txt"]
            )

            self.assertEqual(
                result,
                ([], {"https://example.com/list.txt"}),
            )

    def test_fetch_source_lines_reports_failed_remote_sources(self):
        url = "https://example.com/list.txt"

        with patch(
            "list_sources.urlopen",
            side_effect=URLError("Connection failed"),
        ):
            lines, failed_sources = fetch_source_lines([url])

        self.assertEqual(lines, [])
        self.assertEqual(failed_sources, {url})

    def test_fetch_source_lines_invalid_remote_encoding(self):
        mock_response = MagicMock()
        mock_response.read.return_value = b"\xff\xfe\xfa"

        with patch("list_sources.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value = mock_response

            result = fetch_source_lines(
                ["https://example.com/list.txt"]
            )

            self.assertEqual(
                result,
                ([], {"https://example.com/list.txt"}),
            )

    def test_load_allowed_hosts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                with open("whitelist.txt", "w", encoding="utf-8") as f:
                    f.write(
                        "Example.COM\n"
                        "www.Another.com\n"
                        "third.com # comment\n"
                        "fourth.com ! comment\n"
                        "\n"
                        "Example.COM\n"
                    )

                expected = {
                    "example.com",
                    "another.com",
                    "third.com",
                    "fourth.com",
                }

                self.assertEqual(load_allowed_hosts(), expected)
            finally:
                os.chdir(original_dir)


    def test_load_allowed_hosts_missing_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                self.assertEqual(load_allowed_hosts(), set())
            finally:
                os.chdir(original_dir)


    def test_load_allowed_hosts_comments_only(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                with open("whitelist.txt", "w", encoding="utf-8") as f:
                    f.write(
                        "# This is a comment\n"
                        "! Another comment\n"
                        "\n"
                    )

                self.assertEqual(load_allowed_hosts(), set())
            finally:
                os.chdir(original_dir)

    def test_write_blocklist(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                header = [
                    "[Adblock Plus]",
                    "! Title: Test Blocklist",
                ]

                rules = [
                    "||example.com^",
                    "||another.com^",
                ]

                write_blocklist(header, rules, 2)

                with open("blocklist.txt", "r", encoding="utf-8") as f:
                    result = f.read()

                self.assertEqual(
                    result,
                    "[Adblock Plus]\n"
                    "! Title: Test Blocklist\n"
                    "||example.com^\n"
                    "||another.com^\n",
                )
            finally:
                os.chdir(original_dir)

    def test_write_blocklist_zero_rules(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                write_blocklist(["[Adblock Plus]"], [], 0)

                self.assertFalse(os.path.exists("blocklist.txt"))
            finally:
                os.chdir(original_dir)

    def test_write_blocklist_zero_rules_preserves_existing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                with open("blocklist.txt", "w", encoding="utf-8") as f:
                    f.write("existing blocklist\n")

                write_blocklist(["[Adblock Plus]"], [], 0)

                with open("blocklist.txt", "r", encoding="utf-8") as f:
                    result = f.read()

                self.assertEqual(result, "existing blocklist\n")
            finally:
                os.chdir(original_dir)

    def test_main_zero_rules_preserves_existing_blocklist(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                with open("whitelist.txt", "w", encoding="utf-8") as f:
                    f.write("allowed.example\n")

                original_blocklist = (
                    "[Adblock Plus]\n"
                    "||previous.example^\n"
                )

                with open("blocklist.txt", "w", encoding="utf-8") as f:
                    f.write(original_blocklist)

                with patch(
                    "list_sources.get_approved_domains",
                    return_value=["allowed.example"],
                ):
                    main()

                with open("blocklist.txt", "r", encoding="utf-8") as f:
                    result = f.read()

                self.assertEqual(result, original_blocklist)

            finally:
                os.chdir(original_dir)

    def test_main_uses_only_approved_registry_domains(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                with open("whitelist.txt", "w", encoding="utf-8") as f:
                    f.write("")

                with patch(
                    "list_sources.get_approved_domains",
                    return_value=["approved.example"],
                ):
                    with patch("list_sources.fetch_source_lines") as mock_fetch:
                        main()

                        mock_fetch.assert_not_called()

                with open("blocklist.txt", "r", encoding="utf-8") as f:
                    result = f.read()

                self.assertIn("||approved.example^", result)
                self.assertNotIn("||unapproved.example^", result)

            finally:
                os.chdir(original_dir)

    def test_write_blocklist_preserves_existing_file_on_failure(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                with open("blocklist.txt", "w", encoding="utf-8") as file:
                    file.write("OLD BLOCKLIST")

                with patch(
                    "list_sources.tempfile.NamedTemporaryFile",
                    side_effect=OSError("Simulated write failure"),
                ):
                    with self.assertRaises(OSError):
                        write_blocklist(
                            ["[Adblock Plus]"],
                            ["||example.com^"],
                            1,
                        )

                with open("blocklist.txt", "r", encoding="utf-8") as file:
                    self.assertEqual(file.read(), "OLD BLOCKLIST")

            finally:
                os.chdir(original_dir)

    def test_write_blocklist_replaces_existing_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                with open("blocklist.txt", "w", encoding="utf-8") as file:
                    file.write("OLD BLOCKLIST")

                write_blocklist(
                    ["[Adblock Plus]"],
                    ["||example.com^"],
                    1,
                )

                with open("blocklist.txt", "r", encoding="utf-8") as file:
                    content = file.read()

                self.assertIn("[Adblock Plus]", content)
                self.assertIn("||example.com^", content)
                self.assertNotIn("OLD BLOCKLIST", content)

            finally:
                os.chdir(original_dir)

class TestAllowedHosts(unittest.TestCase):

    def test_subdomain_wildcard_matches_base_domain(self):
        allowed_hosts = {"*.example.com"}

        self.assertTrue(is_allowed_host("example.com", allowed_hosts))

    def test_subdomain_wildcard_matches_subdomains(self):
        allowed_hosts = {"*.example.com"}

        self.assertTrue(
            is_allowed_host("api.example.com", allowed_hosts)
        )
        self.assertTrue(
            is_allowed_host("deep.api.example.com", allowed_hosts)
        )

    def test_subdomain_wildcard_rejects_unrelated_domain(self):
        allowed_hosts = {"*.example.com"}

        self.assertFalse(
            is_allowed_host("notexample.com", allowed_hosts)
        )

    def test_suffix_wildcard_matches_different_suffixes(self):
        allowed_hosts = {"google.*"}

        self.assertTrue(is_allowed_host("google.com", allowed_hosts))
        self.assertTrue(is_allowed_host("google.co.uk", allowed_hosts))

    def test_suffix_wildcard_rejects_unrelated_domain(self):
        allowed_hosts = {"google.*"}

        self.assertFalse(is_allowed_host("notgoogle.com", allowed_hosts))

class TestIsAllowedHost(unittest.TestCase):

    def test_exact_match(self):
        self.assertTrue(
            is_allowed_host("example.com", {"example.com"})
        )

    def test_exact_entry_does_not_allow_subdomain(self):
        self.assertFalse(
            is_allowed_host("api.example.com", {"example.com"})
        )

    def test_wildcard_allows_base_domain(self):
        self.assertTrue(
            is_allowed_host("example.com", {"*.example.com"})
        )

    def test_wildcard_allows_subdomain(self):
        self.assertTrue(
            is_allowed_host("api.example.com", {"*.example.com"})
        )

    def test_wildcard_rejects_unrelated_domain(self):
        self.assertFalse(
            is_allowed_host("notexample.com", {"*.example.com"})
        )

if __name__ == "__main__":
    unittest.main()