# eng-journal — Project Context

## Purpose

A financial-grade **inference ledger**: a local, deterministic tool that reads the
raw logs already on this machine and reports, per inference provider, **money spent**,
**API-equivalent value captured**, and **net position** — over any time granularity
(second → month). Every dollar traces back to a raw log line or is explicitly flagged
as unmeasurable. The first surface is a terminal UI (`journal`); web/mobile come later.

## The Integrity Contract (non-negotiable)

This is a financial reporting tool. It follows the "verified internet" principle:
provenance over trust-me.

- **Never under- or over-report.** Every reported number is derived from raw log
  records, not estimated. A model that appears in the logs but has no price entry is a
  **build failure**, not a silent `$0`.
- **Free tiers are explicit.** A `-free` / local model reports `$0 spend` with its
  measured API-equivalent value still computed — the value is real even when spend is zero.
- **Unmeasurable is flagged, never faked.** Sources whose logs lack token/cost data
  (e.g. the Gemini CLI, which logs only user prompts) report session counts and dates
  with cost shown as `⚠ unmeasured`, never an invented figure.
- **Dates are always shown.** Every view states its exact date coverage per source.
- **One source of truth for pricing.** Pricing lives once, in the vendored cc-config
  engine (git submodule). No copy is ever edited independently.

## Engine (vendored, not rewritten)

The ingest/pricing engine is [`cc-config`](https://github.com/stussysenik/cc-config),
pinned as a git submodule at `external/cc-config`. It provides:

- `parsers/` — source-agnostic log parsers producing `TokenRecord`s (`base.py` defines
  `Source` + `TokenRecord` with `cost`, `cost_without_cache`, `cache_savings`).
- `cc_shared.py` — the single-source-of-truth `PRICING` table + `calculate_cost*`.

eng-journal imports from the submodule; it does not fork or duplicate the engine.

## Tech Stack

- **Engine:** Python 3, standard library only (inherited from cc-config's zero-runtime-dep vow).
- **TUI:** Python + [`rich`](https://github.com/Textualize/rich) — the only runtime
  dependency, confined to the render layer. The engine stays pure.
- **Specs:** OpenSpec (this directory).

## Data Sources (verified on this machine, 2026-07-06)

| Source | Location | Token/cost data? | Coverage |
|---|---|---|---|
| Claude Code | `~/.claude/projects/**/*.jsonl` (529 files) | Yes | 2026-04 → 2026-07 |
| opencode | `~/.local/share/opencode/opencode.db` (623 MB) | Yes | full db; deepseek/glm/minimax/kimi/qwen/gemma/nemotron/mimo |
| Codex | `~/.codex` | TBD (v1 scope decision) | — |
| Gemini CLI | `~/.gemini/tmp/*/logs.json` | **No** — prompts only | from 2026-04-12 |

## Conventions

- Verb-led change IDs under `openspec/changes/`.
- Requirements use SHALL; every requirement has ≥1 `#### Scenario:` (GIVEN/WHEN/THEN).
- Remote repo: `github.com/stussysenik/eng-journal` (**private**).
