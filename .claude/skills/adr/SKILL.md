---
name: adr
description: Write a new Architecture Decision Record (ADR) in docs/adrs using the project's simplified format. Use when the user wants to document, record or propose an architecture or technology decision.
---

# Write an ADR

Create one ADR file in `docs/adrs/`. Follow the project rules in `docs/architecture.md` and `AGENTS.md`.

## Steps

1. Read `docs/architecture.md` and the existing files in `docs/adrs/`. Do not contradict an accepted ADR. If the new decision replaces an older one, tell the user and mention it in the new ADR.
2. Find the next number: highest existing number + 1, zero-padded to four digits (`0001`, `0002`, ...).
3. Ask the user for missing facts: the decision, the options they considered, and the reasons. Do not invent alternatives or rationale.
4. Write `docs/adrs/NNNN-short-title-in-kebab-case.md` with the template below.
5. Show the user the file path and a short summary. If the decision changes the architecture, tell the user which part of `docs/architecture.md` needs an update. Do not change that file without discussion.

## Template

```markdown
# NNNN. Title in imperative form

## Context and assumptions
What problem needs a decision? Which facts, constraints and assumptions apply?

## Decision
What we decide, and why (rationale).

## Alternatives
- **Option A**: short description. Why not chosen.
- **Option B**: short description. Why not chosen.

## Consequences
- Positive: ...
- Negative: ...
- Risk: ...
- Follow-up work: ...
```

## Rules

- Do not add a `Status` field. This project omits it on purpose (one stakeholder, short project).
- Use simplified technical English (ASD-STE100): short sentences, active voice, one idea per sentence.
- Keep it short. One page at most. Do not repeat yourself or copy content from `docs/architecture.md` or other ADRs.
- One decision per ADR.
- Never edit or delete an existing ADR without asking. To reverse a decision, write a new ADR.
- If there are risks, try to find, propose and document mitigations. If you cannot, mark them clearly and ask the user to decide.
