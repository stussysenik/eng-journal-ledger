# Design — Add Inference Ledger

## Context

eng-journal reports spend, value, and net position across inference providers from local
logs. The engine already exists in cc-config; this change wires it in, fills its pricing
gaps, and puts an honest reporting surface on top. The dominant risk is not code — it is
**reporting integrity**: a wrong or silent number is worse than no number.

## Key Decisions

### 1. Vendor cc-config as a submodule (not copy, not fork)

**Decision:** pin cc-config at `external/cc-config`; import parsers + `cc_shared`.

**Why:** the integrity contract requires exactly one pricing source. A copied
`cc_shared.py` drifts the day a rate changes → silent divergence between repos, which is
the precise failure the contract exists to prevent. A submodule keeps one authoritative
table and a deterministic pin. Trade-off: contributors must `git submodule update --init`;
accepted as a one-time cost. A CI/`bin/journal` preflight verifies the submodule is present.

### 2. Extend pricing inside cc-config, upstream-first

**Decision:** the new price entries (`deepseek-v4-*`, `minimax`, `qwen`, `gemma`,
`nemotron`, `mimo`) are authored in cc-config (on a branch), then eng-journal bumps the
submodule to that commit.

**Why:** keeps `cc_shared.py` the single source; cc-config's own `stats` command benefits
from the same corrected rates. Trade-off: a two-repo commit dance; acceptable because the
alternative (a local override table) reintroduces drift.

### 3. Pricing provenance — cited or flagged, never guessed

**Decision:** every added rate carries a citation; a rate that cannot be sourced flags
its model unmeasurable instead of getting a placeholder number.

**Why:** "verified internet" — traceability over convenience. A guessed rate silently
poisons totals. Note several model versions here are recent (`deepseek-v4`, `glm-5.1`,
`kimi-k2.6`); rates will be pulled from each provider's published pricing at
implementation time and cited inline.

### 4. Spend and value are distinct axes

**Decision:** model *spend* (flat sub / metered / `$0`) separately from *API-equivalent
value* (computed from pricing). Net = value − spend.

**Why:** the same usage has two truths — what you paid and what it was worth. Collapsing
them (the naïve "cost" number) makes the free-tier and subscription arbitrage — the whole
point of "how much have we gained" — invisible. A small `spend model` maps each source to
its payment basis (e.g. Claude → flat monthly; opencode `-free` → `$0`; metered → summed).

### 5. Gemini is measured only where it is measurable

**Decision:** Gemini contributes session counts + dates; cost is `unmeasured`.

**Why:** `~/.gemini/tmp/*/logs.json` has no token/cost data (verified: user prompts only).
Fabricating a figure would violate the contract. If a future Gemini source with usage data
appears (billing export, telemetry), it can be added as a measurable source without
changing the reporting model.

### 6. `rich` for render only; engine stays pure

**Decision:** one runtime dep (`rich`), confined to the TUI layer.

**Why:** hand-rolled curses tables are error-prone for money columns (misalignment reads
as a wrong number). `rich` gives correct tables, color, and sparklines deterministically.
The engine keeps cc-config's zero-runtime-dep property, so ingest/pricing/reporting remain
testable without `rich`.

### 7. Normalized record cache between sync and render

**Decision:** sync writes a normalized record cache; the TUI reads the cache.

**Why:** `opencode.db` is 623 MB; re-scanning per launch is slow and non-deterministic
across a run. A cache makes the TUI fast and makes "what was reported" a fixed artifact
that the integrity test can reconcile against.

## Open Questions (resolved during apply)

- **Codex inclusion (v1?):** `~/.codex` exists and cc-config ships a `codex.py`; decide
  whether Codex is a measurable source for v1 or deferred.
- **Subscription spend inputs:** the flat amounts (e.g. Claude plan $/mo) are user-supplied
  config, not derivable from logs; captured in a small `spend model` config with its own
  provenance note.
