# eng-journal

A local inference ledger that prices every LLM call from raw logs and refuses to guess.

**Reviewed 2026-11-27** · 2026-07-06 → 2026-08-25 · 3 commits

- **What it is** — A Python CLI and HTML dashboard for spend, API-equivalent value, and net position by provider.
- **Focus** — Make AI spend auditable when logs have gaps and subscriptions are flat.
- **Learning outcome** — Read a per-provider ledger at any granularity, with unmeasurable sources flagged instead of zeroed.
- **Innovation** — An unpriced, unflagged model is a build failure, and periods compare on value per elapsed day so a half-finished month cannot undercut a complete one.
- **Build** — 50 days, 3 commits

## Screenshots / evidence

![Rendered dashboard](out/journal.png)
PNG printed from `journal.html` by headless Chrome.

## Run

```bash
git submodule update --init external/cc-config
python3 -m pip install rich
bin/journal
bin/journal --by week
bin/journal --view periods
bin/journal --verify
bin/journal --export
bin/journal --view activity --last 14
bin/journal --view activity --activity-by week
bin/journal --view activity --source opencode --last 14
bin/journal --init-key
bin/journal --export-encrypted
bin/journal --decrypt
```

## Activity ledger

`--view activity` consolidates Claude Code, opencode, Gemini CLI, Codex and Kimi
into one per-week / all-time report. Time is reported two ways, never conflated:
`span min` is measured first-to-last per session (30-minute gap), `active min` is
estimated from inter-event gaps at or below a declared 5-minute idle cutoff.
Flagged sources contribute session counts and no minutes — no figure is invented.
`--last N` limits the report to the last N days from today; coverage is printed
so a stale source is visible rather than silently absent. `--source opencode`
restricts the report to one harness.

Current opencode sessions live in `session_message` / `session_v2`, not the
legacy `message` table the vendored parser reads. `engine/opencode_v2.py` is a
local read-only adapter for those tables; both are ingested so history stays
continuous.

## Encrypted history

`--init-key` writes a 32-byte AES-GCM key to `~/.eng-journal.key` (0600, never
versioned). `--export-encrypted` writes `out/ledger.enc.json` — the full cache
plus the all-time activity rollup — as the only tracked data artifact.
`--decrypt` reads it back with the local key. Losing the key loses the history.

## Details

- Pricing lives once in `external/cc-config/cc_shared.py`, a pinned submodule.
- `--period month|year` and `--since/--until` clip records, coverage, and billed months together.
- Exports always cover full history; PNG and PDF come from the same HTML page.
