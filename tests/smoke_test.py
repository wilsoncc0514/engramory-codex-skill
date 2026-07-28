#!/usr/bin/env python3
"""Cross-platform smoke test for one packaged Engramory Skill variant."""

from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run(
        [sys.executable, *map(str, args)],
        check=True,
        capture_output=True,
        text=True,
    )


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in {"macos", "windows"}:
        raise SystemExit("usage: smoke_test.py <macos|windows>")

    variant = sys.argv[1]
    skill = ROOT / variant / "engramory"
    check = skill / "scripts" / "engramory_check.py"
    doctor = skill / "scripts" / "engramory_doctor.py"
    skill_text = (skill / "SKILL.md").read_text(encoding="utf-8")

    assert check.is_file()
    assert doctor.is_file()
    assert (skill / "agents" / "openai.yaml").is_file()
    assert (skill / "references" / "protocol.md").is_file()
    assert (skill / "references" / "security.md").is_file()

    if variant == "macos":
        assert "python3 <skill-root>/scripts/engramory_check.py" in skill_text
    else:
        assert r'py -3 "<skill-root>\scripts\engramory_check.py"' in skill_text
        assert "python3 <skill-root>" not in skill_text

    with tempfile.TemporaryDirectory() as temp:
        store = Path(temp) / ".engramory-memory"
        store.mkdir()
        (store / "MEMORY.md").write_text(
            "# Memory Index\n\n"
            "## project\n"
            "- [Release policy](release-policy.md) — durable release constraint\n",
            encoding="utf-8",
        )
        (store / "release-policy.md").write_text(
            "---\n"
            "name: release-policy\n"
            "description: Durable release constraint\n"
            "type: project\n"
            "created: 2026-07-28\n"
            "updated: 2026-07-28\n"
            "---\n\n"
            "**Why:** Prevent incomplete releases.\n"
            "**How to apply:** Run the complete test suite before publishing.\n",
            encoding="utf-8",
        )

        checked = run(check, store / "MEMORY.md")
        diagnosed = run(doctor, store)
        assert checked.stdout.startswith("OK:")
        assert "engramory-doctor: clean" in diagnosed.stdout

    print(f"{variant}: smoke test passed")


if __name__ == "__main__":
    main()
