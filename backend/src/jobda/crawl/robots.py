def normalize_robots(text: str) -> str:
    """Keep rules attached to agents when a server emits an extra CR on every line.

    User-agent after directives still starts a new group in urllib.robotparser.
    Removing empty lines conservatively joins any group with no directives.
    """
    return "\n".join(line for line in text.splitlines() if line.strip())
