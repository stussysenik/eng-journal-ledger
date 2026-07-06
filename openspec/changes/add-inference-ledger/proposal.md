# Add Inference Ledger

## Why

Across this machine, a large amount of paid and free LLM inference has run through
several tools — but there is no honest, unified accounting of what it cost, what it was
worth, or how that has moved over time. The gaps are **measured on 2026-07-06**, not
suspected:

- **The single biggest source is unpriced.** `opencode.db` holds `deepseek-v4-pro`
  with **15,002 messages**, plus `deepseek-v4-flash` (2,235), `minimax-m2.5` (2,855),
  `qwen3.6-plus`, `gemma-4-*`, `nemotron-3-*`, and `mimo-v2.5`. The shared pricing
  table (`external/cc-config/cc_shared.py:75-117`) prices only `kimi-k2`, `glm-4`,
  `glm-5`, and `glm-4.5-air`. Every DeepSeek/minimax/qwen/gemma/nemotron/mimo call
  therefore resolves to a fallback or `$0` — **live underreporting** of both spend and
  value, which the integrity contract forbids.
- **Value is computable but never surfaced.** `TokenRecord`
  (`external/cc-config/parsers/base.py`) already carries `cost`, `cost_without_cache`,
  and `cache_savings`. The API-equivalent value and cache arbitrage exist in the data;
  nothing computes net position (spend vs value) per provider.
- **Gemini cost is unmeasurable and must be flagged, not faked.**
  `~/.gemini/tmp/*/logs.json` contains **only user prompts** — no assistant turns, no
  token counts, no model. Any Gemini dollar figure would be fabricated.
- **There is no time-granularity recall.** Records are timestamped to the millisecond
  (Claude `time`, Gemini ISO `2026-04-12T03:25:53.694Z`, opencode rows), but nothing
  rolls them up by second / minute / hour / day / week / month.
- **The intended home is an abandoned stub.** `eng-journal/` held only
  `.cache/scheduled-refresh.log` — a cron failing against a `bin/journal` that was
  never built.

This change stands up the ledger: complete, cited pricing; a spend-vs-value net-position
model; any-granularity recall; insight-first terminal reporting; and the provisioning to
run it in one command — all bound to the integrity contract so no number is under- or
over-reported.

## What Changes

1. **Complete, cited pricing (via cc-config submodule).** Add priced entries for every
   model that appears in the ingested logs — `deepseek-v4-pro/flash`, `minimax`, `qwen`,
   `gemma`, `nemotron`, `mimo` — each rate sourced and cited. `-free`/local models are
   modelled as `$0 spend` with value still computed. An ingested model with no
   price-or-flag is a build failure (no silent `$0`).
2. **Spend-vs-value net-position model.** Separate *spend* (flat subscription for Claude,
   metered or `$0` for router/free models) from *API-equivalent value* (computed from
   pricing). Net = value − spend, per provider and overall.
3. **Any-granularity recall.** Roll records up by second / minute / hour / day / week /
   month from their millisecond timestamps.
4. **Insight-first reporting.** Lead with the finding ("DeepSeek: +$X value at $0 spend"),
   with the table as supporting evidence — not a raw grid dump. Every view shows its
   exact per-source date coverage.
5. **Gemini as a flagged source.** Report Gemini session counts and dates; cost shown as
   `⚠ unmeasured (prompts-only)`, never estimated.
6. **`rich` TUI (`journal`).** A one-command terminal readout: net-position ledger,
   trend sparklines, provenance drill-down, granularity flags.
7. **Provisioning (new capability).** cc-config pinned as a submodule (pricing lives
   once), a working `bin/journal` entry point replacing the broken cron, and a
   one-command sync/refresh.
8. **Integrity test.** A test that fails the build if any ingested model is unpriced and
   unflagged, and asserts date coverage is surfaced.

## Capabilities Affected

| Capability | Type | Summary |
|---|---|---|
| `provisioning` | ADDED | Submodule pin, `bin/journal` entry point, one-command sync, replaces broken cron |
| `ingest` | ADDED | Enumerate sources, parse raw logs to `TokenRecord`s, report date coverage, flag unmeasurable sources |
| `pricing` | ADDED | Complete cited pricing for all ingested models; free-tier `$0`; no silent `$0`; spend vs value |
| `reporting` | ADDED | Net-position computation, any-granularity rollup, insight-first narration, integrity guarantees |
| `tui` | ADDED | `rich`-rendered `journal` command: ledger, trends, provenance, granularity |
