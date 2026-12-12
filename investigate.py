
import argparse
import json
from datetime import date

from processing.registry import (
    VALID_CATEGORIES,
    VALID_CONFIDENCE_LEVELS,
    VALID_STATUSES,
    add_domain_record,
    add_domain_evidence,
    update_domain_assessment,
    update_domain_status,
    get_domains_by_status,
    get_domain_report,
    get_registry_summary,
    get_domain_history,
)

def show_summary() -> None:
    summary = get_registry_summary()

    print("\n=== Domain Registry Summary ===\n")

    print(f"Discovered: {summary['discovered']}")
    print(f"Under review: {summary['review']}")
    print(f"Approved: {summary['approved']}")
    print(f"Rejected: {summary['rejected']}")

    print("-" * 30)
    print(f"Total candidates: {summary['total']}")

def add_candidate() -> None:
    print("\n=== Register Domain Candidate ===")

    domain = input("Domain: ").strip()
    category = input("Category: ").strip()
    reason = input("Reason for investigation: ").strip()
    confidence = input("Confidence (high/medium/low): ").strip()

    evidence_url = input("Evidence URL: ").strip()
    observation = input("Evidence observation: ").strip()

    today = date.today().isoformat()

    record = {
        "domain": domain,
        "category": category,
        "reason": reason,
        "confidence": confidence,
        "status": "discovered",
        "evidence": [
            {
                "url": evidence_url,
                "observation": observation,
                "checked_at": today,
            }
        ],
        "date_added": today,
        "last_reviewed": today,
    }

    add_domain_record(record)

    print(f"\nCandidate registered: {domain}")
    print("Status: discovered")


def collect_evidence(domain: str) -> None:
    print(f"\n=== Add Evidence: {domain} ===")

    url = input("Evidence URL: ").strip()
    observation = input("Observation: ").strip()

    add_domain_evidence(domain, url, observation)

    print(f"\nEvidence added to {domain}.")


def assess_candidate(domain: str) -> None:
    print(f"\n=== Update Assessment: {domain} ===")

    print("\nAvailable categories:")
    for category in sorted(VALID_CATEGORIES):
        print(f"  - {category}")

    category = input("\nCategory: ").strip()
    reason = input("Investigation reason: ").strip()

    print("\nConfidence levels: high, medium, low")
    confidence = input("Confidence: ").strip()

    update_domain_assessment(
        domain,
        category,
        reason,
        confidence,
    )

    print(f"\nAssessment updated: {domain}")


def change_status(domain: str, status: str) -> None:
    update_domain_status(domain, status)

    print(f"\nDomain: {domain}")
    print(f"New status: {status}")


def list_candidates(status: str | None) -> None:
    domains = get_domains_by_status(status)

    heading = status if status else "all candidates"

    print(f"\n=== Domain Registry: {heading} ===")

    if not domains:
        print("No matching domains found.")
        return

    for record in domains:
        print(
            f"{record['domain']} | "
            f"{record['category']} | "
            f"{record['confidence']} | "
            f"{record['status']}"
        )

    print(f"\nTotal: {len(domains)}")

def show_report(domain: str) -> None:
    report = get_domain_report(domain)

    separator = "=" * 60

    print(f"\n{separator}")
    print("                 DOMAIN INVESTIGATION REPORT")
    print(separator)

    print(f"\nDomain:        {report['domain']}")
    print(f"Category:      {report['category']}")
    print(f"Confidence:    {report['confidence'].upper()}")
    print(f"Status:        {report['status'].upper()}")

    print("\n--- Assessment ---")
    print(f"Reason:        {report['reason']}")

    print("\n--- Review History ---")
    print(f"Date added:    {report['date_added']}")
    print(f"Last reviewed: {report['last_reviewed']}")

    print("\n--- Investigation Evidence ---")

    evidence = report.get("evidence", [])

    if not evidence:
        print("No evidence recorded.")
    else:
        for index, item in enumerate(evidence, start=1):
            print(f"\nEvidence #{index}")
            print(f"URL:         {item['url']}")
            print(f"Observation: {item['observation']}")
            print(f"Checked:     {item['checked_at']}")

    print(f"\n{separator}")

def show_history(domain: str) -> None:
    history = get_domain_history(domain)

    if not history:
        print(f"No investigation history found for: {domain}")
        return

    print(f"\nInvestigation history: {domain}")
    print("=" * 60)

    for event in history:
        timestamp = event["timestamp"]
        event_type = event["event_type"]
        details = event["details"]

        print(f"\nTimestamp: {timestamp}")
        print(f"Event: {event_type.replace('_', ' ').title()}")

        if event_type == "candidate_added":
            print(f"Category: {details['category']}")
            print(f"Reason: {details['reason']}")
            print(f"Confidence: {details['confidence']}")
            print(f"Status: {details['status']}")

        elif event_type == "status_changed":
            print(f"Previous status: {details['old_status']}")
            print(f"New status: {details['new_status']}")

        elif event_type == "evidence_added":
            print(f"URL: {details['url']}")
            print(f"Observation: {details['observation']}")

        elif event_type == "assessment_updated":
            old = details["old_assessment"]
            new = details["new_assessment"]

            print("\nPrevious assessment:")
            print(f"  Category: {old['category']}")
            print(f"  Reason: {old['reason']}")
            print(f"  Confidence: {old['confidence']}")

            print("\nNew assessment:")
            print(f"  Category: {new['category']}")
            print(f"  Reason: {new['reason']}")
            print(f"  Confidence: {new['confidence']}")

        print("-" * 60)

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage the AI slop and AI bloat domain investigation registry."
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    commands.add_parser(
        "summary",
        help="Show domain investigation statistics.",
    )

    commands.add_parser(
        "add",
        help="Register a new domain candidate.",
    )

    evidence_parser = commands.add_parser(
        "evidence",
        help="Add investigation evidence.",
    )
    evidence_parser.add_argument("domain")

    assess_parser = commands.add_parser(
        "assess",
        help="Update a domain's investigation assessment.",
    )
    assess_parser.add_argument("domain")

    status_parser = commands.add_parser(
        "status",
        help="Change a domain's lifecycle status.",
    )
    status_parser.add_argument("domain")
    status_parser.add_argument(
        "status",
        choices=sorted(VALID_STATUSES),
    )

    list_parser = commands.add_parser(
        "list",
        help="List registered domain candidates.",
    )
    list_parser.add_argument(
        "--status",
        choices=sorted(VALID_STATUSES),
    )

    report_parser = commands.add_parser(
        "report",
        help="Display a domain's complete investigation report.",
    )
    report_parser.add_argument("domain")

    history_parser = commands.add_parser(
        "history",
        help="Show investigation history for a domain",
    )

    history_parser.add_argument(
        "domain",
        help="Domain to inspect",
    )

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    try:
        if args.command == "add":
            add_candidate()

        elif args.command == "evidence":
            collect_evidence(args.domain)

        elif args.command == "assess":
            assess_candidate(args.domain)

        elif args.command == "status":
            change_status(args.domain, args.status)

        elif args.command == "list":
            list_candidates(args.status)

        elif args.command == "report":
            show_report(args.domain)

        elif args.command == "summary":
            show_summary()

        elif args.command == "history":
            show_history(args.domain)

    except (ValueError, FileNotFoundError, OSError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
