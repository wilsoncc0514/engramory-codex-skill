# Changelog

All notable changes to `engramory-codex-skill` (unofficial Codex adaptation of `tinqiao-oss/engramory`).

## 2.1.0 — 2026-12-30

Upgrade to **Engramory Codex Edition 2.1** with full macOS and Windows parity.

### Added
- `scripts/engramory_store.py` for managed store mutations (`init`, `revision`, `put`, `archive`, `delete`) and index keyword `search`.
- Non-blocking concurrency locking: `fcntl.flock` on macOS, `msvcrt.locking` on `.engramory-store.lock` on Windows (zero Unix-only imports on Windows).
- Combined index + note SHA-256 revision checks (`--expect V`) to reject conflicting writes.
- Secret pattern preflight on note bodies, labels, index updates, and archived content.
- `engramory_doctor.py --health` health report with 90-day review reminders, `stale` flagging, duplicate pointer detection, and replacement-chain (`superseded_by`) cycle/broken-link checks.
- Windows reparse-point / junction (`FILE_ATTRIBUTE_REPARSE_POINT`) detection and Windows reserved device name checks (`con`, `prn`, `aux`, `nul`, `com1`–`com9`, `lpt1`–`lpt9`).
- Expanded cross-platform automated test suite in `tests/smoke_test.py` covering macOS and Windows across Python 3.11 and 3.13, including Chinese/space paths, locking contention, secret blocking, supersession rules, and capacity limits.
- Adopted upstream principle: do not automatically delete still-valid archived notes to free index space.

### Changed
- Updated `SKILL.md`, `agents/openai.yaml`, `references/protocol.md`, and `references/security.md` to Edition 2.1 for both `macos/` and `windows/`.
- Hardened `engramory_check.py` / `engramory_doctor.py` on Windows with explicit UTF-8 stdio reconfiguration.
- Rewrote `README.md` with installation, usage, feature comparison, security boundaries, platform differences, uninstall/rollback instructions, and SHA-256 verification.

### Notes
- No daemon, global Hook, automatic store creation, or automatic conversation logging is added.
- Upstream `tinqiao-oss/engramory` attribution, link, and MIT License remain preserved.

## 0.7.0-codex-baseline — 2026-07-28

- Initial unofficial Codex Skill adaptation based on `tinqiao-oss/engramory` commit `9469d79c0445c7238df8ba5e00241beca6532bd6`.
- Separate `macos/engramory` (`python3`) and `windows/engramory` (`py -3`) packages.
- Read-only `engramory_check.py` and `engramory_doctor.py` validators.
