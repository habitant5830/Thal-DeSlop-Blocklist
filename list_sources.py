from datetime import datetime, timezone
from urllib.request import urlopen
from urllib.error import URLError
import os
import tempfile
import socket
import time
import json

# Testing a domain still active
def is_dead_domain(
    host: str,
    retries: int = 2,
    delay: float = 0.2
) -> bool:
    for attempt in range(retries):
        try:
            socket.getaddrinfo(host, None)
            return False
        except (socket.gaierror, OSError):
            if attempt < retries - 1:
                time.sleep(delay)
    return True

# Inspecting whitelist
def load_allowed_hosts() -> set[str]:
    allowed_hosts: set[str] = set()
    try:
        with open("whitelist.txt", "r", encoding="utf-8") as f:
            for line in f:
                clean = line.split("#")[0].split("!")[0].strip().lower()
                if clean:
                    clean = clean.removeprefix("www.").strip(".")
                    allowed_hosts.add(clean)
    except FileNotFoundError:
        print("File not found")

    return allowed_hosts

def is_allowed_host(host: str, allowed_hosts: set[str]) -> bool:
    if host in allowed_hosts:
        return True

    for allowed_host in allowed_hosts:
        if allowed_host.startswith("*."):
            base_host = allowed_host[2:]

            if host == base_host or host.endswith("." + base_host):
                return True

    return False

# Loading dead-domain strikes
def load_dead_strikes() -> dict[str, int]:
    try:
        with open("debug/dead_strikes.json", "r", encoding="utf-8") as f:
            strikes = json.load(f)
    except (OSError, json.JSONDecodeError):
        print("Could not read debug/dead_strikes.json")
        return {}

    if not isinstance(strikes, dict):
        print("Invalid dead_strikes.json format")
        return {}

    valid_strikes: dict[str, int] = {}

    for host, count in strikes.items():
        if (
            isinstance(host, str)
            and isinstance(count, int)
            and not isinstance(count, bool)
            and count >= 0
        ):
            valid_strikes[host] = count

    if len(valid_strikes) != len(strikes):
        print("Some invalid strike entries were ignored")

    return valid_strikes

# Loading previously confirmed dead domains
def load_known_dead() -> set[str]:
    known_dead: set[str] = set()

    try:
        with open("debug/dead_domains.txt", "r", encoding="utf-8") as f:
            for line in f:
                domain = line.strip()
                if domain:
                    known_dead.add(domain)
    except FileNotFoundError:
        pass

    return known_dead

# Fetching blocklist sources

def fetch_source_lines(
    sources: list[str],
) -> tuple[list[tuple[str, str]], set[str]]:
    all_lines: list[tuple[str, str]] = []
    failed_sources: set[str] = set()

    for url in sources:
        if url.startswith(("http://", "https://")):
            try:
                with urlopen(url, timeout=15) as resp:
                    text = resp.read().decode("utf-8")
                    for line in text.splitlines():
                        all_lines.append((url, line))
            except (URLError, TimeoutError, OSError, UnicodeDecodeError):
                print("Network connection failed to ", url)
                failed_sources.add(url)
        else:
            try:
                with open(url, "r", encoding="utf-8") as f:
                    for line in f:
                        all_lines.append((url, line))
            except (OSError, UnicodeDecodeError) as error:
                print(f"Could not read file {url}: {error}")

    return all_lines, failed_sources

# Extracting and normalizing hostnames
def extract_host(raw_line: str) -> str | None:
    line = raw_line.strip()
    line = line.split("#")[0].strip()

    if not line:
        return None

    parts = line.split()
    host = parts[-1].lower()
    host = host.removeprefix("||")
    host = host.removeprefix("https://")
    host = host.removeprefix("http://")
    host = host.removeprefix("www.")
    host = host.split("/")[0]
    host = host.split("$")[0]
    host = host.split(":")[0]
    host = host.split("^")[0]
    host = host.strip(".[]()\"'")

    if not host:
        return None

    if host.replace(".", "").isdigit():
        return None

    if len(host.split(".")) < 2:
        return None

    return host

# Checking remote domains and updating failure counts
def should_skip_domain(
    host: str,
    dns_cache: dict[str, bool],
    strikes: dict[str, int],
    counted_hosts: set[str] | None = None,
) -> bool:
    if counted_hosts is None:
        counted_hosts = set()

    if host not in dns_cache:
        dns_cache[host] = is_dead_domain(host)

    if dns_cache[host]:
        if host not in counted_hosts:
            strikes[host] = strikes.get(host, 0) + 1
            counted_hosts.add(host)
    else:
        strikes.pop(host, None)

    return strikes.get(host, 0) >= 10

# Removing duplicate rules while preserving source headers
def deduplicate_rules(debug_lines: list[str]) -> list[str]:
    final_lines: list[str] = []
    seen_rules: set[str] = set()
    pending_header = None

    for entry in debug_lines:
        if entry.startswith("! === "):
            pending_header = entry
        else:
            if entry not in seen_rules:
                seen_rules.add(entry)

                if pending_header is not None:
                    final_lines.append(pending_header)
                    pending_header = None

                final_lines.append(entry)

    return final_lines

