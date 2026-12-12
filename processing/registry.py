import json
import os
import tempfile
from urllib.parse import urlsplit
from datetime import date, datetime, timezone
import copy

from processing.validators import is_valid_domain

REGISTRY_FILE = "data/domains.json"

AUDIT_FILE = "data/audit.json"

VALID_CATEGORIES = {
    "ai-content-farms",
    "ai-seo-spam",
    "ai-fake-information",
    "ai-content-spam",
    "ai-wrapper-spam",
    "ai-tool-spam",
    "ai-service-bloat",
    "ai-generated-spam-services",
}

VALID_CONFIDENCE_LEVELS = {
    "high",
    "medium",
    "low",
}

VALID_STATUSES = {
    "discovered",
    "review",
    "approved",
    "rejected",
}

def validate_audit_event(event: dict) -> None:
    if not isinstance(event, dict):
        raise ValueError("Audit event must be a JSON object.")

    required_fields = {
        "domain",
        "event_type",
        "timestamp",
        "details",
    }

    if not required_fields.issubset(event):
        raise ValueError("Audit event is missing required fields.")

    domain = event["domain"]

    if not isinstance(domain, str) or not domain:
        raise ValueError("Audit event domain must be a non-empty string.")

    if domain != domain.strip().lower():
        raise ValueError("Audit event domain must be normalized.")

    event_type = event["event_type"]

    valid_event_types = {
        "candidate_added",
        "status_changed",
        "evidence_added",
        "assessment_updated",
    }

    if event_type not in valid_event_types:
        raise ValueError(f"Unknown audit event type: {event_type}")

    timestamp = event["timestamp"]

    if not isinstance(timestamp, str):
        raise ValueError("Audit event timestamp must be a string.")

    try:
        parsed_timestamp = datetime.fromisoformat(timestamp)
    except ValueError as error:
        raise ValueError("Invalid audit event timestamp.") from error

    if (
        parsed_timestamp.tzinfo is None
        or parsed_timestamp.utcoffset() is None
    ):
        raise ValueError("Audit event timestamp must include a timezone.")

    details = event["details"]

    if not isinstance(details, dict):
        raise ValueError("Audit event details must be a JSON object.")

    if event_type == "candidate_added":
        required = {"category", "reason", "confidence", "status"}

        if not required.issubset(details):
            raise ValueError("Invalid candidate_added event details.")

        if details["category"] not in VALID_CATEGORIES:
            raise ValueError("Invalid category in audit event.")

        if not isinstance(details["reason"], str) or not details["reason"].strip():
            raise ValueError("Invalid reason in audit event.")

        if details["confidence"] not in VALID_CONFIDENCE_LEVELS:
            raise ValueError("Invalid confidence in audit event.")

        if details["status"] not in VALID_STATUSES:
            raise ValueError("Invalid status in audit event.")

        if details["status"] == "approved" and details["confidence"] != "high":
            raise ValueError("Approved audit events require high confidence.")

    elif event_type == "status_changed":
        required = {"old_status", "new_status"}

        if not required.issubset(details):
            raise ValueError("Invalid status_changed event details.")

        if (
            details["old_status"] not in VALID_STATUSES
            or details["new_status"] not in VALID_STATUSES
        ):
            raise ValueError("Invalid status in audit event.")

    elif event_type == "evidence_added":
        required = {"url", "observation", "checked_at"}

        if not required.issubset(details):
            raise ValueError("Invalid evidence_added event details.")

        url = details["url"]

        if not isinstance(url, str):
            raise ValueError("Evidence URL must be a string.")

        parsed_url = urlsplit(url)

        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise ValueError("Invalid evidence URL in audit event.")

        if not isinstance(details["observation"], str) or not details["observation"].strip():
            raise ValueError("Invalid evidence observation.")

        try:
            date.fromisoformat(details["checked_at"])
        except (TypeError, ValueError) as error:
            raise ValueError("Invalid evidence checked_at date.") from error

    elif event_type == "assessment_updated":
        required = {"old_assessment", "new_assessment"}

        if not required.issubset(details):
            raise ValueError("Invalid assessment_updated event details.")

        for assessment in (
            details["old_assessment"],
            details["new_assessment"],
        ):
            if not isinstance(assessment, dict):
                raise ValueError("Assessment must be a JSON object.")

            if not {"category", "reason", "confidence"}.issubset(assessment):
                raise ValueError("Assessment is missing required fields.")

            if assessment["category"] not in VALID_CATEGORIES:
                raise ValueError("Invalid assessment category.")

            if not isinstance(assessment["reason"], str) or not assessment["reason"].strip():
                raise ValueError("Invalid assessment reason.")

            if assessment["confidence"] not in VALID_CONFIDENCE_LEVELS:
                raise ValueError("Invalid assessment confidence.")


