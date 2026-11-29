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
