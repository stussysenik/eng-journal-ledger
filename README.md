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
bin/journal --view periods  # month/quarter/year rollups vs their baseline average
bin/journal --view provenance --provider deepseek   # drill to contributing records
bin/journal --view sources  # source enumeration + measurability
bin/journal --verify        # integrity gate only (exit non-zero on any leak)
bin/journal --sync          # force a fresh ingest, then re-render + re-export
```

### Time windows

Any view can be restricted to a date range. Records, per-source coverage, flagged
session counts **and** the months a subscription is billed for are all clipped
together, so a windowed report states the dates it actually covers — a source
with nothing in range drops out rather than reporting its full-history span.

```bash
bin/journal --period month              # this calendar month
bin/journal --period year               # this year to date
bin/journal --since 2026-07-01 --until 2026-07-15
```

### Period comparison

`--view periods` reports every observed month, quarter and year against a stated
baseline. Two things make a naive average dishonest here, so neither is smoothed
over:

- **Periods differ in length and elapsed-ness.** A month 28 days in is not
  comparable to a finished one on absolute value, so `vs avg` runs on **value per
  elapsed day**, and the in-progress period is excluded from the baseline it is
  measured against.
- **A period can predate the data.** Before a measured source existed there is no
  measurable value: that period reports `⚠ unmeasured`, never `$0`, and stays out
  of the average rather than dragging a false zero into it.

The baseline is therefore the mean over **complete, measured** periods only, and
its membership is always printed. A baseline of one is labelled "a comparator,
not yet an average"; a grain with none says so instead of showing a zero.
Periods with no recorded activity at all are omitted and counted, a source that
joined or genuinely went quiet mid-period is named, and net renders as a floor
(`≥`) wherever a provider's value is unmeasurable.

```bash
bin/journal --view periods                 # all three grains
bin/journal --view periods --grain quarter # just the quarters
```

### Exports

```bash
bin/journal --export        # write out/journal.{html,md,png,pdf}  (implied by --sync)
bin/journal --open          # open the HTML dashboard in a browser
```

Exports always cover **full history** — the Markdown carries its own this-month /
this-year / all-time sections — so they are written before any window narrows the
terminal view. PNG and PDF are printed from the very same `journal.html` that
ships beside them by headless Chrome (already on the machine; no new dependency,
no network). If Chrome is absent the text exports still land and the missing ones
are reported rather than silently skipped.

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
  config.py    subscription schedule (user-supplied, with provenance)
  series.py    per-provider series + colours for the dashboard payload
  periods.py   month/quarter/year rollups + the baseline they are compared to
tui/journal.py rich render layer (the only place rich is imported)
  dashboard.py self-contained HTML dashboard writer
  export.py    durable artifacts → out/journal.{html,md,png,pdf}
bin/journal    entry point: sync → verify → export → render
tests/         integrity, reconciliation, granularity, and windowing tests
out/           generated artifacts (regenerated on every --sync / --export)
external/cc-config   vendored engine (git submodule, pinned)
```

## Configuration

Subscription amounts (Claude, Codex) are **not derivable from logs** — they are
user-supplied and each carries a provenance note. Plans change month to month, so
the amount is a **schedule, not a constant**: in `engine/config.py`, `by_month`
pins the exact figure for a given `YYYY-MM` and `default_usd` covers every other
active month.

```python
"claude": {"default_usd": 100.0, "by_month": {"2026-07": 100.0}, ...}
```

A source is billed only for the months it was actually active in the reported
window. If any month in range has no amount set, the provider's spend renders as
`unset` and its net as `—`: a partial sum would understate the bill, which the
integrity contract forbids. For the same reason a provider nets out only when
**both** sides are known — Codex has spend but unmeasurable value, so it shows a
`⚠ value unmeasured` note and the aggregate net is stated as a **floor**.
