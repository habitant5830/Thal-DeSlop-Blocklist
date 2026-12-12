import json
import os
import tempfile
import unittest

from unittest.mock import patch

from processing.registry import (
    load_registry,
    validate_domain_record,
)


def make_valid_record():
    return {
        "domain": "example.com",
        "category": "ai-content-farms",
        "reason": "Primarily publishes mass-produced, low-value AI articles.",
        "confidence": "high",
        "status": "approved",
        "evidence": [
            {
                "url": "https://example.com/",
                "observation": "Repeated examples of mass-produced articles.",
                "checked_at": "2026-12-12",
            }
        ],
        "date_added": "2026-12-12",
        "last_reviewed": "2026-12-12",
    }


class TestLoadRegistry(unittest.TestCase):

    def test_loads_valid_registry(self):
        registry_data = {
            "schema_version": 1,
            "domains": [],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = os.path.join(temp_dir, "domains.json")

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump(registry_data, file)

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                result = load_registry()

        self.assertEqual(result, registry_data)

    def test_missing_registry_raises_error(self):
        with patch(
            "processing.registry.REGISTRY_FILE",
            "missing_domains.json",
        ):
            with self.assertRaises(FileNotFoundError):
                load_registry()

    def test_invalid_json_raises_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = os.path.join(temp_dir, "domains.json")

            with open(registry_path, "w", encoding="utf-8") as file:
                file.write("{invalid json}")

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                with self.assertRaises(ValueError):
                    load_registry()

    def test_rejects_non_object_registry(self):
        self.assert_invalid_registry([])

    def test_rejects_unsupported_schema_version(self):
        self.assert_invalid_registry({
            "schema_version": 2,
            "domains": [],
        })

    def test_rejects_non_list_domains(self):
        self.assert_invalid_registry({
            "schema_version": 1,
            "domains": {},
        })

    def assert_invalid_registry(self, registry_data):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = os.path.join(temp_dir, "domains.json")

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump(registry_data, file)

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                with self.assertRaises(ValueError):
                    load_registry()

    def test_rejects_invalid_domain_record_in_registry(self):
        import json
        import tempfile
        from unittest.mock import patch

        from processing.registry import load_registry

        registry = {
            "schema_version": 1,
            "domains": [
                {
                    **make_valid_record(),
                    "domain": "not a valid domain",
                }
            ],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = f"{temp_dir}/domains.json"

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump(registry, file)

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                with self.assertRaises(ValueError):
                    load_registry()


    def test_rejects_duplicate_domains(self):
        import json
        import tempfile
        from unittest.mock import patch

        from processing.registry import load_registry

        record = make_valid_record()

        registry = {
            "schema_version": 1,
            "domains": [
                record,
                make_valid_record(),
            ],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = f"{temp_dir}/domains.json"

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump(registry, file)

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                with self.assertRaisesRegex(ValueError, "Duplicate domain"):
                    load_registry()

class TestGetApprovedDomains(unittest.TestCase):

    def test_returns_only_approved_domains(self):
        from processing.registry import get_approved_domains

        registry = {
            "schema_version": 1,
            "domains": [
                {
                    **make_valid_record(),
                    "domain": "approved-example.com",
                    "status": "approved",
                    "confidence": "high",
                },
                {
                    **make_valid_record(),
                    "domain": "discovered-example.com",
                    "status": "discovered",
                },
                {
                    **make_valid_record(),
                    "domain": "review-example.com",
                    "status": "review",
                },
                {
                    **make_valid_record(),
                    "domain": "rejected-example.com",
                    "status": "rejected",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = f"{temp_dir}/domains.json"

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump(registry, file)

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                result = get_approved_domains()

        self.assertEqual(result, ["approved-example.com"])

    def test_returns_empty_list_when_no_domains_are_approved(self):
        from processing.registry import get_approved_domains

        registry = {
            "schema_version": 1,
            "domains": [
                {
                    **make_valid_record(),
                    "status": "discovered",
                },
                {
                    **make_valid_record(),
                    "domain": "another-example.com",
                    "status": "review",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = f"{temp_dir}/domains.json"

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump(registry, file)

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                result = get_approved_domains()

        self.assertEqual(result, [])

class TestValidateDomainRecord(unittest.TestCase):

    def test_accepts_valid_record(self):
        validate_domain_record(make_valid_record())

    def test_rejects_non_object_record(self):
        with self.assertRaises(ValueError):
            validate_domain_record([])

    def test_rejects_missing_required_field(self):
        record = make_valid_record()
        del record["reason"]

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_invalid_domain(self):
        record = make_valid_record()
        record["domain"] = "not a valid domain"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_wildcard_domain(self):
        record = make_valid_record()
        record["domain"] = "*.example.com"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_uppercase_domain(self):
        record = make_valid_record()
        record["domain"] = "Example.com"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_invalid_category(self):
        record = make_valid_record()
        record["category"] = "general-ai"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_empty_reason(self):
        record = make_valid_record()
        record["reason"] = "   "

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_invalid_confidence(self):
        record = make_valid_record()
        record["confidence"] = "certain"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_invalid_status(self):
        record = make_valid_record()
        record["status"] = "published"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_approved_medium_confidence(self):
        record = make_valid_record()
        record["confidence"] = "medium"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_approved_low_confidence(self):
        record = make_valid_record()
        record["confidence"] = "low"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_empty_evidence(self):
        record = make_valid_record()
        record["evidence"] = []

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_non_object_evidence(self):
        record = make_valid_record()
        record["evidence"] = ["https://example.com/"]

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_missing_evidence_field(self):
        record = make_valid_record()
        del record["evidence"][0]["observation"]

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_invalid_evidence_url(self):
        record = make_valid_record()
        record["evidence"][0]["url"] = "not-a-url"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_non_http_evidence_url(self):
        record = make_valid_record()
        record["evidence"][0]["url"] = "ftp://example.com/file"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_invalid_evidence_date(self):
        record = make_valid_record()
        record["evidence"][0]["checked_at"] = "2026-99-99"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_invalid_date_added(self):
        record = make_valid_record()
        record["date_added"] = "not-a-date"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

    def test_rejects_invalid_last_reviewed(self):
        record = make_valid_record()
        record["last_reviewed"] = "not-a-date"

        with self.assertRaises(ValueError):
            validate_domain_record(record)

class TestAddDomainRecord(unittest.TestCase):

    def test_rolls_back_registry_when_audit_write_fails(self):
        from processing.registry import add_domain_record

        record = make_valid_record()
        original_registry = load_registry()

        with patch(
            "processing.registry.record_audit_event",
            side_effect=OSError("Simulated audit failure"),
        ):
            with self.assertRaises(OSError):
                add_domain_record(record)

        self.assertEqual(load_registry(), original_registry)

    def test_adds_valid_domain_record(self):
        from processing.registry import add_domain_record, load_registry

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = f"{temp_dir}/domains.json"

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump({
                    "schema_version": 1,
                    "domains": [],
                }, file)

            record = make_valid_record()

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                add_domain_record(record)
                registry = load_registry()

            self.assertEqual(len(registry["domains"]), 1)
            self.assertEqual(registry["domains"][0]["domain"], record["domain"])


    def test_records_candidate_added_event(self):
        from processing.registry import (
            add_domain_record,
            load_audit_log,
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = os.path.join(temp_dir, "domains.json")
            audit_path = os.path.join(temp_dir, "audit.json")

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump({
                    "schema_version": 1,
                    "domains": [],
                }, file)

            with (
                patch("processing.registry.REGISTRY_FILE", registry_path),
                patch("processing.registry.AUDIT_FILE", audit_path),
            ):
                record = make_valid_record()
                add_domain_record(record)

                audit_log = load_audit_log()

            self.assertEqual(len(audit_log["events"]), 1)

            event = audit_log["events"][0]

            self.assertEqual(event["domain"], "example.com")
            self.assertEqual(event["event_type"], "candidate_added")
            self.assertEqual(event["details"]["status"], "approved")
            self.assertEqual(event["details"]["confidence"], "high")


    def test_preserves_existing_records(self):
        from processing.registry import add_domain_record, load_registry

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = f"{temp_dir}/domains.json"

            existing_record = make_valid_record()

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump({
                    "schema_version": 1,
                    "domains": [existing_record],
                }, file)

            new_record = make_valid_record()
            new_record["domain"] = "another-example.com"

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                add_domain_record(new_record)
                registry = load_registry()

            self.assertEqual(len(registry["domains"]), 2)
            self.assertEqual(
                [record["domain"] for record in registry["domains"]],
                [
                    existing_record["domain"],
                    "another-example.com",
                ],
            )

    def test_rejects_duplicate_domain(self):
        from processing.registry import add_domain_record

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = f"{temp_dir}/domains.json"

            record = make_valid_record()

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump({
                    "schema_version": 1,
                    "domains": [record],
                }, file)

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                with self.assertRaisesRegex(ValueError, "already exists"):
                    add_domain_record(record)

    def test_rejects_invalid_record(self):
        from processing.registry import add_domain_record

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = f"{temp_dir}/domains.json"

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump({
                    "schema_version": 1,
                    "domains": [],
                }, file)

            record = make_valid_record()
            record["domain"] = "invalid domain"

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                with self.assertRaises(ValueError):
                    add_domain_record(record)

    def test_preserves_registry_on_write_failure(self):
        from processing.registry import add_domain_record

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = f"{temp_dir}/domains.json"

            original_registry = {
                "schema_version": 1,
                "domains": [],
            }

            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump(original_registry, file)

            with patch("processing.registry.REGISTRY_FILE", registry_path):
                with patch(
                    "processing.registry.tempfile.NamedTemporaryFile",
                    side_effect=OSError("Simulated write failure"),
                ):
                    with self.assertRaises(OSError):
                        add_domain_record(make_valid_record())

            with open(registry_path, "r", encoding="utf-8") as file:
                result = json.load(file)

            self.assertEqual(result, original_registry)

class TestUpdateDomainStatus(unittest.TestCase):

    def test_rolls_back_registry_when_audit_write_fails(self):
        from processing.registry import update_domain_status

        original_registry = load_registry()

        with patch(
            "processing.registry.record_audit_event",
            side_effect=OSError("Simulated audit failure"),
        ):
            with self.assertRaises(OSError):
                update_domain_status(self.record["domain"], "rejected")

        self.assertEqual(load_registry(), original_registry)

    def test_records_status_change_event(self):
        from processing.registry import (
            update_domain_status,
            load_audit_log,
        )

        audit_path = os.path.join(
            self.temp_dir.name,
            "audit.json"
        )

        with patch("processing.registry.AUDIT_FILE", audit_path):
            update_domain_status(
                self.record["domain"],
                "approved"
            )

            audit_log = load_audit_log()

        self.assertEqual(len(audit_log["events"]), 1)

        event = audit_log["events"][0]

        self.assertEqual(event["event_type"], "status_changed")
        self.assertEqual(event["details"]["old_status"], "review")
        self.assertEqual(event["details"]["new_status"], "approved")

    def test_does_not_record_unchanged_status(self):
        from processing.registry import (
            update_domain_status,
            load_audit_log,
        )

        audit_path = os.path.join(
            self.temp_dir.name,
            "audit.json"
        )

        with patch("processing.registry.AUDIT_FILE", audit_path):
            update_domain_status(
                self.record["domain"],
                "review"
            )

            audit_log = load_audit_log()

        self.assertEqual(audit_log["events"], [])


    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.registry_path = os.path.join(
            self.temp_dir.name,
            "domains.json"
        )

        self.audit_path = os.path.join(
            self.temp_dir.name,
            "audit.json"
        )

        self.registry_patcher = patch(
            "processing.registry.REGISTRY_FILE",
            self.registry_path
        )
        self.registry_patcher.start()

        self.audit_patcher = patch(
            "processing.registry.AUDIT_FILE",
            self.audit_path
        )
        self.audit_patcher.start()

        self.record = make_valid_record()
        self.record["status"] = "review"

        with open(self.registry_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "domains": [self.record]
                },
                file
            )

    def tearDown(self):
        self.audit_patcher.stop()
        self.registry_patcher.stop()
        self.temp_dir.cleanup()

    def test_updates_domain_status(self):
        from processing.registry import update_domain_status

        update_domain_status(
            self.record["domain"],
            "approved"
        )

        registry = load_registry()

        self.assertEqual(
            registry["domains"][0]["status"],
            "approved"
        )

    def test_updates_last_reviewed_date(self):
        from processing.registry import update_domain_status
        from datetime import date

        update_domain_status(
            self.record["domain"],
            "rejected"
        )

        registry = load_registry()

        self.assertEqual(
            registry["domains"][0]["last_reviewed"],
            date.today().isoformat()
        )

    def test_rejects_invalid_status(self):
        from processing.registry import update_domain_status

        with self.assertRaises(ValueError):
            update_domain_status(
                self.record["domain"],
                "published"
            )

    def test_rejects_approval_without_high_confidence(self):
        from processing.registry import update_domain_status

        self.record["confidence"] = "medium"

        with open(self.registry_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "domains": [self.record]
                },
                file
            )

        with self.assertRaises(ValueError):
            update_domain_status(
                self.record["domain"],
                "approved"
            )

    def test_rejects_unknown_domain(self):
        from processing.registry import update_domain_status

        with self.assertRaises(ValueError):
            update_domain_status(
                "unknown.example",
                "approved"
            )

    def test_preserves_registry_on_write_failure(self):
        from processing.registry import update_domain_status

        with open(self.registry_path, "r", encoding="utf-8") as file:
            original_content = file.read()

        with patch(
            "processing.registry.save_registry",
            side_effect=OSError("Simulated write failure")
        ):
            with self.assertRaises(OSError):
                update_domain_status(
                    self.record["domain"],
                    "rejected"
                )

        with open(self.registry_path, "r", encoding="utf-8") as file:
            self.assertEqual(file.read(), original_content)

class TestAddDomainEvidence(unittest.TestCase):

    def test_rolls_back_registry_when_audit_write_fails(self):
        from processing.registry import add_domain_evidence

        original_registry = load_registry()

        with patch(
            "processing.registry.record_audit_event",
            side_effect=OSError("Simulated audit failure"),
        ):
            with self.assertRaises(OSError):
                add_domain_evidence(
                    self.record["domain"],
                    "https://example.com/evidence",
                    "Simulated investigation observation.",
                )

        self.assertEqual(load_registry(), original_registry)

    def test_records_evidence_added_event(self):
        from processing.registry import (
            add_domain_evidence,
            load_audit_log,
        )

        audit_path = os.path.join(
            self.temp_dir.name,
            "audit.json"
        )

        observation = "Repeated automated article publishing observed."

        with patch("processing.registry.AUDIT_FILE", audit_path):
            add_domain_evidence(
                self.record["domain"],
                "https://example.com/about",
                observation,
            )

            audit_log = load_audit_log()

        self.assertEqual(len(audit_log["events"]), 1)

        event = audit_log["events"][0]

        self.assertEqual(event["event_type"], "evidence_added")
        self.assertEqual(event["domain"], self.record["domain"])
        self.assertEqual(
            event["details"]["url"],
            "https://example.com/about"
        )
        self.assertEqual(
            event["details"]["observation"],
            observation
        )

    def test_does_not_record_evidence_when_registry_write_fails(self):
        from processing.registry import add_domain_evidence

        audit_path = os.path.join(
            self.temp_dir.name,
            "audit.json"
        )

        with (
            patch("processing.registry.AUDIT_FILE", audit_path),
            patch(
                "processing.registry.save_registry",
                side_effect=OSError("Simulated write failure")
            ),
        ):
            with self.assertRaises(OSError):
                add_domain_evidence(
                    self.record["domain"],
                    "https://example.com/about",
                    "Additional observation."
                )

        self.assertFalse(os.path.exists(audit_path))

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.registry_path = os.path.join(
            self.temp_dir.name,
            "domains.json"
        )

        self.registry_patcher = patch(
            "processing.registry.REGISTRY_FILE",
            self.registry_path
        )
        self.registry_patcher.start()

        self.record = make_valid_record()
        self.record["status"] = "review"

        with open(self.registry_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "domains": [self.record]
                },
                file
            )

    def tearDown(self):
        self.registry_patcher.stop()
        self.temp_dir.cleanup()

    def test_adds_evidence_record(self):
        from processing.registry import add_domain_evidence

        add_domain_evidence(
            self.record["domain"],
            "https://example.com/about",
            "Website publishes automatically generated articles."
        )

        registry = load_registry()
        evidence = registry["domains"][0]["evidence"]

        self.assertEqual(len(evidence), 2)
        self.assertEqual(
            evidence[-1]["observation"],
            "Website publishes automatically generated articles."
        )

    def test_sets_evidence_date(self):
        from processing.registry import add_domain_evidence
        from datetime import date

        add_domain_evidence(
            self.record["domain"],
            "https://example.com/about",
            "Observed content patterns."
        )

        registry = load_registry()

        self.assertEqual(
            registry["domains"][0]["evidence"][-1]["checked_at"],
            date.today().isoformat()
        )

    def test_updates_last_reviewed(self):
        from processing.registry import add_domain_evidence
        from datetime import date

        add_domain_evidence(
            self.record["domain"],
            "https://example.com/about",
            "Observed content patterns."
        )

        registry = load_registry()

        self.assertEqual(
            registry["domains"][0]["last_reviewed"],
            date.today().isoformat()
        )

    def test_preserves_existing_evidence(self):
        from processing.registry import add_domain_evidence

        original_evidence = list(self.record["evidence"])

        add_domain_evidence(
            self.record["domain"],
            "https://example.com/about",
            "Additional observation."
        )

        registry = load_registry()
        evidence = registry["domains"][0]["evidence"]

        self.assertEqual(evidence[0], original_evidence[0])
        self.assertEqual(len(evidence), len(original_evidence) + 1)

    def test_rejects_invalid_evidence_url(self):
        from processing.registry import add_domain_evidence

        with self.assertRaises(ValueError):
            add_domain_evidence(
                self.record["domain"],
                "not-a-valid-url",
                "Invalid evidence URL."
            )

    def test_rejects_unknown_domain(self):
        from processing.registry import add_domain_evidence

        with self.assertRaises(ValueError):
            add_domain_evidence(
                "unknown.example",
                "https://example.com/about",
                "Unknown domain."
            )

    def test_preserves_registry_on_write_failure(self):
        from processing.registry import add_domain_evidence

        with open(self.registry_path, "r", encoding="utf-8") as file:
            original_content = file.read()

        with patch(
            "processing.registry.save_registry",
            side_effect=OSError("Simulated write failure")
        ):
            with self.assertRaises(OSError):
                add_domain_evidence(
                    self.record["domain"],
                    "https://example.com/about",
                    "Additional observation."
                )

        with open(self.registry_path, "r", encoding="utf-8") as file:
            self.assertEqual(file.read(), original_content)

class TestUpdateDomainAssessment(unittest.TestCase):

    def test_rolls_back_registry_when_audit_write_fails(self):
        from processing.registry import update_domain_assessment

        original_registry = load_registry()

        with patch(
            "processing.registry.record_audit_event",
            side_effect=OSError("Simulated audit failure"),
        ):
            with self.assertRaises(OSError):
                update_domain_assessment(
                    self.record["domain"],
                    self.record["category"],
                    "Updated investigation findings.",
                    self.record["confidence"],
                )

        self.assertEqual(load_registry(), original_registry)

    def test_records_assessment_updated_event(self):
        from processing.registry import (
            update_domain_assessment,
            load_audit_log,
        )

        audit_path = os.path.join(
            self.temp_dir.name,
            "audit.json"
        )

        new_reason = "Confirmed mass-produced AI content."

        with patch("processing.registry.AUDIT_FILE", audit_path):
            update_domain_assessment(
                self.record["domain"],
                "ai-content-farms",
                new_reason,
                "high",
            )

            audit_log = load_audit_log()

        self.assertEqual(len(audit_log["events"]), 1)

        event = audit_log["events"][0]

        self.assertEqual(
            event["event_type"],
            "assessment_updated"
        )

        self.assertEqual(
            event["details"]["old_assessment"]["reason"],
            self.record["reason"]
        )

        self.assertEqual(
            event["details"]["new_assessment"]["reason"],
            new_reason
        )

        self.assertEqual(
            event["details"]["new_assessment"]["confidence"],
            "high"
        )

    def test_does_not_record_assessment_when_registry_write_fails(self):
        from processing.registry import update_domain_assessment

        audit_path = os.path.join(
            self.temp_dir.name,
            "audit.json"
        )

        with (
            patch("processing.registry.AUDIT_FILE", audit_path),
            patch(
                "processing.registry.save_registry",
                side_effect=OSError("Simulated write failure")
            ),
        ):
            with self.assertRaises(OSError):
                update_domain_assessment(
                    self.record["domain"],
                    "ai-content-farms",
                    "Updated investigation findings.",
                    "high",
                )

        self.assertFalse(os.path.exists(audit_path))

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.registry_path = os.path.join(
            self.temp_dir.name,
            "domains.json"
        )

        self.registry_patcher = patch(
            "processing.registry.REGISTRY_FILE",
            self.registry_path
        )
        self.registry_patcher.start()

        self.record = make_valid_record()
        self.record["status"] = "review"

        with open(self.registry_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "domains": [self.record]
                },
                file
            )

    def tearDown(self):
        self.registry_patcher.stop()
        self.temp_dir.cleanup()

    def test_updates_assessment(self):
        from processing.registry import update_domain_assessment

        update_domain_assessment(
            self.record["domain"],
            "ai-content-farms",
            "Publishes mass-produced AI-generated articles.",
            "high"
        )

        registry = load_registry()
        updated = registry["domains"][0]

        self.assertEqual(updated["category"], "ai-content-farms")
        self.assertEqual(
            updated["reason"],
            "Publishes mass-produced AI-generated articles."
        )
        self.assertEqual(updated["confidence"], "high")

    def test_updates_last_reviewed(self):
        from processing.registry import update_domain_assessment
        from datetime import date

        update_domain_assessment(
            self.record["domain"],
            "ai-content-farms",
            "Updated investigation findings.",
            "high"
        )

        registry = load_registry()

        self.assertEqual(
            registry["domains"][0]["last_reviewed"],
            date.today().isoformat()
        )

    def test_rejects_invalid_category(self):
        from processing.registry import update_domain_assessment

        with self.assertRaises(ValueError):
            update_domain_assessment(
                self.record["domain"],
                "invalid-category",
                "Investigation findings.",
                "high"
            )

    def test_rejects_invalid_confidence(self):
        from processing.registry import update_domain_assessment

        with self.assertRaises(ValueError):
            update_domain_assessment(
                self.record["domain"],
                "ai-content-farms",
                "Investigation findings.",
                "certain"
            )

    def test_prevents_approved_domain_from_losing_high_confidence(self):
        from processing.registry import update_domain_assessment

        self.record["status"] = "approved"

        with open(self.registry_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "domains": [self.record]
                },
                file
            )

        with self.assertRaises(ValueError):
            update_domain_assessment(
                self.record["domain"],
                "ai-content-farms",
                "Updated investigation findings.",
                "medium"
            )

    def test_rejects_unknown_domain(self):
        from processing.registry import update_domain_assessment

        with self.assertRaises(ValueError):
            update_domain_assessment(
                "unknown.example",
                "ai-content-farms",
                "Investigation findings.",
                "high"
            )

    def test_preserves_registry_on_write_failure(self):
        from processing.registry import update_domain_assessment

        with open(self.registry_path, "r", encoding="utf-8") as file:
            original_content = file.read()

        with patch(
            "processing.registry.save_registry",
            side_effect=OSError("Simulated write failure")
        ):
            with self.assertRaises(OSError):
                update_domain_assessment(
                    self.record["domain"],
                    "ai-content-farms",
                    "Updated investigation findings.",
                    "high"
                )

        with open(self.registry_path, "r", encoding="utf-8") as file:
            self.assertEqual(file.read(), original_content)

class TestGetDomainsByStatus(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.registry_path = os.path.join(
            self.temp_dir.name,
            "domains.json"
        )

        self.registry_patcher = patch(
            "processing.registry.REGISTRY_FILE",
            self.registry_path
        )
        self.registry_patcher.start()

        records = []

        for domain, status in [
            ("discovered.example", "discovered"),
            ("review.example", "review"),
            ("approved.example", "approved"),
            ("rejected.example", "rejected"),
        ]:
            record = make_valid_record()
            record["domain"] = domain
            record["status"] = status
            records.append(record)

        with open(self.registry_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "domains": records
                },
                file
            )

    def tearDown(self):
        self.registry_patcher.stop()
        self.temp_dir.cleanup()

    def test_returns_all_domains(self):
        from processing.registry import get_domains_by_status

        domains = get_domains_by_status()

        self.assertEqual(len(domains), 4)

    def test_filters_discovered_domains(self):
        from processing.registry import get_domains_by_status

        domains = get_domains_by_status("discovered")

        self.assertEqual(len(domains), 1)
        self.assertEqual(domains[0]["domain"], "discovered.example")

    def test_filters_review_domains(self):
        from processing.registry import get_domains_by_status

        domains = get_domains_by_status("review")

        self.assertEqual(len(domains), 1)
        self.assertEqual(domains[0]["domain"], "review.example")

    def test_filters_approved_domains(self):
        from processing.registry import get_domains_by_status

        domains = get_domains_by_status("approved")

        self.assertEqual(len(domains), 1)
        self.assertEqual(domains[0]["domain"], "approved.example")

    def test_filters_rejected_domains(self):
        from processing.registry import get_domains_by_status

        domains = get_domains_by_status("rejected")

        self.assertEqual(len(domains), 1)
        self.assertEqual(domains[0]["domain"], "rejected.example")

    def test_returns_empty_list_when_no_matches(self):
        from processing.registry import get_domains_by_status

        domains = get_domains_by_status("review")

        self.assertEqual(len(domains), 1)

        registry = load_registry()
        registry["domains"] = []

        with open(self.registry_path, "w", encoding="utf-8") as file:
            json.dump(registry, file)

        self.assertEqual(get_domains_by_status("review"), [])

    def test_rejects_invalid_status(self):
        from processing.registry import get_domains_by_status

        with self.assertRaises(ValueError):
            get_domains_by_status("published")

class TestGetDomainReport(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.registry_path = os.path.join(
            self.temp_dir.name,
            "domains.json"
        )

        self.registry_patcher = patch(
            "processing.registry.REGISTRY_FILE",
            self.registry_path
        )
        self.registry_patcher.start()

        self.record = make_valid_record()
        self.record["status"] = "review"

        with open(self.registry_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "domains": [self.record]
                },
                file
            )

    def tearDown(self):
        self.registry_patcher.stop()
        self.temp_dir.cleanup()

    def test_returns_complete_domain_record(self):
        from processing.registry import get_domain_report

        report = get_domain_report(self.record["domain"])

        self.assertEqual(report, self.record)

    def test_returns_domain_evidence(self):
        from processing.registry import get_domain_report

        report = get_domain_report(self.record["domain"])

        self.assertEqual(report["evidence"], self.record["evidence"])

    def test_returns_domain_assessment(self):
        from processing.registry import get_domain_report

        report = get_domain_report(self.record["domain"])

        self.assertEqual(report["category"], self.record["category"])
        self.assertEqual(report["reason"], self.record["reason"])
        self.assertEqual(report["confidence"], self.record["confidence"])

    def test_rejects_unknown_domain(self):
        from processing.registry import get_domain_report

        with self.assertRaises(ValueError):
            get_domain_report("unknown.example")


class TestGetRegistrySummary(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.registry_path = os.path.join(
            self.temp_dir.name,
            "domains.json"
        )

        self.registry_patcher = patch(
            "processing.registry.REGISTRY_FILE",
            self.registry_path
        )
        self.registry_patcher.start()

        records = []

        for domain, status in [
            ("discovered.example", "discovered"),
            ("review.example", "review"),
            ("approved-one.example", "approved"),
            ("approved-two.example", "approved"),
            ("rejected.example", "rejected"),
        ]:
            record = make_valid_record()
            record["domain"] = domain
            record["status"] = status
            records.append(record)

        with open(self.registry_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "domains": records
                },
                file
            )

    def tearDown(self):
        self.registry_patcher.stop()
        self.temp_dir.cleanup()

    def test_counts_domains_by_status(self):
        from processing.registry import get_registry_summary

        summary = get_registry_summary()

        self.assertEqual(summary["discovered"], 1)
        self.assertEqual(summary["review"], 1)
        self.assertEqual(summary["approved"], 2)
        self.assertEqual(summary["rejected"], 1)

    def test_counts_total_domains(self):
        from processing.registry import get_registry_summary

        summary = get_registry_summary()

        self.assertEqual(summary["total"], 5)

    def test_returns_zero_counts_for_empty_registry(self):
        from processing.registry import get_registry_summary

        with open(self.registry_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "domains": []
                },
                file
            )

        summary = get_registry_summary()

        self.assertEqual(summary["total"], 0)

        for status in (
            "discovered",
            "review",
            "approved",
            "rejected",
        ):
            self.assertEqual(summary[status], 0)



class TestAuditLog(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.audit_path = os.path.join(
            self.temp_dir.name,
            "audit.json"
        )

        self.audit_patcher = patch(
            "processing.registry.AUDIT_FILE",
            self.audit_path
        )
        self.audit_patcher.start()

    def tearDown(self):
        self.audit_patcher.stop()
        self.temp_dir.cleanup()

    def write_audit_log(self, events):
        with open(self.audit_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "events": events,
                },
                file,
            )

    def make_candidate_event(self):
        return {
            "domain": "example.com",
            "event_type": "candidate_added",
            "timestamp": "2026-12-12T10:00:00+00:00",
            "details": {
                "category": "ai-content-farms",
                "reason": "Test investigation record.",
                "confidence": "medium",
                "status": "discovered",
            },
        }

    def test_loads_empty_log_when_file_is_missing(self):
        from processing.registry import load_audit_log

        result = load_audit_log()

        self.assertEqual(
            result,
            {
                "schema_version": 1,
                "events": [],
            }
        )

    def test_saves_and_loads_audit_log(self):
        from processing.registry import load_audit_log, save_audit_log

        audit_log = {
            "schema_version": 1,
            "events": [self.make_candidate_event()],
        }

        save_audit_log(audit_log)

        self.assertEqual(load_audit_log(), audit_log)

    def test_records_audit_event(self):
        from processing.registry import load_audit_log, record_audit_event

        details = self.make_candidate_event()["details"]

        record_audit_event(
            "example.com",
            "candidate_added",
            details,
        )

        audit_log = load_audit_log()

        self.assertEqual(len(audit_log["events"]), 1)

        event = audit_log["events"][0]

        self.assertEqual(event["domain"], "example.com")
        self.assertEqual(event["event_type"], "candidate_added")
        self.assertEqual(event["details"], details)
        self.assertTrue(event["timestamp"])

    def test_preserves_previous_events(self):
        from processing.registry import load_audit_log, record_audit_event

        record_audit_event(
            "example.com",
            "candidate_added",
            self.make_candidate_event()["details"],
        )

        record_audit_event(
            "example.com",
            "status_changed",
            {
                "old_status": "discovered",
                "new_status": "review",
            },
        )

        audit_log = load_audit_log()

        self.assertEqual(len(audit_log["events"]), 2)

    def test_returns_history_for_specific_domain(self):
        from processing.registry import get_domain_history, record_audit_event

        record_audit_event(
            "example.com",
            "candidate_added",
            self.make_candidate_event()["details"],
        )

        record_audit_event(
            "another.example",
            "candidate_added",
            self.make_candidate_event()["details"],
        )

        history = get_domain_history("example.com")

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["domain"], "example.com")

    def test_returns_empty_history_for_unknown_domain(self):
        from processing.registry import get_domain_history

        self.assertEqual(
            get_domain_history("unknown.example"),
            [],
        )

    def test_rejects_invalid_json(self):
        from processing.registry import load_audit_log

        with open(self.audit_path, "w", encoding="utf-8") as file:
            file.write("{invalid json}")

        with self.assertRaises(ValueError):
            load_audit_log()

    def test_rejects_unsupported_schema_version(self):
        from processing.registry import load_audit_log

        self.write_audit_log([])
        with open(self.audit_path, "r", encoding="utf-8") as file:
            audit_log = json.load(file)

        audit_log["schema_version"] = 2

        with open(self.audit_path, "w", encoding="utf-8") as file:
            json.dump(audit_log, file)

        with self.assertRaises(ValueError):
            load_audit_log()

    def test_rejects_non_list_events(self):
        from processing.registry import load_audit_log

        self.write_audit_log({})
        with open(self.audit_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "schema_version": 1,
                    "events": {},
                },
                file,
            )

        with self.assertRaises(ValueError):
            load_audit_log()

    def test_rejects_non_object_event(self):
        from processing.registry import load_audit_log

        self.write_audit_log(["invalid"])

        with self.assertRaisesRegex(ValueError, "JSON object"):
            load_audit_log()

    def test_rejects_unknown_event_type(self):
        from processing.registry import load_audit_log

        event = self.make_candidate_event()
        event["event_type"] = "unknown_event"

        self.write_audit_log([event])

        with self.assertRaisesRegex(ValueError, "Unknown audit event type"):
            load_audit_log()

    def test_rejects_timestamp_without_timezone(self):
        from processing.registry import load_audit_log

        event = self.make_candidate_event()
        event["timestamp"] = "2026-12-12T10:00:00"

        self.write_audit_log([event])

        with self.assertRaisesRegex(ValueError, "timezone"):
            load_audit_log()

    def test_rejects_incomplete_candidate_details(self):
        from processing.registry import load_audit_log

        event = self.make_candidate_event()
        event["details"] = {
            "status": "discovered",
        }

        self.write_audit_log([event])

        with self.assertRaisesRegex(ValueError, "candidate_added"):
            load_audit_log()

if __name__ == "__main__":
    unittest.main()