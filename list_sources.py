from datetime import datetime, timezone
from urllib.request import urlopen
from urllib.error import URLError
import os
import tempfile

from processing.parsers import extract_host
from processing.filters import load_allowed_hosts, is_allowed_host
from processing.deduplication import deduplicate_rules, sort_rules
from processing.validators import is_valid_domain
from processing.registry import get_approved_domains

def fetch_source_lines(
    sources: list[str],
) -> tuple[list[tuple[str, str]], set[str]]:
    all_lines: list[tuple[str, str]] = []
    failed_sources: set[str] = set()

    for source in sources:
        if source.startswith(("http://", "https://")):
            try:
                with urlopen(source, timeout=15) as response:
                    text = response.read().decode("utf-8")

                    for line in text.splitlines():
                        all_lines.append((source, line))

            except (URLError, TimeoutError, OSError, UnicodeDecodeError):
                print(f"Could not fetch remote source: {source}")
                failed_sources.add(source)

        else:
            try:
                with open(source, "r", encoding="utf-8") as file:
                    for line in file:
                        all_lines.append((source, line))

            except (OSError, UnicodeDecodeError) as error:
                print(f"Could not read local source {source}: {error}")
                failed_sources.add(source)

    return all_lines, failed_sources

# Generating blocklist metadata
def generate_header_lines(now: datetime, rule_count: int) -> list[str]:
    last_modified = now.strftime("%d %b %Y %H:%M UTC")
    version = now.strftime("%Y.%m%d.%H%M.%S")

    return [
        "[Adblock Plus]",
        "! Title: Tux-Terminal-DeSlop-Blocklist",
        "! Description: Independently researched and manually approved AI slop and AI bloat domain blocklist.",
        "! Expires: 6 hours",
        f"! Last modified: {last_modified}",
        f"! Version: {version}",
        "! Syntax: AdBlock",
        f"! Number of entries: {rule_count}",
        "!",
    ]

# Writing the generated blocklist
def write_blocklist(
    header_lines: list[str],
    sorted_final_lines: list[str],
    rule_count: int,
) -> None:
    if rule_count <= 0:
        print("0 rules generated.")
        return

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=".",
            delete=False,
        ) as file:
            temp_path = file.name

            for line in header_lines:
                file.write(f"{line}\n")

            for rule in sorted_final_lines:
                file.write(f"{rule}\n")

            file.flush()
            os.fsync(file.fileno())

        os.replace(temp_path, "blocklist.txt")
        temp_path = None

    finally:
        if temp_path is not None and os.path.exists(temp_path):
            os.unlink(temp_path)

# main() performs actions but isn't expected to return a value
def main() -> None:
    now = datetime.now(timezone.utc)

    allowed_hosts = load_allowed_hosts()
    approved_domains = get_approved_domains()

    debug_lines = []

    if not approved_domains:
        print("No approved domains found. Blocklist generation aborted.")
        return

    debug_lines.append("! === Approved domain registry ===")

    for host in approved_domains:
        if is_allowed_host(host, allowed_hosts):
            continue

        debug_lines.append(f"||{host}^")

    final_lines = deduplicate_rules(debug_lines)

    rule_count = sum(
        1 for line in final_lines
        if not line.startswith("! === ")
    )

    sorted_final_lines = sort_rules(final_lines)

    header_lines = generate_header_lines(now, rule_count)

    write_blocklist(header_lines, sorted_final_lines, rule_count)

    print(f"Generated {rule_count} approved domain rules.")

if __name__ == "__main__":
    main()