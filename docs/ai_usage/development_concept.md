# Development concept: working with the AI

## Setup

Claude Code used via command line. Sonnet 5.5 for small implementations and reasoning within bounded context. Opus 5.5 for larger implementations and reasoning with project wide impact.

## Roles

- **Human:** owns the requirements, the architecture and the decisions. Writes or approves each ADR. Reviews each change and requests redesigns.
- **AI (Claude Code):** challenges decisions, does research, implements and tests. It must make trade-offs and open questions visible, and it must not decide them alone.

## Workflow

1. Write down the requirements and the architecture in [docs/architecture.md](../architecture.md).
2. Discuss each technology decision, let the AI challenge it, and record it as an ADR ([docs/adrs](../adrs)).
3. Define the API first ([api](../../api)), as a JSON schema with valid and invalid examples.
4. Write a specific prompt: the components, the dependencies and the test strategy.
5. Review the result, then simplify and correct it in short rounds. Domain questions go to the open issues and are not guessed.

## Configuration of the AI

| What | Purpose |
|---|---|
| [AGENTS.md](../../AGENTS.md) (loaded through `CLAUDE.md`) | Rules: simplified technical English, respect the docs, API first, dependency injection, little code, "why" comments only, no features without a requirement, challenge the user. |
| [ADR skill](../../.claude/skills/adr/SKILL.md) | Writes ADRs in one simple format. It asks for the facts and does not invent alternatives or reasons. |
| `PreToolUse` hook ([block_dangerous.sh](../../.claude/hooks/block_dangerous.sh)) | Blocks destructive commands and edits to secrets, `uv.lock` and `.git`. |
| `PostToolUse` hook | Runs `ruff check --fix` and `ruff format` on each Python file that the AI edits. |
| `Stop` hook ([run_tests.sh](../../.claude/hooks/run_tests.sh)) | Runs the tests when the AI stops. If a test fails, the AI must continue and fix it. |
| Permissions in [settings.json](../../.claude/settings.json) | An allow list for safe commands and a deny list for secrets and destructive git commands. A sandbox adds a second layer. |
| [Pre-commit](../../.pre-commit-config.yaml) and [CI](../../.github/workflows/ci.yml) | Do the same checks for human and AI changes. |

## Data context

The notebook [adhoc_analysis/titanic_overview.ipynb](../../adhoc_analysis/titanic_overview.ipynb) explores the database: tables, views, row counts, columns, null counts and a denormalized view with the lookup tables joined. `AGENTS.md` tells the AI to use these results. Because of this, the AI works from the real schema and data quality, for example unknown values and resolved names such as "Southampton" in place of "S", and does not guess them.

### Token usage

Counted from the Claude Code transcripts of all project sessions, including subagents. Background calls, such as the auto-mode check, are not in the transcripts and are not counted.

| | Opus 5.5 | Sonnet 5.5 | Total |
|---|---|---|---|
| AI responses | 344 | 359 | 703 |
| Cache reads (context re-sent from cache) | 32.4 M | 21.1 M | 53.5 M |
| Cache writes (new context) | 3.5 M | 4.5 M | 8.0 M |
| Uncached input | <1 k | <1 k | ~2 k |
| Output (text written by the AI) | 294 k | 214 k | 507 k |
| **Total** | **36.2 M** | **25.8 M** | **~62 M** |

Most of the total is context that is sent again with each response. The new context (8 M) and the output (0.5 M) show the real work better. The output is about 10 times the size of the final repository, because each review round rewrites code and documentation. Also, a lot of the output is comments and explanations which added to the design discussions, not code.

#### Cost estimate

Based on the public list prices of the Claude API ([pricing](https://platform.claude.com/docs/en/about-claude/pricing)) (checked 20th December 2026), in USD per million tokens. Cache writes use the 5-minute rate, which is the Claude Code default.

| | Price Opus 5.5 | Price Sonnet 5.5 | Cost Opus 5.5 | Cost Sonnet 5.5 | Total |
|---|---|---|---|---|---|
| Cache reads | $0.20 | $0.10 | $6.48 | $2.11 | $8.59 |
| Cache writes | $5.00 | $2.50 | $17.46 | $11.35 | $28.81 |
| Uncached input | $4.00 | $2.00 | <$0.01 | <$0.01 | <$0.01 |
| Output | $20.00 | $10.00 | $5.87 | $2.14 | $8.01 |
| **Total** | | | **$29.81** | **$15.60** | **~$45** |

## Examples

- [Example 1: Build the query engine](example_1_query_engine.md): a specification-first prompt, and then redesign by simplification.
- [Example 2: Let the AI challenge my ADR](example_2_adr_challenge.md): the AI as a critical reviewer, with a decision on each point.
- [Example 3: Move tracing out of the control flow](example_3_tracing.md): a redesign to decorators, and a risk accepted against the AI's recommendation.

## Drawbacks

While I take full responsibility for the created artifacts, some "comprehension debt" remains: not all code has been understood as thoroughly as if it had been written by myself.
This can not fully be mitigated, but was tried by:
- reviews
- requests for simplifications and redesigns
- extensive testing, especially of the public API and the query engine

Still, with the tight time budget, I accepted this trade-off.
