# eng-journal

A local, financial-grade **inference ledger**. It reads the raw LLM logs already
on this machine and reports, per provider, **money spent**, **API-equivalent
value captured**, and **net position** — over any time granularity (second →
month). Every dollar traces to a raw log record or is explicitly flagged as
unmeasurable.

## The integrity contract (non-negotiable)

- **Never under- or over-report.** Every number derives from raw records. A model
  in the logs with no price *and* no flag is a **build failure**, not a silent `$0`.
- **Free tiers are explicit.** A `-free` / self-hosted model reports `$0 spend`
  with its API-equivalent value still computed.
- **Unmeasurable is flagged, never faked.** Sources without token/cost data (the
  Gemini CLI and Codex CLI, which log activity but no usable usage) report session
  counts and dates with cost `⚠ unmeasured`.
- **Dates are always shown.** Every view states its exact per-source date coverage.
- **One source of truth for pricing.** Pricing lives once, in the vendored
  cc-config engine (git submodule). No copy is edited independently.

## How value is derived (honest provenance)

The single source of truth for pricing is `external/cc-config/cc_shared.py`. On
top of it, this repo derives each record's value from verified data only:

| Case | Spend | Value |
|---|---|---|
| opencode metered call (cost > 0) | opencode's stored cost | = stored cost (opencode priced it) |
| Claude call | flat subscription (config) | cc-config's Claude pricing table |
| free / self-hosted model **with** a paid sibling in the data | `$0` | derived from *your own* blended `$/token` for that model |
| free / self-hosted model **without** a metered sibling | `$0` | `⚠ unmeasured` (never guessed) |
| Gemini / Codex CLI | subscription (config) | `⚠ unmeasured` (no per-call usage in logs) |

> Note: the original spec planned to add per-model rates into `cc_shared.py` for
> the opencode models. Verified data showed opencode **already stores authoritative
> metered cost per call**, so value comes from that (and from your own paid usage
> for free-tier siblings) instead — this keeps a single pricing source and avoids
> re-derived rates that could drift. See `openspec/changes/add-inference-ledger/tasks.md`.

## Usage

```bash
git submodule update --init external/cc-config   # one-time, on a fresh clone
python3 -m pip install rich                       # the only runtime dependency
bin/journal                 # net-position ledger (default)
bin/journal --by week       # re-bucket by second|minute|hour|day|week|month
bin/journal --view trend    # per-provider value sparklines
bin/journal --view provenance --provider deepseek   # drill to contributing records
bin/journal --view sources  # source enumeration + measurability
bin/journal --verify        # integrity gate only (exit non-zero on any leak)
bin/journal --sync          # force a fresh ingest before rendering
```

`bin/journal` runs an **integrity preflight** before rendering: if any ingested
model is unpriced-and-unflagged, if a Claude model would hit the pricing
fallback, or if totals don't reconcile, it exits non-zero and names the offender.

## Layout

```
engine/        pure, dependency-free core (imports cc-config from the submodule)
  loader.py    puts the submodule on sys.path; fails loud if uninitialised
  ingest.py    enumerate sources, parse, flag, date-coverage, write record cache
  ledger.py    value/spend/net model, granularity rollup, insight narration
  integrity.py the gate: price-or-flag, no fallback, reconciliation, coverage
  config.py    subscription spend (user-supplied, with provenance)
tui/journal.py rich render layer (the only place rich is imported)
bin/journal    entry point: sync → verify → render
tests/         integrity, reconciliation, and granularity tests
external/cc-config   vendored engine (git submodule, pinned)
```

## Configuration

Subscription amounts (Claude, Codex) are **not derivable from logs**. Set them in
`engine/config.py`; until set, subscription spend renders as unset rather than a
guessed figure.