# Sorting rules while preserving their source groups
def sort_rules(final_lines: list[str]) -> list[str]:
    current_header = None
    grouped: dict[str, list[str]] = {}
    sorted_final_lines: list[str] = []

    for line in final_lines:
        if line.startswith("! === "):
            current_header = line
            grouped.setdefault(current_header, [])
        elif current_header is not None:
            grouped[current_header].append(line)

    for header, rules in grouped.items():
        rules.sort()

        if sorted_final_lines:
            sorted_final_lines.append("!")

        sorted_final_lines.append(header)
        sorted_final_lines.extend(rules)

    return sorted_final_lines

# Generating blocklist metadata
def generate_header_lines(now: datetime, rule_count: int) -> list[str]:
    last_modified = now.strftime("%d %b %Y %H:%M UTC")
    version = now.strftime("%Y.%m%d.%H%M.%S")

    return [
        "[Adblock Plus]",
        "! Title: Tux-Terminal-DeSlop-Blocklist",
        "! Description: Curated AI domain blocklist merged from remote sources and manual denylist.",
        "! Expires: 6 hours",
        f"! Last modified: {last_modified}",
        f"! Version: {version}",
        "! Syntax: AdBlock",
        f"! Number of entries: {rule_count}",
        "!",
    ]

# Saving newly confirmed dead domains
def save_newly_confirmed(newly_confirmed: list[str]) -> None:
    if not newly_confirmed:
        return

    known_dead = load_known_dead()
    domains_to_save = dict.fromkeys(
        domain for domain in newly_confirmed
        if domain not in known_dead
    )

    if not domains_to_save:
        return

    with open("debug/dead_domains.txt", "a", encoding="utf-8") as f:
        for domain in domains_to_save:
            f.write(f"{domain}\n")

# Saving DNS failure counts
def save_dead_strikes(strikes: dict[str, int]) -> None:
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir="debug",
            delete=False,
        ) as f:
            temp_path = f.name

            json.dump(strikes, f, indent=2, sort_keys=True)

            f.flush()
            os.fsync(f.fileno())

        os.replace(temp_path, "debug/dead_strikes.json")

    finally:
        if temp_path is not None and os.path.exists(temp_path):
            os.unlink(temp_path)

# Writing the generated blocklist
def write_blocklist(
    header_lines: list[str],
    sorted_final_lines: list[str],
    rule_count: int
) -> None:
    if rule_count <= 0:
        print("0 rules generated.")
        return

    with open("blocklist.txt", "w", encoding="utf-8") as f:
        for line in header_lines:
            f.write(f"{line}\n")

        for rule in sorted_final_lines:
            f.write(f"{rule}\n")

# main() performs actions but isn't expected to return a value
def main() -> None:
    now = datetime.now(timezone.utc)

    allowed_hosts = load_allowed_hosts()

    sources = [
        "manual_denylist.txt",
        "https://raw.githubusercontent.com/Stevoisiak/Stevos-AI-Blocklist/refs/heads/main/GenAI-Blocklist-URLs.txt",
        "https://raw.githubusercontent.com/laylavish/uBlockOrigin-HUGE-AI-Blocklist/refs/heads/main/noai_hosts.txt"
    ]

    last_source = None
    debug_lines = []
    seen_remote_hosts = set()
    dns_cache = {}
    counted_hosts = set()
    kept_rules = 0

    strikes = load_dead_strikes()

    all_lines, failed_sources = fetch_source_lines(sources)

    for source_url, raw_line in all_lines:

        host = extract_host(raw_line)

        if host is None:
            continue

        if is_allowed_host(host, allowed_hosts):
            continue

        if source_url.startswith(("http://", "https://")):
            seen_remote_hosts.add(host)

            if should_skip_domain(host, dns_cache, strikes, counted_hosts):
                continue

        # Comparing headers
        if source_url != last_source:
            debug_lines.append(f"! === {source_url} ===")
            last_source = source_url
        kept_rules = kept_rules + 1
        debug_lines.append(f"||{host}^")

    final_lines = deduplicate_rules(debug_lines)

    rule_count = sum(
        1 for line in final_lines
        if not line.startswith("! === ")
    )

    sorted_final_lines = sort_rules(final_lines)

    header_lines = generate_header_lines(now, rule_count)

    known_dead = load_known_dead()

    if not failed_sources:
        stale_hosts = [
            host for host in strikes
            if host not in seen_remote_hosts
        ]

        for host in stale_hosts:
            del strikes[host]

    newly_confirmed = [
        host for host, count in strikes.items()
        if count >= 10 and host not in known_dead
    ]

    save_newly_confirmed(newly_confirmed)
    known_dead.update(newly_confirmed)

    # Print outputs to the terminal
    print("Fetched rules:", kept_rules)
    print("Unique Rules:", rule_count)
    print("Dead domains:", len(known_dead))

    save_dead_strikes(strikes)

    write_blocklist(header_lines, sorted_final_lines, rule_count)

if __name__ == "__main__":
    main()
