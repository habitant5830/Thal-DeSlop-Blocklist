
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

        # Match base domain and all its subdomains.
        if allowed_host.startswith("*."):
            base_host = allowed_host[2:]

            if host == base_host or host.endswith("." + base_host):
                return True

        # Match a domain with any suffix.
        elif allowed_host.endswith(".*"):
            base_host = allowed_host[:-2]

            if host.startswith(base_host + "."):
                return True

    return False