def load_audit_log() -> dict:
    try:
        with open(AUDIT_FILE, "r", encoding="utf-8") as file:
            audit_log = json.load(file)

    except FileNotFoundError:
        return {
            "schema_version": 1,
            "events": [],
        }

    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid JSON in audit log: {error}"
        ) from error

    if not isinstance(audit_log, dict):
        raise ValueError("Audit log must be a JSON object.")

    if audit_log.get("schema_version") != 1:
        raise ValueError("Unsupported audit log schema version.")

    if not isinstance(audit_log.get("events"), list):
        raise ValueError("Audit log 'events' must be a list.")

    for index, event in enumerate(audit_log["events"]):
        try:
            validate_audit_event(event)
        except ValueError as error:
            raise ValueError(
                f"Invalid audit event at index {index}: {error}"
            ) from error

    return audit_log

def save_audit_log(audit_log: dict) -> None:
    temp_path = None
    audit_directory = os.path.dirname(AUDIT_FILE) or "."

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=audit_directory,
            delete=False,
        ) as file:
            temp_path = file.name

            json.dump(audit_log, file, indent=4)
            file.write("\n")

            file.flush()
            os.fsync(file.fileno())

        os.replace(temp_path, AUDIT_FILE)
        temp_path = None

    finally:
        if temp_path is not None and os.path.exists(temp_path):
            os.unlink(temp_path)


def record_audit_event(
    domain: str,
    event_type: str,
    details: dict,
) -> None:
    audit_log = load_audit_log()

    event = {
        "domain": domain,
        "event_type": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "details": details,
    }

    audit_log["events"].append(event)
    save_audit_log(audit_log)


def get_domain_history(domain: str) -> list[dict]:
    audit_log = load_audit_log()

    return [
        event
        for event in audit_log["events"]
        if event["domain"] == domain
    ]


def validate_domain_record(record: dict) -> None:
    if not isinstance(record, dict):
        raise ValueError("Domain record must be an object.")

    required_fields = {
        "domain",
        "category",
        "reason",
        "confidence",
        "status",
        "evidence",
        "date_added",
        "last_reviewed",
    }

    missing_fields = required_fields - record.keys()

    if missing_fields:
        raise ValueError(
            f"Missing required fields: {', '.join(sorted(missing_fields))}"
        )

    domain = record["domain"]

    if not isinstance(domain, str) or not is_valid_domain(
        domain, allow_wildcard=False
    ):
        raise ValueError(f"Invalid domain: {domain}")

    if domain != domain.strip().lower():
        raise ValueError("Domain must be lowercase and contain no surrounding whitespace.")

    if record["category"] not in VALID_CATEGORIES:
        raise ValueError("Invalid domain category.")

    if not isinstance(record["reason"], str) or not record["reason"].strip():
        raise ValueError("Domain reason cannot be empty.")

    if record["confidence"] not in VALID_CONFIDENCE_LEVELS:
        raise ValueError("Invalid confidence level.")

    if record["status"] not in VALID_STATUSES:
        raise ValueError("Invalid domain status.")

    if record["status"] == "approved" and record["confidence"] != "high":
        raise ValueError("Only high-confidence domains can be approved.")

    evidence = record["evidence"]

    if not isinstance(evidence, list) or not evidence:
        raise ValueError("At least one evidence record is required.")

    for item in evidence:
        if not isinstance(item, dict):
            raise ValueError("Evidence entries must be objects.")

        for field in ("url", "observation", "checked_at"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"Evidence field '{field}' is required.")

        parsed_url = urlsplit(item["url"])

        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise ValueError("Evidence URL must be a valid HTTP or HTTPS URL.")

        try:
            date.fromisoformat(item["checked_at"])
        except ValueError as error:
            raise ValueError("Evidence checked_at must use YYYY-MM-DD format.") from error

    for field in ("date_added", "last_reviewed"):
        try:
            date.fromisoformat(record[field])
        except (ValueError, TypeError) as error:
            raise ValueError(f"{field} must use YYYY-MM-DD format.") from error

def get_approved_domains() -> list[str]:
    registry = load_registry()

    return [
        record["domain"]
        for record in registry["domains"]
        if record["status"] == "approved"
    ]

def load_registry() -> dict:
    try:
        with open(REGISTRY_FILE, "r", encoding="utf-8") as file:
            registry = json.load(file)

    except FileNotFoundError:
        raise FileNotFoundError(
            f"Domain registry not found: {REGISTRY_FILE}"
        )

    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid JSON in domain registry: {error}"
        ) from error

    if not isinstance(registry, dict):
        raise ValueError("Registry must be a JSON object.")

    if registry.get("schema_version") != 1:
        raise ValueError("Unsupported registry schema version.")

    if not isinstance(registry.get("domains"), list):
        raise ValueError("Registry 'domains' must be a list.")

    seen_domains = set()

    for record in registry["domains"]:
        validate_domain_record(record)

        domain = record["domain"]

        if domain in seen_domains:
            raise ValueError(f"Duplicate domain in registry: {domain}")

        seen_domains.add(domain)

    return registry


