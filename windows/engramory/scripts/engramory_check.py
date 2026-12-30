#!/usr/bin/env python3
"""Check an Engramory MEMORY.md line and byte budget.

Exit codes: 0 OK, 1 WARN, 2 OVER, 64 usage error, 66 unreadable input.
Caps may be overridden with ENGRAMORY_WARN, ENGRAMORY_HARD,
ENGRAMORY_WARN_BYTES, and ENGRAMORY_HARD_BYTES.
"""

import os
import sys


def _configure_utf8_stdio():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def env_positive_int(name, default):
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = int(raw.strip())
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def line_count(text):
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def human_bytes(value):
    if value < 1024:
        return f"{value} B"
    if value < 1024**2:
        return f"{value / 1024:.1f} KiB"
    if value < 1024**3:
        return f"{value / 1024**2:.1f} MiB"
    return f"{value / 1024**3:.1f} GiB"


def crossed(lines, size, line_cap, byte_cap):
    result = []
    if lines > line_cap:
        result.append(f"{lines} lines > {line_cap}")
    if size > byte_cap:
        result.append(f"{human_bytes(size)} > {human_bytes(byte_cap)}")
    return " and ".join(result)


def main(argv):
    _configure_utf8_stdio()
    if len(argv) != 2 or argv[1] in {"-h", "--help"}:
        if len(argv) == 2:
            print((__doc__ or "").strip())
            return 0
        print("usage: engramory_check.py <path-to-MEMORY.md>")
        return 64

    path = argv[1]
    warn_lines = env_positive_int("ENGRAMORY_WARN", 150)
    hard_lines = env_positive_int("ENGRAMORY_HARD", 200)
    warn_bytes = env_positive_int("ENGRAMORY_WARN_BYTES", 20 * 1024)
    hard_bytes = env_positive_int("ENGRAMORY_HARD_BYTES", 25 * 1024)

    try:
        size = os.path.getsize(path)
    except OSError as exc:
        print(f"engramory: cannot read {path}: {exc}")
        return 66

    if size > hard_bytes:
        print(
            f"OVER: index is {human_bytes(size)}; "
            f"{human_bytes(size)} > {human_bytes(hard_bytes)}. "
            "Pointer-ify long lines and compact before adding more."
        )
        return 2

    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        print(f"engramory: cannot read {path}: {exc}")
        return 66

    lines = line_count(raw.decode("utf-8-sig", "replace"))
    summary = f"{lines} lines / {human_bytes(len(raw))}"
    hard = crossed(lines, len(raw), hard_lines, hard_bytes)
    if hard:
        print(f"OVER: index is {summary}; {hard}. Compact before adding more.")
        return 2

    warn = crossed(lines, len(raw), warn_lines, warn_bytes)
    if warn:
        print(f"WARN: index is {summary}; {warn}. Plan a compaction pass.")
        return 1

    print(
        f"OK: index is {summary} "
        f"(budget {hard_lines} lines / {human_bytes(hard_bytes)})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
