# Tasks — Add Inference Ledger

> Status: implemented & verified locally on 2026-07-06. Two remote steps deferred
> per the "build & verify local-only" decision — see 1.1 / 1.7.

## 1. Provisioning
- [ ] 1.1 Create private remote `github.com/stussysenik/eng-journal` and push the initial repo
      — **DEFERRED** (local-only this session; nothing pushed). Repo is a local git repo ready to push.
- [x] 1.2 Add cc-config as submodule at `external/cc-config`, pinned to a commit
      (pinned to `6f285ad`, the pricing commit below; base was pushed `23fc645`/v1.6.0).
- [x] 1.3 Add `.gitignore` and a `README.md` stating purpose + integrity contract
- [x] 1.4 Scaffold `engine/` that imports parsers + `cc_shared` from the submodule (`engine/loader.py`)
- [x] 1.5 Write `bin/journal` entry point (sync → compute → render), non-zero on integrity failure
- [x] 1.6 Remove/replace the broken `.cache/scheduled-refresh.log` cron target with the working entry point
- [~] 1.7 Verify: fresh clone + `git submodule update --init` + `bin/journal` runs
      — verified locally (submodule init + `bin/journal` runs green). A true off-machine fresh
      clone additionally needs cc-config `6f285ad` pushed (bundled with the 1.1 deferral).

## 2. Pricing (authored in cc-config, then bump submodule)
- [x] 2.1 Enumerate every model present in the ingested logs (opencode.db + claude + gemini + codex)
- [x] 2.2 Add cited price entries — **SUPERSEDED by verified data.** opencode's DB stores an
      authoritative pre-computed **cost per call**, so router-model *value* is taken from that
      stored cost (metered) or derived from the user's own paid usage of the same model
      (free-tier siblings) — no re-derived `cc_shared` rates for `deepseek-v4-*`/`minimax`/etc.,
      which avoids the two-repo drift risk the contract exists to prevent. The real silent-fallback
      leak was on **Claude** models, so the cited entries added to `cc_shared.py` are
      `claude-opus-4-8` ($5/$25), `claude-sonnet-5` ($3/$15), and `claude-fable-5` ($10/$50),
      verified against Anthropic's published pricing.
- [x] 2.3 Classify `-free`/local models as `$0` spend with paid-rate value
      (free-with-sibling → derived value; free/local without a metered sibling → explicit `⚠ unmeasured`).
- [x] 2.4 Add a `spend model` mapping each source to its payment basis (`engine/config.py`:
      Claude/Codex → flat subscription (user-supplied, provenance-noted); opencode metered → summed
      stored cost; free/local → `$0`).
- [x] 2.5 Bump `external/cc-config` submodule to the pricing commit (`6f285ad`)
- [x] 2.6 Test: every ingested model resolves to an explicit price or flag (no fallback), and
      unpriced Claude models fail the build (`tests/test_ledger.py`, `engine/integrity.py`).

## 3. Ingest
- [x] 3.1 Source enumeration classifying each source measurable/unmeasurable
- [x] 3.2 Parse Claude + opencode via cc-config parsers into `TokenRecord`s
- [x] 3.3 Gemini adapter: session counts + date range only, cost `unmeasured` (no fabricated tokens).
      Codex added as a second flagged source (verified: `token_count` events carry rate-limit
      windows only, `info: null`, subscription pro plan — tokens/cost genuinely unmeasurable).
- [x] 3.4 Per-source date-coverage computation (min/max)
- [x] 3.5 One-command sync writing the normalized record cache (`bin/journal --sync` → `.cache/records.json`)
- [x] 3.6 Test: opencode `deepseek-v4-flash-free` derives value from its paid sibling; unpriced-sibling
      free models flag; Claude unpriced model fails; totals reconcile (`tests/test_ledger.py`).
      opencode `deepseek-v4-pro` ingest with token counts verified live.

## 4. Reporting
- [x] 4.1 Net-position computation (spend, value, net) per provider + aggregate, incl. cache savings
- [x] 4.2 Any-granularity rollup (second → month); sec/min = call timeline, hour+ = buckets
- [x] 4.3 Insight-first narration (lead finding sentence before the table)
- [x] 4.4 Date-coverage header on every view
- [x] 4.5 Test: totals reconcile exactly to record sums; unmeasurable excluded from totals

## 5. TUI (`rich`)
- [x] 5.1 `journal` command reading the record cache
- [x] 5.2 Ledger view (provider rows + aggregate; `⚠ unmeasured` cells)
- [x] 5.3 Trend view (per-provider sparklines over granularity)
- [x] 5.4 Provenance drill-down (aggregate → contributing records)
- [x] 5.5 Granularity argument (second/minute/hour/day/week/month)
- [x] 5.6 Verify: `journal --by month` and `--by week` render correct buckets on real data

## 6. Integrity gate
- [x] 6.1 Single `verify` command running the pricing-coverage, reconciliation, and coverage-header tests
      (`bin/journal --verify` / `engine/integrity.py`)
- [x] 6.2 Wire `verify` into `bin/journal` preflight so a leak fails the run (exits `2` before rendering)
