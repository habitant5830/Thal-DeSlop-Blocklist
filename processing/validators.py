
import ipaddress
import re


def is_valid_domain(
    host: str,
    allow_wildcard: bool = True,
) -> bool:
    if not isinstance(host, str):
        return False

    host = host.strip().lower()

    if not host:
        return False

    # Support existing wildcard blocklist entries.
    if host.startswith("*."):
        if not allow_wildcard:
            return False
        host = host[2:]

    # Reject other wildcard patterns.
    if "*" in host:
        return False

    # Reject IP addresses.
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass

    # Hostnames must contain at least two labels.
    if len(host) > 253 or "." not in host:
        return False

    labels = host.split(".")

    for label in labels:
        if not label or len(label) > 63:
            return False

        if not re.fullmatch(
            r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?",
            label,
        ):
            return False

    return True
