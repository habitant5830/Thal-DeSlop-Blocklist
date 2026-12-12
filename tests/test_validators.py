
import unittest

from processing.validators import is_valid_domain


class TestDomainValidator(unittest.TestCase):

    def test_valid_domains(self):
        valid_domains = [
            "example.com",
            "sub.example.com",
            "my-domain.org",
            "*.example.com",
        ]

        for domain in valid_domains:
            with self.subTest(domain=domain):
                self.assertTrue(is_valid_domain(domain))

    def test_invalid_domains(self):
        invalid_domains = [
            "",
            "localhost",
            "example..com",
            "-example.com",
            "example-.com",
            "192.168.1.1",
            "https://example.com",
            "foo.*",
        ]

        for domain in invalid_domains:
            with self.subTest(domain=domain):
                self.assertFalse(is_valid_domain(domain))

    def test_wildcard_disabled(self):
        self.assertFalse(
            is_valid_domain("*.example.com", allow_wildcard=False)
        )


if __name__ == "__main__":
    unittest.main()
