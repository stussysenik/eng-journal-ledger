## 2026-11-27 — portfolio README

- Replaced README.md with a portfolio-style overview derived from `bin/journal`, the engine layout, and the commit history.
- Evidence: tracked `out/journal.png`, the dashboard export written by `bin/journal --export`.

## 2026-11-29 — activity ledger

- Added `engine/activity.py`: per-week / all-time activity rollups. Span minutes are measured first-to-last per session (30-min gap); active minutes are estimated from inter-event gaps at or below a declared 5-min cutoff. Flagged sources contribute sessions, never minutes.
- Wired the vendored Kimi wire-log parser into `engine/ingest.py`, consolidating a fifth harness that was silently absent.
- Scoped the integrity preflight to money views: the activity view makes no pricing claim, so an unpriced model in the fresh Claude session (`LongCat-2.0`) no longer blocks it. Money views still fail loudly.
- Added `engine/crypto.py` (AES-GCM, local 0600 key at `~/.eng-journal.key`) and `--init-key` / `--export-encrypted` / `--decrypt`. `out/ledger.enc.json` is the only tracked data artifact.
- Refreshed the cache: 5,508 records across five harnesses; coverage ends 2026-10-17 for opencode, 2026-11-16 for Claude, 2026-08-19 for Codex, 2026-06-17 for Gemini, 2026-04-22 for Kimi.
- Last 14 days (2026-11-15 → 2026-11-29) contain 2 Claude calls on 2026-11-16 in `od-conn-test-1VPYEo` on `LongCat-2.0` — 79,264 tokens, zero measurable minutes because both events share a timestamp.
- Evidence: `python3 -m pytest -q` → 362 passed; `bin/journal --verify` was OK on the pre-sync cache and now exits 1 on unpriced `LongCat-2.0` — a real gap in the vendored pricing table, not fixed here because it belongs to the cc-config submodule. Money views stay blocked until that price is added; the activity report is unaffected.
- Spec and task ledger: `openspec/changes/add-activity-ledger/`.

## 2026-11-29 — opencode v2 adapter

- The two-week report was empty for opencode because the pinned cc-config parser reads the legacy `message` table, whose last row is `2026-10-17`. Current activity lives in `session_message` (17,108 assistant messages in the last 14 days) and `session_v2` (session-level token totals and projects).
- Added `engine/opencode_v2.py`: read-only adapter over those tables, emitting the same normalized record dict as the vendored parsers. `engine/ingest.py` now ingests both legacy and v2 records and accepts dicts alongside `TokenRecord` objects.
- Added `--source` so a single harness can be reported on its own; narrowed the activity table to six columns so it fits an 80-column terminal.
- Refreshed cache: 27,454 records, opencode coverage `2026-08-17 → 2026-11-29`.
- Opencode last 14 days: 17,108 calls, 2,502,718,680 tokens, 23 sessions, 3,232 min measured span, ~2,687 min estimated active. `2026-W47` = `open-source` / `hy4-flash-free`, 7,548 calls; `2026-W48` = `breaking-GDF-plate` / `hy4-flash-free`, 8,328 calls; `2026-W46` = `earworm` / `inkling-2-small-free`, 1,232 calls.
- Evidence: `python3 -m pytest -q` → 364 passed; `bin/journal --view activity --source opencode --last 14`; `bin/journal --verify` still exits 1 on unpriced `LongCat-2.0`.
