#!/usr/bin/env python3
"""Validate an Engramory store (Windows variant with reparse-point checks).

Usage:
  engramory_doctor.py <MEMORY_ROOT>
  engramory_doctor.py <MEMORY_ROOT> --no-schema
  engramory_doctor.py <MEMORY_ROOT> --health

The no-schema mode checks capacity, containment, pointers, duplicate slugs, and
orphans without reading note bodies. Strict mode also validates frontmatter and
the Why/How labels.
"""

import datetime
import os
from pathlib import Path
import re
import stat
import sys


VALID_TYPES = {"user", "feedback", "project", "reference"}
EXCLUDED = {"archive", "templates"}
POINTER_RE = re.compile(
    r"\]\(\s*<?([^)\s>#?\x00-\x1f]+?\.md)(?=[)>\s#?]|$)", re.IGNORECASE
)
REMOTE_RE = re.compile(
    r"^(?:(?:https?|ftps?|ssh|git\+[a-z]+)://|mailto:)", re.IGNORECASE
)
WHY_RE = re.compile(r"^[ \t#>*-]*(?:\*\*)?\s*Why\s*(?:\*\*)?\s*[:：]", re.I | re.M)
HOW_RE = re.compile(
    r"^[ \t#>*-]*(?:\*\*)?\s*How\s+to\s+apply\s*(?:\*\*)?\s*[:：]",
    re.I | re.M,
)
MAX_NOTE_BYTES = 4 * 1024 * 1024
REPARSE_FLAG = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)


def _configure_utf8_stdio():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def is_link_or_reparse(path):
    try:
        info = Path(path).lstat()
    except OSError:
        return True
    if stat.S_ISLNK(info.st_mode):
        return True
    return bool(getattr(info, "st_file_attributes", 0) & REPARSE_FLAG)


def env_positive_int(name, default):
    try:
        value = int(os.environ.get(name, str(default)).strip())
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def contained(path, root):
    try:
        target = Path(path)
        if is_link_or_reparse(target):
            return False
        current = target.parent
        while current != root and current != current.parent:
            if is_link_or_reparse(current):
                return False
            current = current.parent
        target.resolve(strict=True).relative_to(root)
        return True
    except (OSError, RuntimeError, ValueError):
        return False


def line_count(text):
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def valid_date(value):
    try:
        datetime.date.fromisoformat(value)
        return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value))
    except ValueError:
        return False


