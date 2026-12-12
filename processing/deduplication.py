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
