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
```

## Details

- Pricing lives once in `external/cc-config/cc_shared.py`, a pinned submodule.
- `--period month|year` and `--since/--until` clip records, coverage, and billed months together.
- Exports always cover full history; PNG and PDF come from the same HTML page.
