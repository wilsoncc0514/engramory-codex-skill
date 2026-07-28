# Engramory protocol reference

## Contents

- Storage layout
- Note schema
- Types
- Index rules
- Curation rules
- Continuity
- Capacity

## Storage layout

Use one canonical store:

```text
<MEMORY_ROOT>/
  MEMORY.md
  <slug>.md
  archive/
```

If the store is inside a Git repository, add the store directory to
`.gitignore`. Never create a second handoff store. Resumable work belongs in a
`project` note.

## Note schema

One file normally represents one durable fact:

```markdown
---
name: kebab-case-slug
description: One sharp line that tells a future agent when to open this note.
type: user
created: 2026-07-28
updated: 2026-07-28
---

The durable fact in plain prose.
```

Allowed types are `user`, `feedback`, `project`, and `reference`. The filename
must match `name` with a `.md` suffix. Use absolute `YYYY-MM-DD` dates.

`feedback` and `project` bodies must contain line-start labels:

```markdown
**Why:** Reason the fact matters.
**How to apply:** Concrete action for a future agent.
```

## Types

- `user`: stable facts about the user.
- `feedback`: reusable correction or working method. It is procedural memory,
  not task-local state.
- `project`: goal, decisions, constraints, blockers, and next step for one
  unfinished project effort.
- `reference`: a durable pointer to an external resource or local location.

Current repository state does not belong in memory. Store stable identifiers
such as a branch name, issue/PR number, or file path, then verify them on recall.
A settled historical fact may be stored; a tip commit, current version, current
test count, or other changing value should not.

## Index rules

`MEMORY.md` is a table of contents, not a content store:

```markdown
# Memory Index

## user
- [Display label](user-profile.md) — short relevance hook

## feedback
- [Verify before done](verify-before-done.md) — check before claiming completion

## project
- [Active migration](active-migration.md) — blockers and next step

## reference
- [Runtime logs](runtime-logs.md) — where to find them
```

Use one short pointer per active note. Do not put explanations or status dumps in
the index.

## Curation rules

Before writing:

1. Reject facts already represented by code, Git, README, or project rules.
2. Reject conversation-only details.
3. Reject secrets and minimize personal information.
4. Search for an existing note and update it instead of duplicating it.
5. Use one fact per note, except one cohesive live project-continuity note.

When a fact becomes false, delete it or archive it and remove the active index
pointer. Forgetting is a first-class operation.

## Continuity

Before an explicitly requested compact, clear, or new thread:

1. Update the live project note.
2. Preserve decisions, constraints, blockers, and next concrete step.
3. Promote only cross-task methods to feedback.
4. Preserve durable locations as references.
5. Retire completed transient state.
6. Validate the index and store.

## Capacity

- Warn above 150 lines or 20 KiB.
- Treat above 200 lines or 25 KiB as over budget.
- Exact equality with a budget is allowed.
- Check both dimensions.

Compact by shortening index lines, merging duplicates, and archiving cold notes.
Never silently drop a newly learned fact because the index is full.
