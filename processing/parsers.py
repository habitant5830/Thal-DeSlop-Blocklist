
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
