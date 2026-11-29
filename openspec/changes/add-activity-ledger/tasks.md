# Tasks — Add Activity Ledger

> Status: implemented and verified locally on 2026-11-29. Owner chose
> "active windows + spans" as the time metric. Structure approved in-session:
> `engine/activity.py` and `engine/crypto.py`, changes confined to
> `engine/ingest.py`, `tui/journal.py`, `.gitignore`, `README.md`, `JOURNAL.md`.
> One gap remains: the money ledger's pricing gate fails on `LongCat-2.0`,
> an unpriced model in the fresh Claude session. That price lives in the
> cc-config submodule and is out of scope for this change.

## 1. Ingest — consolidate the fifth harness
- [x] 1.1 Import `parsers.kimi` in `engine/ingest.py`, add `("kimi", True)` to `SOURCES`
- [x] 1.2 Test: Kimi is in the registry and all five parsers are synced (`tests/test_sources.py`)

## 2. Activity engine (pure, stdlib-only)
- [x] 2.1 `events(cache)` — timestamped measured records + flagged session counts, no invented times
- [x] 2.2 `sessions(events, gap=30)` — session spans, measured, gap declared
- [x] 2.3 `active_windows(events, gap=5)` — estimated minutes, threshold in the label
- [x] 2.4 `rollup(events, gran)` and `summarize(cache, since, until)` — week/day/month/all-time
- [x] 2.5 `narrative(bucket)` — top project, model and source per bucket
- [x] 2.6 Tests: 8 cases prove span >= active, gap splitting, flagged sources give no minutes, weekly sums reconcile (`tests/test_activity.py`)

## 3. TUI
- [x] 3.1 `--view activity`, `--activity-by week|day|month`, `--last N` (days)
- [x] 3.2 Render measured vs estimated labels plus coverage; narrative per bucket
- [x] 3.3 Smoke test on real cache: last 14 days and all-time render; time basis tag keeps the table narrow
- [x] 3.4 Integrity preflight scoped to money views — an unpriced model no longer blocks a time-only report

## 4. Encrypted export
- [x] 4.1 `engine/crypto.py` — AES-GCM, local 32-byte key, `cryptography` imported lazily
- [x] 4.2 `--init-key` creates `~/.eng-journal.key` (0600); added to `.gitignore`
- [x] 4.3 `--export-encrypted` writes `out/ledger.enc.json` = full cache + activity report
- [x] 4.4 `--decrypt` round-trip; wrong key and tampered artifact fail loudly (5 tests, `tests/test_crypto.py`)
- [x] 4.5 Un-ignore only `out/ledger.enc.json`; keep other `out/` artifacts local

## 5. Verify & ship
- [x] 5.1 Fresh sync: 5,508 records, five harnesses; full `pytest` green at 362 tests
- [ ] 5.1b `bin/journal --verify` is **failing** on unpriced `LongCat-2.0` — needs a cc-config submodule price, deferred
- [x] 5.2 README run table and JOURNAL.md entry updated in the same change
- [x] 5.3 Four three-word commits pushed to `origin/main` (`91cabb1..c250e9d`); `git ls-remote` read back `c250e9d`
- [x] 5.4 Last two weeks: initially 2 Claude calls only — **superseded by §6** once the opencode v2 tables were found.

## 6. Follow-on (2026-11-29) — opencode v2 adapter
The two-week gap was a stale parser, not an empty period. The vendored
opencode parser reads the legacy `message` table (last row `2026-10-17`);
current writes go to `session_message` / `session_v2`.

- [x] 6.1 `engine/opencode_v2.py` reads assistant rows with `data.tokens`, `data.model`, `data.cost` and millisecond timestamps; incremental by `time_created`
- [x] 6.2 `engine/ingest.py` ingests both legacy and v2 records; `_coverage` and cache serialization accept dicts alongside `TokenRecord`
- [x] 6.3 Tests: 4 new cases in `tests/test_opencode_v2.py` prove normalization, user-message exclusion and cursor incrementality; suite at 364 passed
- [x] 6.4 `--source` filters the activity view to one harness; table narrowed to fit 80 columns
- [x] 6.5 Last 14 days for opencode: 17,108 calls · 2,502,718,680 tokens · 23 sessions · 3,232 min span · ~2,687 min active; `W47 open-source/hy4-flash-free` 7,548 calls, `W48 breaking-GDF-plate/hy4-flash-free` 8,328 calls, `W46 earworm/inkling-2-small-free` 1,232 calls
- [x] 6.6 Re-encrypted the refreshed 27,454-record cache (8,611,874 bytes) and pushed it with the code
