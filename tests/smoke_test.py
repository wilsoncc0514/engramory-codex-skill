#!/usr/bin/env python3
"""Cross-platform comprehensive test suite for one Engramory Skill variant."""

import ast
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def run_script(script, *args, input_text=None, env=None, check=True):
    merged_env = os.environ.copy()
    merged_env["PYTHONIOENCODING"] = "utf-8"
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(script), *map(str, args)],
        input=input_text,
        check=check,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=merged_env,
    )


def make_note(name, note_type="project", created=None, updated=None, status=None,
              verified_at=None, superseded_by=None, body=None):
    today = datetime.date.today().isoformat()
    created = created or today
    updated = updated or today
    lines = [
        "---",
        f"name: {name}",
        f"description: Test note for {name}",
        f"type: {note_type}",
        f"created: {created}",
        f"updated: {updated}",
    ]
    if status:
        lines.append(f"status: {status}")
    if verified_at:
        lines.append(f"verified_at: {verified_at}")
    if superseded_by:
        lines.append(f"superseded_by: {superseded_by}")
    lines.append("---")
    if body is not None:
        lines.append(body)
    elif note_type in {"project", "feedback"}:
        lines.append("**Why:** Keep decisions durable across sessions.")
        lines.append("**How to apply:** Read before modifying related code.")
    else:
        lines.append("Durable reference fact.")
    return "\n".join(lines) + "\n"


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in {"macos", "windows"}:
        raise SystemExit("usage: smoke_test.py <macos|windows>")

    variant = sys.argv[1]
    skill = ROOT / variant / "engramory"
    check = skill / "scripts" / "engramory_check.py"
    doctor = skill / "scripts" / "engramory_doctor.py"
    store_script = skill / "scripts" / "engramory_store.py"
    skill_text = (skill / "SKILL.md").read_text(encoding="utf-8")
    protocol_text = (skill / "references" / "protocol.md").read_text(encoding="utf-8")
    store_text = store_script.read_text(encoding="utf-8")

    # 1. Structure & platform isolation checks
    for rel in (
        "SKILL.md",
        "agents/openai.yaml",
        "references/protocol.md",
        "references/security.md",
        "scripts/engramory_check.py",
        "scripts/engramory_doctor.py",
        "scripts/engramory_store.py",
    ):
        assert (skill / rel).is_file(), f"missing {rel}"

    assert "2.1" in skill_text
    assert "tinqiao-oss/engramory" in skill_text
    if variant == "macos":
        assert "python3 <skill-root>/scripts/engramory_store.py" in skill_text
        assert "python3 <skill-root>/scripts/engramory_doctor.py" in skill_text
    else:
        assert r'py -3 "<skill-root>\scripts\engramory_store.py"' in skill_text
        assert r'py -3 "<skill-root>\scripts\engramory_doctor.py"' in skill_text
        assert "python3 <skill-root>" not in skill_text
        tree = ast.parse(store_text)
        imports = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        } | {
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module
        }
        attrs = {
            node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
        }
        assert "fcntl" not in imports
        assert "O_NOFOLLOW" not in attrs
        assert "O_DIRECTORY" not in attrs
        assert "msvcrt" in imports
        assert "FILE_ATTRIBUTE_REPARSE_POINT" in store_text
        assert "py -3" in protocol_text

    # 2. Functional tests in a path containing Chinese characters and spaces
    with tempfile.TemporaryDirectory() as temp:
        parent = Path(temp).resolve() / "测试 项目"
        parent.mkdir(parents=True)
        store = parent / ".engramory-memory"

        # init
        init_res = run_script(store_script, store, "init")
        assert "initialized" in init_res.stdout
        assert (store / "MEMORY.md").is_file()

        # init refuses non-empty directory
        bad_init = run_script(store_script, store, "init", check=False)
        assert bad_init.returncode != 0

        # revision + put (new note)
        rev1 = run_script(store_script, store, "revision", "release-policy").stdout.strip()
        assert len(rev1) == 64
        payload1 = json.dumps(
            {
                "label": "发布策略 — 发版前必须跑完整测试",
                "note": make_note("release-policy"),
            },
            ensure_ascii=False,
        )
        put1 = run_script(
            store_script, store, "put", "release-policy", "--expect", rev1,
            input_text=payload1,
        )
        assert "put verified: OK" in put1.stdout

        # stale digest conflict detection
        stale_put = run_script(
            store_script, store, "put", "release-policy", "--expect", rev1,
            input_text=payload1, check=False,
        )
        assert stale_put.returncode != 0 and "冲突" in stale_put.stdout

        # secret preflight rejection (assembled dynamically to avoid false scanner hits)
        fake_secret = "sk" + "-" + "TestOnlyDummy" + "1234567890"
        rev_sec = run_script(store_script, store, "revision", "secret-note").stdout.strip()
        sec_payload = json.dumps(
            {
                "label": "Secret test",
                "note": make_note("secret-note", body=f"key={fake_secret}\n"),
            },
            ensure_ascii=False,
        )
        sec_res = run_script(
            store_script, store, "put", "secret-note", "--expect", rev_sec,
            input_text=sec_payload, check=False,
        )
        assert sec_res.returncode != 0 and "敏感" in sec_res.stdout
        assert not (store / "secret-note.md").exists()

        # search (Chinese keyword)
        found = json.loads(run_script(store_script, store, "search", "发布策略").stdout)
        assert found == ["release-policy.md"]

        # engramory_check & doctor
        checked = run_script(check, store / "MEMORY.md")
        assert checked.stdout.startswith("OK:")
        doc_no_schema = run_script(doctor, store, "--no-schema")
        assert "engramory-doctor: clean" in doc_no_schema.stdout
        doc_strict = run_script(doctor, store)
        assert "engramory-doctor: clean" in doc_strict.stdout

        # superseding chain: add replacement, mark old stale + superseded_by, then archive old
        rev_new = run_script(store_script, store, "revision", "release-policy-v2").stdout.strip()
        run_script(
            store_script, store, "put", "release-policy-v2", "--expect", rev_new,
            input_text=json.dumps(
                {"label": "发布策略 v2", "note": make_note("release-policy-v2")},
                ensure_ascii=False,
            ),
        )
        rev_old = run_script(store_script, store, "revision", "release-policy").stdout.strip()
        # reject missing replacement
        bad_sup = run_script(
            store_script, store, "put", "release-policy", "--expect", rev_old,
            input_text=json.dumps(
                {
                    "label": "旧发布策略",
                    "note": make_note(
                        "release-policy", status="stale", superseded_by="does-not-exist"
                    ),
                },
                ensure_ascii=False,
            ),
            check=False,
        )
        assert bad_sup.returncode != 0
        # accept valid stale + superseded_by
        run_script(
            store_script, store, "put", "release-policy", "--expect", rev_old,
            input_text=json.dumps(
                {
                    "label": "旧发布策略",
                    "note": make_note(
                        "release-policy", status="stale", superseded_by="release-policy-v2"
                    ),
                },
                ensure_ascii=False,
            ),
        )
        # health report flags stale note
        health = run_script(doctor, store, "--health")
        assert "REVIEW: release-policy.md" in health.stdout
        assert "Health: 2 indexed / 2 notes / 0 issues" in health.stdout

        # cannot delete replacement before archiving old note
        rev_v2 = run_script(store_script, store, "revision", "release-policy-v2").stdout.strip()
        blocked_del = run_script(
            store_script, store, "delete", "release-policy-v2", "--expect", rev_v2,
            check=False,
        )
        assert blocked_del.returncode != 0

        # archive old note and verify non-overwrite protection
        rev_old2 = run_script(store_script, store, "revision", "release-policy").stdout.strip()
        arch = run_script(
            store_script, store, "archive", "release-policy", "--expect", rev_old2
        )
        assert "archive verified" in arch.stdout
        assert not (store / "release-policy.md").exists()
        assert (store / "archive" / "release-policy.md").is_file()

        # capacity cap enforcement (tightened via env)
        tight_env = {"ENGRAMORY_HARD": "3"}
        rev_over = run_script(store_script, store, "revision", "extra-note").stdout.strip()
        over_res = run_script(
            store_script, store, "put", "extra-note", "--expect", rev_over,
            input_text=json.dumps(
                {"label": "Extra", "note": make_note("extra-note")},
                ensure_ascii=False,
            ),
            env=tight_env, check=False,
        )
        assert over_res.returncode != 0 and "OVER" in over_res.stdout

        # delete allowed even when index is over tightened cap (shrinks index)
        rev_v2_now = run_script(store_script, store, "revision", "release-policy-v2").stdout.strip()
        del_res = run_script(
            store_script, store, "delete", "release-policy-v2", "--expect", rev_v2_now,
            env=tight_env,
        )
        assert "delete verified" in del_res.stdout

        # health report flags >90-day old note
        old_date = (datetime.date.today() - datetime.timedelta(days=120)).isoformat()
        rev_stale = run_script(store_script, store, "revision", "aged-note").stdout.strip()
        run_script(
            store_script, store, "put", "aged-note", "--expect", rev_stale,
            input_text=json.dumps(
                {
                    "label": "陈旧测试笔记",
                    "note": make_note(
                        "aged-note", created=old_date, updated=old_date,
                        verified_at=old_date,
                    ),
                },
                ensure_ascii=False,
            ),
        )
        aged_health = run_script(doctor, store, "--health")
        assert "REVIEW: aged-note.md" in aged_health.stdout

        # escaping / local URL pointer rejection in doctor
        outside = parent / "outside.md"
        outside.write_text("# outside\n", encoding="utf-8")
        orig_index = (store / "MEMORY.md").read_text(encoding="utf-8")
        (store / "MEMORY.md").write_text(
            orig_index + "\n- [Escape](../outside.md)\n- [Local](file:///tmp/x.md)\n",
            encoding="utf-8",
        )
        esc_doc = run_script(doctor, store, "--no-schema", check=False)
        assert esc_doc.returncode != 0
        assert "escapes" in esc_doc.stdout
        assert "non-remote URL scheme" in esc_doc.stdout
        (store / "MEMORY.md").write_text(orig_index, encoding="utf-8")

        # optional symlink escape check
        sym_path = store / "evil-link.md"
        symlink_created = False
        try:
            sym_path.symlink_to(outside)
            symlink_created = True
        except (OSError, NotImplementedError):
            pass
        if symlink_created:
            sym_doc = run_script(doctor, store, "--no-schema", check=False)
            assert sym_doc.returncode != 0
            sym_res = run_script(
                store_script, store, "revision", "evil-link", check=False
            )
            assert sym_res.returncode != 0
            sym_path.unlink()

        # Windows reserved device name check
        if variant == "windows":
            bad_slug = run_script(
                store_script, store, "revision", "con", check=False
            )
            assert bad_slug.returncode != 0

        # Non-blocking lock contention test on the matching host OS
        if (variant == "macos" and os.name == "posix") or (
            variant == "windows" and os.name == "nt"
        ):
            holder_code = (
                "import os, sys, time\n"
                "root = sys.argv[1]\n"
                "if os.name == 'nt':\n"
                "    import msvcrt\n"
                "    p = os.path.join(root, '.engramory-store.lock')\n"
                "    fd = os.open(p, os.O_RDWR | os.O_CREAT | os.O_BINARY, 0o600)\n"
                "    os.write(fd, b'0')\n"
                "    os.lseek(fd, 0, os.SEEK_SET)\n"
                "    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)\n"
                "else:\n"
                "    import fcntl\n"
                "    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)\n"
                "    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
                "print('LOCKED', flush=True)\n"
                "sys.stdin.readline()\n"
            )
            holder = subprocess.Popen(
                [sys.executable, "-c", holder_code, str(store)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                ready = holder.stdout.readline().strip()
                assert ready == "LOCKED", holder.stderr.read()
                busy = run_script(
                    store_script, store, "revision", "aged-note", check=False
                )
                assert busy.returncode != 0 and "忙" in busy.stdout
            finally:
                holder.stdin.write("\n")
                holder.stdin.flush()
                holder.wait(timeout=10)

    print(f"{variant}: all Codex Edition 2.1 tests passed")


if __name__ == "__main__":
    main()