def parse_frontmatter(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return None, text
    fields = {}
    for raw in lines[1:end]:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            fields.setdefault("__malformed__", []).append(line[:80])
            continue
        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        if key in fields:
            fields.setdefault("__duplicate__", []).append(key)
        fields[key] = value
    return fields, "\n".join(lines[end + 1 :])


def walk_notes(root, issues):
    notes = {}
    folded = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current_dir = Path(dirpath)
        if current_dir != root and is_link_or_reparse(current_dir):
            issues.append(f"directory is a link or reparse point and was skipped: {current_dir}")
            dirnames[:] = []
            continue
        safe_dirs = []
        for dname in dirnames:
            sub = current_dir / dname
            if is_link_or_reparse(sub):
                issues.append(f"subdirectory is a link or reparse point and was skipped: {sub}")
                continue
            safe_dirs.append(dname)
        dirnames[:] = safe_dirs
        relative = current_dir.resolve().relative_to(root)
        if relative.parts and relative.parts[0].lower() in EXCLUDED:
            dirnames[:] = []
            continue
        for filename in filenames:
            if not filename.lower().endswith(".md") or filename.lower() == "memory.md":
                continue
            path = current_dir / filename
            if not contained(path, root) or not path.is_file():
                issues.append(f"note escapes store and was not read: {path}")
                continue
            key = filename.lower()
            if key in folded and folded[key] != filename:
                issues.append(
                    f"duplicate slug up to case: {folded[key]} and {filename}"
                )
            folded[key] = filename
            if filename in notes:
                issues.append(f"duplicate slug in multiple directories: {filename}")
            notes[filename] = path
    return notes


def check_schema(name, path, issues):
    try:
        if path.stat().st_size > MAX_NOTE_BYTES:
            issues.append(f"{name}: note is larger than 4 MiB")
            return
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as exc:
        issues.append(f"{name}: cannot read note: {exc}")
        return
    fields, body = parse_frontmatter(text)
    if fields is None:
        issues.append(f"{name}: missing or unclosed frontmatter")
        return
    validate_fields(name, fields, body, issues)
    return fields


def validate_fields(name, fields, body, issues):
    if fields.get("name") != Path(name).stem:
        issues.append(f"{name}: filename mismatch")
    if fields.get("status", "active") not in {"active", "stale", "archived"}:
        issues.append(f"{name}: invalid status")
    if "verified_at" in fields and not valid_date(fields["verified_at"]):
        issues.append(f"{name}: invalid verification date")
    if "superseded_by" in fields and not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", fields["superseded_by"]):
        issues.append(f"{name}: invalid replacement")
    if fields.get("created", "") > fields.get("updated", "9999-12-31"):
        issues.append(f"{name}: updated before created")
    if "verified_at" in fields and fields["verified_at"] < fields.get("created", ""):
        issues.append(f"{name}: verification before created")
    if fields.get("superseded_by") and fields.get("status") != "stale":
        issues.append(f"{name}: replacement requires stale status")
    if fields.get("__malformed__"):
        issues.append(f"{name}: malformed frontmatter line")
    if fields.get("__duplicate__"):
        issues.append(f"{name}: duplicate frontmatter key")
    for key in ("name", "description", "type", "created", "updated"):
        if not fields.get(key):
            issues.append(f"{name}: missing {key}")
    note_type = fields.get("type")
    if note_type and note_type not in VALID_TYPES:
        issues.append(f"{name}: invalid type")
    for key in ("created", "updated"):
        value = fields.get(key)
        if value and not valid_date(value):
            issues.append(f"{name}: invalid {key} date")
    if note_type in {"feedback", "project"}:
        if not WHY_RE.search(body):
            issues.append(f"{name}: missing Why: line")
        if not HOW_RE.search(body):
            issues.append(f"{name}: missing How to apply: line")


def graph_issues(records):
    issues = []
    for start, fields in records.items():
        if fields.get("status") == "archived":
            issues.append(f"{start}: archived but indexed")
        seen = set()
        node = start
        while node in records and records[node].get("superseded_by"):
            if node in seen:
                issues.append(f"{start}: replacement cycle")
                break
            seen.add(node)
            node = records[node]["superseded_by"]
        else:
            if node not in records:
                issues.append(f"{start}: missing replacement")
            elif seen and records[node].get("status", "active") != "active":
                issues.append(f"{start}: replacement is not active")
    return issues


def main(argv):
    _configure_utf8_stdio()
    if "-h" in argv or "--help" in argv:
        print((__doc__ or "").strip())
        return 0
    if any(a.startswith("-") and a not in ("--no-schema", "--health") for a in argv[1:]):
        return 64
    positional = [item for item in argv[1:] if not item.startswith("-")]
    if len(positional) != 1:
        print("usage: engramory_doctor.py <MEMORY_ROOT> [--no-schema]")
        return 64
    health = "--health" in argv
    if health and "--no-schema" in argv:
        return 64
    strict = "--no-schema" not in argv
    try:
        raw_root = Path(positional[0]).expanduser()
        if is_link_or_reparse(raw_root):
            print(f"engramory-doctor: refusing symlink or reparse-point root: {raw_root}")
            return 1
        root = raw_root.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        print(f"engramory-doctor: invalid memory root: {exc}")
        return 1
    if not root.is_dir():
        print(f"engramory-doctor: not a directory: {root}")
        return 1

    index = root / "MEMORY.md"
    if is_link_or_reparse(index) or not index.is_file() or not contained(index, root):
        print(f"engramory-doctor: missing, symlinked, or escaping index: {index}")
        return 1

    issues = []
    hard_lines = env_positive_int("ENGRAMORY_HARD", 200)
    hard_bytes = env_positive_int("ENGRAMORY_HARD_BYTES", 25 * 1024)
    try:
        index_size = index.stat().st_size
        if index_size > max(1024 * 1024, hard_bytes * 8):
            print("ISSUE: index is too large to parse safely")
            return 1
        raw = index.read_bytes()
    except OSError as exc:
        print(f"engramory-doctor: cannot read index: {exc}")
        return 1
    index_text = raw.decode("utf-8-sig", "replace")
    lines = line_count(index_text)
    if lines > hard_lines or len(raw) > hard_bytes:
        issues.append(
            f"index over budget: {lines} lines / {len(raw)} bytes "
            f"(budget {hard_lines} / {hard_bytes})"
        )

    notes = walk_notes(root, issues)
    indexed = set()
    for target in POINTER_RE.findall(index_text):
        if REMOTE_RE.match(target):
            continue
        if "://" in target:
            issues.append(f"non-remote URL scheme in pointer: {target}")
            continue
        if Path(target).is_absolute() or ".." in Path(target).parts or target.startswith(("/", "\\")):
            issues.append(f"pointer escapes store: {target}")
            continue
        candidate = root / target
        if not contained(candidate, root):
            issues.append(f"missing or escaping pointer: {target}")
            continue
        resolved = candidate.resolve()
        if not resolved.is_file():
            issues.append("index pointer is not a file")
            continue
        if resolved.parts[len(root.parts)].lower() in EXCLUDED:
            continue
        key = resolved.name
        if key not in notes:
            match = next(
                (name for name in notes if name.lower() == key.lower()), None
            )
            key = match or key
        if key not in notes:
            issues.append(f"index points outside active note graph: {target}")
        else:
            if key in indexed:
                issues.append(f"{key}: duplicate pointer")
            indexed.add(key)

    records = {}

    for name, path in sorted(notes.items()):
        if name not in indexed:
            issues.append(f"orphan note not indexed: {name}")
        if strict:
            fields = check_schema(name, path, issues)
            if fields and name in indexed:
                records[path.stem] = fields
                stamp = fields.get("verified_at") or fields.get("updated")
                if health and (fields.get("status") == "stale" or
                               (stamp and valid_date(stamp) and
                                (datetime.date.today()-datetime.date.fromisoformat(stamp)).days >= 90)):
                    print(f"REVIEW: {name}")
    if strict:
        issues.extend(graph_issues(records))

    for issue in issues:
        print(f"ISSUE: {issue}")
    if health:
        print(f'Health: {len(indexed)} indexed / {len(notes)} notes / {len(issues)} issues')
    if issues:
        print(f"engramory-doctor: {len(issues)} issue(s)")
        return 1
    suffix = "strict schema checked" if strict else "schema checks skipped"
    print(
        f"engramory-doctor: clean — {lines} index lines / {len(raw)} bytes, "
        f"{len(notes)} note(s), {suffix}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