def add_domain_record(record: dict) -> None:
    validate_domain_record(record)

    registry = load_registry()

    domain = record["domain"]

    if any(
        existing["domain"] == domain
        for existing in registry["domains"]
    ):
        raise ValueError(f"Domain already exists in registry: {domain}")

    original_registry = copy.deepcopy(registry)

    registry["domains"].append(record)

    save_registry(registry)

    try:
        record_audit_event(
            domain,
            "candidate_added",
            {
                "category": record["category"],
                "reason": record["reason"],
                "confidence": record["confidence"],
                "status": record["status"],
            },
        )

    except Exception:
        save_registry(original_registry)
        raise


def update_domain_status(domain: str, status: str) -> None:
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid domain status: {status}")

    registry = load_registry()

    for record in registry["domains"]:
        if record["domain"] == domain:
            if status == "approved" and record["confidence"] != "high":
                raise ValueError(
                    "Only high-confidence domains can be approved."
                )

            old_status = record["status"]

            if old_status == status:
                return

            original_registry = copy.deepcopy(registry)

            record["status"] = status
            record["last_reviewed"] = date.today().isoformat()

            validate_domain_record(record)
            save_registry(registry)

            try:
                record_audit_event(
                    domain,
                    "status_changed",
                    {
                        "old_status": old_status,
                        "new_status": status,
                    },
                )

            except Exception:
                save_registry(original_registry)
                raise

            return

    raise ValueError(f"Domain not found in registry: {domain}")


def add_domain_evidence(
    domain: str,
    url: str,
    observation: str,
) -> None:
    registry = load_registry()

    for record in registry["domains"]:
        if record["domain"] == domain:
            evidence_record = {
                "url": url,
                "observation": observation,
                "checked_at": date.today().isoformat(),
            }

            original_registry = copy.deepcopy(registry)

            record["evidence"].append(evidence_record)
            record["last_reviewed"] = date.today().isoformat()

            validate_domain_record(record)
            save_registry(registry)

            try:
                record_audit_event(
                    domain,
                    "evidence_added",
                    {
                        "url": url,
                        "observation": observation,
                        "checked_at": evidence_record["checked_at"],
                    },
                )

            except Exception:
                save_registry(original_registry)
                raise

            return

    raise ValueError(f"Domain not found in registry: {domain}")


def update_domain_assessment(
    domain: str,
    category: str,
    reason: str,
    confidence: str,
) -> None:
    registry = load_registry()

    for record in registry["domains"]:
        if record["domain"] == domain:
            old_assessment = {
                "category": record["category"],
                "reason": record["reason"],
                "confidence": record["confidence"],
            }

            original_registry = copy.deepcopy(registry)

            record["category"] = category
            record["reason"] = reason
            record["confidence"] = confidence
            record["last_reviewed"] = date.today().isoformat()

            validate_domain_record(record)
            save_registry(registry)

            new_assessment = {
                "category": category,
                "reason": reason,
                "confidence": confidence,
            }

            try:
                record_audit_event(
                    domain,
                    "assessment_updated",
                    {
                        "old_assessment": old_assessment,
                        "new_assessment": new_assessment,
                    },
                )

            except Exception:
                save_registry(original_registry)
                raise

            return

    raise ValueError(f"Domain not found in registry: {domain}")

def get_domains_by_status(status: str | None = None) -> list[dict]:
    registry = load_registry()

    if status is not None and status not in VALID_STATUSES:
        raise ValueError(f"Invalid domain status: {status}")

    if status is None:
        return registry["domains"]

    return [
        record
        for record in registry["domains"]
        if record["status"] == status
    ]

def get_registry_summary() -> dict[str, int]:
    registry = load_registry()

    summary = {
        status: 0
        for status in VALID_STATUSES
    }

    for record in registry["domains"]:
        summary[record["status"]] += 1

    summary["total"] = len(registry["domains"])

    return summary

def get_domain_report(domain: str) -> dict:
    registry = load_registry()

    for record in registry["domains"]:
        if record["domain"] == domain:
            return record

    raise ValueError(f"Domain not found in registry: {domain}")

def save_registry(registry: dict) -> None:
    temp_path = None
    registry_directory = os.path.dirname(REGISTRY_FILE) or "."

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=registry_directory,
            delete=False,
        ) as file:
            temp_path = file.name

            json.dump(registry, file, indent=4)
            file.write("\n")

            file.flush()
            os.fsync(file.fileno())

        os.replace(temp_path, REGISTRY_FILE)
        temp_path = None

    finally:
        if temp_path is not None and os.path.exists(temp_path):
            os.unlink(temp_path)