# Provisioning — Delta

## ADDED Requirements

### Requirement: Vendored Engine via Submodule

The ingest and pricing engine SHALL be vendored as a git submodule at
`external/cc-config`, pinned to a specific commit. eng-journal SHALL import parsers and
pricing from that submodule and SHALL NOT copy or independently edit `cc_shared.py`, so
pricing has exactly one source of truth. Updating the engine SHALL be done only by
bumping the submodule commit.

#### Scenario: Pricing exists exactly once
- GIVEN a fresh clone with `git submodule update --init`
- WHEN the ledger computes any cost
- THEN it SHALL resolve pricing from `external/cc-config/cc_shared.py` and there SHALL be
  no second pricing table anywhere in the eng-journal repo

#### Scenario: Submodule is pinned, not floating
- GIVEN the repository at any commit
- WHEN `git submodule status` is run
- THEN `external/cc-config` SHALL report a specific pinned commit SHA

### Requirement: Journal Entry Point

The repository SHALL provide an executable `bin/journal` that runs the ledger end to end
(sync → compute → render) and exits non-zero on any integrity failure. This SHALL replace
the previously broken cron target that referenced a non-existent `bin/journal`.

#### Scenario: Entry point runs the full pipeline
- GIVEN a machine with local logs present
- WHEN `bin/journal` is invoked with no arguments
- THEN it SHALL ingest available sources, compute net position, render the default view,
  and exit `0`

#### Scenario: Integrity failure fails loudly
- GIVEN an ingested model with no price entry and no unmeasurable flag
- WHEN `bin/journal` runs
- THEN it SHALL exit non-zero and name the offending model, rather than reporting `$0`

### Requirement: One-Command Sync

The repository SHALL provide a single command that refreshes ingested data from all
available local sources and caches the normalized records, so the TUI reads fast,
deterministic data rather than re-scanning multi-hundred-MB logs on every launch.

#### Scenario: One command refreshes all sources
- GIVEN the Claude, opencode, and Gemini sources on disk
- WHEN the sync command is run
- THEN it SHALL produce a normalized record cache covering every measurable source and
  record each source's date coverage
