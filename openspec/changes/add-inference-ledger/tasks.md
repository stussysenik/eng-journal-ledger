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

## 7. Follow-on (2026-07-28) — schedule, windows, exports
Extends the same capability; no spec deltas were needed beyond the reporting spec's
"state the dates you cover" rule, which sections 7.2/7.3 now enforce for real.

- [x] 7.1 Subscription amount became a **schedule, not a constant** (`config.by_month` +
      `default_usd`, `monthly_usd()`, `subscription_spend()`). A source bills only the
      months it was active in; any unset month yields `None`, never a partial sum.
- [x] 7.2 `ledger.window(cache, since, until)` clipping records, coverage and flagged
      spans together; `--period month|year|all`, `--since`, `--until` on every view.
- [x] 7.3 Codex enters the ledger as spend-only: `value_measurable=False`, net renders
      `—` rather than `$0`, and the aggregate net is narrated as a **floor**.
- [x] 7.4 Durable exports (`tui/export.py`): `out/journal.{html,md,png,pdf}`, PNG/PDF
      printed from the shipped HTML by headless Chrome; missing Chrome is reported,
      never silently skipped. Exports always cover full history.
- [x] 7.5 Fixed three windowing defects found while verifying 7.2 (`tests/test_window.py`,
      proven red against the pre-fix code):
      (a) gemini's `dates` were one-per-log-event, not one-per-session, so any window
          inflated its session count (1651 vs 220 — now 220/220 on real data);
      (b) the coverage overlap test dropped a flagged source whose span merely
          straddled the window (codex vanished from `--since 07-01 --until 07-15`),
          and reused the whole-history session count when it did survive;
      (c) windowed coverage `count` used distinct days while ingest uses record
          count — the same header silently changed units under a window.
- [x] 7.6 Verify: `bin/journal --verify` exits 0, 332 tests pass, windowed headers
      recount correctly on real data, all four artifacts regenerate.

## 8. Follow-on (2026-07-28) — period comparison
Same reporting capability, sliced by the calendar. `engine/periods.py` composes
`ledger.window` + `ledger.net_position`, so it reconciles with every other view
by construction (asserted in `tests/test_periods.py`) rather than re-deriving.

- [x] 8.1 `engine/periods.py`: month / quarter / year rollups over the observed span,
      reaching back through flagged-only history (2025 gemini) so the report does not
      begin where the *measured* data begins.
- [x] 8.2 Baseline = mean of **complete, measured** periods only. An in-progress
      period, and one predating any measured source, are shown but never averaged
      in — a false `$0` in the comparator would understate every other period.
      `n=1` is labelled "not yet an average"; `n=0` states no baseline exists.
- [x] 8.3 `vs avg` compares **value per elapsed day**, not absolute value, so a
      part-elapsed period is judged fairly; a lone baseline member gets no delta
      rather than a tautological `+0%`.
- [x] 8.4 Provenance per period: sources that joined or genuinely went quiet
      (`QUIET_DAYS=7` guards against reading the snapshot's own trailing edge as a
      source stopping), flagged session counts, and empty periods counted not closed.
- [x] 8.5 `--view periods [--grain ...]` + a "Period comparison" section in the
      Markdown export. Negative money now renders `-$173.87`, not `$-173.87`.
- [x] 8.6 Fixed a false-negative in 7.4's export (`tests/test_export.py`, proven red
      against the pre-fix code). Headless Chrome renders the artifact and then fails
      to exit, so `TimeoutExpired` was being reported as "not produced by headless
      Chrome" on runs that had in fact written both the PNG and the PDF. An artifact
      is now judged solely by whether it landed on disk — and `dest` is cleared
      first, so the inverse defect (a stale file from an earlier run passing the
      exists-and-non-empty check as fresh output) cannot occur either.
      **Known cost, not fixed:** each render still burns the full 120s timeout
      waiting on the hung process, so `--export` takes ~4 minutes.
- [x] 8.7 Verify: 347 tests pass, `--verify` exits 0, three grains render on real
      data, all four artifacts regenerate and are reported accurately.
      **Not done:** the HTML/PNG/PDF dashboard has no period section — those three
      artifacts are unchanged. Terminal + Markdown carry the comparison.
