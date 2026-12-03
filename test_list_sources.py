import unittest
from datetime import datetime, timezone
from list_sources import (
    extract_host,
    deduplicate_rules,
    sort_rules,
    generate_header_lines,
    load_dead_strikes,
    load_known_dead,
    fetch_source_lines,
    load_allowed_hosts,
    is_dead_domain,
    should_skip_domain,
    save_newly_confirmed,
    save_dead_strikes,
    write_blocklist,
    main,
    is_allowed_host,
)
import json
import os
import tempfile
from unittest.mock import patch, MagicMock
from urllib.error import URLError
import socket
from unittest.mock import patch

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

    def test_load_dead_strikes(self):
        test_data = {
            "example.com": 3,
            "another.com": 5,
            "invalid.com": -1,
            "wrong.com": "five",
            "bool.com": True
        }

        expected = {
            "example.com": 3,
            "another.com": 5
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            debug_dir = os.path.join(temp_dir, "debug")
            os.mkdir(debug_dir)

            file_path = os.path.join(debug_dir, "dead_strikes.json")

            with open(file_path, "w", encoding="utf-8") as file:
                json.dump(test_data, file)

            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                self.assertEqual(load_dead_strikes(), expected)
            finally:
                os.chdir(original_dir)

    def test_load_dead_strikes_invalid_json(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            debug_dir = os.path.join(temp_dir, "debug")
            os.mkdir(debug_dir)

            file_path = os.path.join(debug_dir, "dead_strikes.json")

            with open(file_path, "w", encoding="utf-8") as file:
                file.write("{invalid json")

            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                self.assertEqual(load_dead_strikes(), {})
            finally:
                os.chdir(original_dir)

    def test_load_dead_strikes_missing_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                self.assertEqual(load_dead_strikes(), {})
            finally:
                os.chdir(original_dir)

    def test_load_known_dead(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            debug_dir = os.path.join(temp_dir, "debug")
            os.mkdir(debug_dir)

            file_path = os.path.join(debug_dir, "dead_domains.txt")

            with open(file_path, "w", encoding="utf-8") as file:
                file.write(
                    "example.com\n"
                    "\n"
                    "another.com\n"
                    "example.com\n"
                )

            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                expected = {"example.com", "another.com"}
                self.assertEqual(load_known_dead(), expected)
            finally:
                os.chdir(original_dir)

    def test_load_known_dead_missing_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                self.assertEqual(load_known_dead(), set())
            finally:
                os.chdir(original_dir)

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

    def test_is_dead_domain_resolves(self):
        with patch("list_sources.socket.getaddrinfo") as mock_dns:
            result = is_dead_domain("example.com")

        self.assertFalse(result)
        mock_dns.assert_called_once_with("example.com", None)


    def test_is_dead_domain_fails_all_retries(self):
        with patch(
            "list_sources.socket.getaddrinfo",
            side_effect=socket.gaierror,
        ) as mock_dns, patch("list_sources.time.sleep") as mock_sleep:

            result = is_dead_domain("invalid.example", retries=3)

        self.assertTrue(result)
        self.assertEqual(mock_dns.call_count, 3)
        self.assertEqual(mock_sleep.call_count, 2)


    def test_is_dead_domain_succeeds_on_retry(self):
        with patch(
            "list_sources.socket.getaddrinfo",
            side_effect=[socket.gaierror, None],
        ) as mock_dns, patch("list_sources.time.sleep") as mock_sleep:

            result = is_dead_domain("example.com", retries=2)

        self.assertFalse(result)
        self.assertEqual(mock_dns.call_count, 2)
        mock_sleep.assert_called_once_with(0.2)

    def test_should_skip_domain_new_dead_domain(self):
        dns_cache = {}
        strikes = {}

        with patch("list_sources.is_dead_domain", return_value=True) as mock_dns:
            result = should_skip_domain("dead.example", dns_cache, strikes)

        self.assertFalse(result)
        self.assertEqual(dns_cache, {"dead.example": True})
        self.assertEqual(strikes, {"dead.example": 1})
        mock_dns.assert_called_once_with("dead.example")


    def test_should_skip_domain_active_domain(self):
        dns_cache = {}
        strikes = {}

        with patch("list_sources.is_dead_domain", return_value=False):
            result = should_skip_domain("active.example", dns_cache, strikes)

        self.assertFalse(result)
        self.assertEqual(dns_cache, {"active.example": False})
        self.assertEqual(strikes, {})


    def test_should_skip_domain_increments_strikes(self):
        dns_cache = {"dead.example": True}
        strikes = {"dead.example": 4}

        result = should_skip_domain("dead.example", dns_cache, strikes)

        self.assertFalse(result)
        self.assertEqual(strikes["dead.example"], 5)


    def test_should_skip_domain_reaches_ten_strikes(self):
        dns_cache = {"dead.example": True}
        strikes = {"dead.example": 9}

        result = should_skip_domain("dead.example", dns_cache, strikes)

        self.assertTrue(result)
        self.assertEqual(strikes["dead.example"], 10)


    def test_should_skip_domain_uses_dns_cache(self):
        dns_cache = {"dead.example": True}
        strikes = {}

        with patch("list_sources.is_dead_domain") as mock_dns:
            result = should_skip_domain("dead.example", dns_cache, strikes)

        self.assertFalse(result)
        self.assertEqual(strikes, {"dead.example": 1})
        mock_dns.assert_not_called()

    def test_should_skip_domain_counts_only_one_strike_per_run(self):
        dns_cache = {}
        counted_hosts = set()
        strikes = {}

        with patch("list_sources.is_dead_domain", return_value=True) as mock_dns:
            first_result = should_skip_domain(
                "dead.example", dns_cache, strikes, counted_hosts
            )
            second_result = should_skip_domain(
                "dead.example", dns_cache, strikes, counted_hosts
            )

        self.assertFalse(first_result)
        self.assertFalse(second_result)
        self.assertEqual(strikes, {"dead.example": 1})
        mock_dns.assert_called_once_with("dead.example")

    def test_save_newly_confirmed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                save_newly_confirmed(["example.com", "another.com"])

                with open("debug/dead_domains.txt", "r", encoding="utf-8") as f:
                    result = f.read()

                self.assertEqual(result, "example.com\nanother.com\n")
            finally:
                os.chdir(original_dir)

    def test_save_newly_confirmed_preserves_existing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                with open("debug/dead_domains.txt", "w", encoding="utf-8") as f:
                    f.write("existing.com\n")

                save_newly_confirmed(["new.example.com"])

                with open("debug/dead_domains.txt", "r", encoding="utf-8") as f:
                    result = f.read()

                self.assertEqual(
                    result,
                    "existing.com\nnew.example.com\n",
                )
            finally:
                os.chdir(original_dir)

    def test_save_newly_confirmed_empty(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)

                save_newly_confirmed([])

                self.assertFalse(os.path.exists("debug/dead_domains.txt"))
            finally:
                os.chdir(original_dir)

    def test_save_dead_strikes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                strikes = {
                    "zebra.com": 3,
                    "example.com": 7,
                }

                save_dead_strikes(strikes)

                with open("debug/dead_strikes.json", "r", encoding="utf-8") as f:
                    result = json.load(f)

                self.assertEqual(result, strikes)
            finally:
                os.chdir(original_dir)

    def test_save_dead_strikes_empty(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                save_dead_strikes({})

                with open("debug/dead_strikes.json", "r", encoding="utf-8") as f:
                    result = json.load(f)

                self.assertEqual(result, {})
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

    def test_main_workflow(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                # Set up the whitelist.
                with open("whitelist.txt", "w", encoding="utf-8") as f:
                    f.write("allowed.example\n")

                # Set up existing strike counts.
                with open("debug/dead_strikes.json", "w", encoding="utf-8") as f:
                    json.dump({
                        "dead.example": 9,
                        "stale.example": 4,
                    }, f)

                # Set up an already-confirmed dead domain.
                with open("debug/dead_domains.txt", "w", encoding="utf-8") as f:
                    f.write("already-known.example\n")

                # Simulate the contents fetched from the sources.
                mock_lines = [
                    ("manual_denylist.txt", "||manual.example^"),
                    ("manual_denylist.txt", "||allowed.example^"),
                    ("https://example.test/remote.txt", "||live.example^"),
                    ("https://example.test/remote.txt", "||dead.example^"),
                ]

                with patch(
                    "list_sources.fetch_source_lines",
                    return_value=(mock_lines, set()),
                ), patch(
                    "list_sources.is_dead_domain",
                    side_effect=lambda host: host == "dead.example",
                ):
                    main()

                # Check the generated blocklist.
                with open("blocklist.txt", "r", encoding="utf-8") as f:
                    blocklist = f.read()

                self.assertIn("! Number of entries: 2", blocklist)
                self.assertIn("||manual.example^", blocklist)
                self.assertIn("||live.example^", blocklist)
                self.assertNotIn("||allowed.example^", blocklist)
                self.assertNotIn("||dead.example^", blocklist)

                # Check updated strike counts.
                with open("debug/dead_strikes.json", "r", encoding="utf-8") as f:
                    strikes = json.load(f)

                self.assertEqual(strikes, {"dead.example": 10})

                # Check newly confirmed dead domains.
                with open("debug/dead_domains.txt", "r", encoding="utf-8") as f:
                    known_dead = f.read().splitlines()

                self.assertEqual(
                    known_dead,
                    ["already-known.example", "dead.example"],
                )

            finally:
                os.chdir(original_dir)

    def test_main_zero_rules_preserves_existing_blocklist(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                # Whitelist the only fetched domain.
                with open("whitelist.txt", "w", encoding="utf-8") as f:
                    f.write("allowed.example\n")

                # Create an existing blocklist.
                original_blocklist = (
                    "[Adblock Plus]\n"
                    "||previous.example^\n"
                )

                with open("blocklist.txt", "w", encoding="utf-8") as f:
                    f.write(original_blocklist)

                # Simulate a source containing only the whitelisted domain.
                mock_lines = [
                    ("manual_denylist.txt", "||allowed.example^"),
                ]

                with patch(
                    "list_sources.fetch_source_lines",
                    return_value=(mock_lines, set()),
                ):
                    main()

                # The existing blocklist must remain untouched.
                with open("blocklist.txt", "r", encoding="utf-8") as f:
                    result = f.read()

                self.assertEqual(result, original_blocklist)

            finally:
                os.chdir(original_dir)


    def test_main_preserves_strikes_when_remote_source_fails(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                with open("debug/dead_strikes.json", "w", encoding="utf-8") as f:
                    json.dump({"missing.example": 4}, f)

                mock_lines = [
                    ("manual_denylist.txt", "||manual.example^"),
                ]

                failed_sources = {
                    "https://example.com/remote.txt"
                }

                with patch(
                    "list_sources.fetch_source_lines",
                    return_value=(mock_lines, failed_sources),
                ):
                    main()

                with open("debug/dead_strikes.json", "r", encoding="utf-8") as f:
                    strikes = json.load(f)

                self.assertEqual(strikes, {"missing.example": 4})

            finally:
                os.chdir(original_dir)

    def test_is_dead_domain_does_not_change_global_socket_timeout(self):
        original_timeout = socket.getdefaulttimeout()

        try:
            is_dead_domain("example.com")

            self.assertEqual(
                socket.getdefaulttimeout(),
                original_timeout,
            )
        finally:
            socket.setdefaulttimeout(original_timeout)

    def test_load_dead_strikes_handles_os_error(self):
        with patch(
            "builtins.open",
            side_effect=PermissionError("Permission denied"),
        ):
            strikes = load_dead_strikes()

        self.assertEqual(strikes, {})

    def test_save_dead_strikes_creates_valid_json(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                strikes = {
                    "example.com": 4,
                    "example.org": 7,
                }

                save_dead_strikes(strikes)

                with open(
                    "debug/dead_strikes.json",
                    "r",
                    encoding="utf-8",
                ) as f:
                    saved_strikes = json.load(f)

                self.assertEqual(saved_strikes, strikes)

            finally:
                os.chdir(original_dir)

    def test_save_dead_strikes_preserves_existing_file_on_write_failure(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                original_strikes = {"example.com": 4}

                with open(
                    "debug/dead_strikes.json",
                    "w",
                    encoding="utf-8",
                ) as f:
                    json.dump(original_strikes, f)

                with patch(
                    "list_sources.json.dump",
                    side_effect=OSError("Disk write failed"),
                ):
                    with self.assertRaises(OSError):
                        save_dead_strikes({"example.org": 7})

                with open(
                    "debug/dead_strikes.json",
                    "r",
                    encoding="utf-8",
                ) as f:
                    saved_strikes = json.load(f)

                self.assertEqual(saved_strikes, original_strikes)

            finally:
                os.chdir(original_dir)

    def test_save_dead_strikes_removes_temp_file_on_write_failure(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                with patch(
                    "list_sources.json.dump",
                    side_effect=OSError("Disk write failed"),
                ):
                    with self.assertRaises(OSError):
                        save_dead_strikes({"example.org": 7})

                self.assertEqual(
                    os.listdir("debug"),
                    [],
                )

            finally:
                os.chdir(original_dir)

    def test_load_known_dead_propagates_os_error(self):
        with patch(
            "builtins.open",
            side_effect=OSError("Disk read failed"),
        ):
            with self.assertRaises(OSError):
                load_known_dead()

    def test_save_newly_confirmed_avoids_duplicates(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                with open(
                    "debug/dead_domains.txt",
                    "w",
                    encoding="utf-8",
                ) as f:
                    f.write("example.com\n")

                save_newly_confirmed(["example.com"])

                with open(
                    "debug/dead_domains.txt",
                    "r",
                    encoding="utf-8",
                ) as f:
                    result = f.read()

                self.assertEqual(result, "example.com\n")

            finally:
                os.chdir(original_dir)

    def test_save_newly_confirmed_avoids_duplicates_in_input(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_dir = os.getcwd()

            try:
                os.chdir(temp_dir)
                os.makedirs("debug")

                save_newly_confirmed(
                    ["example.com", "example.com"]
                )

                with open(
                    "debug/dead_domains.txt",
                    "r",
                    encoding="utf-8",
                ) as f:
                    result = f.read()

                self.assertEqual(result, "example.com\n")

            finally:
                os.chdir(original_dir)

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