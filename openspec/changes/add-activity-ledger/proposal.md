# Add Activity Ledger

## Why

`bin/journal` answers "what did inference cost?" but not "what did we do?".
The user asked for a consolidated, per-week, all-time record of work across
harnesses, with time shown honestly, the data encrypted at rest in git, and a
direct answer for the last two weeks.

Measured gaps on 2026-11-29:

- The record cache ends `2026-07-28` — 124 days behind today. A fresh sync is
  required before any report is trusted.
- `external/cc-config` ships a Kimi wire-log parser (`parsers/kimi.py`) that
  `engine/ingest.py` never imports. Kimi is a fifth harness silently absent
  from the consolidated view.
- Logs carry timestamps and token counts, never human effort. Any "time spent"
  figure must be a declared proxy, labelled as estimated next to the measured
  wall-clock span, or the integrity contract is broken.
- `.cache/records.json` and `out/` are gitignored, so no history is versioned
  and nothing is encrypted.

## What Changes

1. **Fifth harness consolidated.** Wire the vendored Kimi parser into ingest;
   keep Claude, opencode, Gemini, Codex, Kimi in one registry.
2. **Activity engine (`engine/activity.py`).** Pure, dependency-free rollups
   of the existing cache into per-week / per-day / all-time activity:
   - `span_minutes` — measured first-to-last per session (includes idle gaps)
   - `active_minutes` — estimated sum of inter-event gaps at or below a
     declared 5-minute idle cutoff, labelled as estimated
   - calls, tokens, projects, models, flagged sessions
   Flagged sources (no timestamps) contribute session counts only, never
   invented minutes.
3. **`--view activity`.** Weekly/all-time/last-N-days terminal report with the
   "what we did" narrative per bucket and explicit source coverage.
4. **Encrypted export.** AES-GCM over the full cache plus activity report with
   a local 32-byte key kept out of git; `out/ledger.enc.json` is the only
   tracked data artifact, with a `--decrypt` round-trip check.
5. **Push.** Commit the code, spec, journal entry and encrypted artifact to
   `origin/main` after `--verify` and the full test suite pass.

## Integrity Contract (unchanged)

- No figure is fabricated. Unmeasurable is flagged, never zeroed.
- Estimated minutes carry their threshold in the label.
- Every view states its exact date coverage.

## Capabilities Affected

| Capability | Type | Summary |
|---|---|---|
| `ingest` | MODIFIED | Add Kimi to the source registry via the vendored parser |
| `reporting` | ADDED | Activity windows, per-week/all-time rollups, honest time labels |
| `tui` | MODIFIED | `--view activity`, `--last`, `--by week` |
| `provisioning` | ADDED | Local key, AES-GCM encrypted export, tracked encrypted artifact |
