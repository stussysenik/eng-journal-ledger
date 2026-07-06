# Ingest — Delta

## ADDED Requirements

### Requirement: Source Enumeration

The system SHALL enumerate every supported inference source, reporting for each whether
its logs are **measurable** (carry token/cost data) or **unmeasurable** (do not). The
enumeration SHALL cover Claude Code, opencode, and the Gemini CLI at minimum, and SHALL
be the authoritative list the ledger iterates over.

#### Scenario: Sources are classified by measurability
- GIVEN the local machine
- WHEN sources are enumerated
- THEN Claude Code and opencode SHALL be reported as measurable, and the Gemini CLI SHALL
  be reported as unmeasurable

### Requirement: Raw Log Parsing to Records

The system SHALL parse each measurable source's raw logs into source-agnostic
`TokenRecord`s using the vendored cc-config parsers, preserving per-call date, time,
project, model, token counts, and cost fields. Models routed through opencode (DeepSeek,
GLM, minimax, kimi, qwen, gemma, nemotron, mimo) SHALL be ingested via the existing
opencode parser without a new per-model parser.

#### Scenario: opencode multi-provider history is ingested
- GIVEN `~/.local/share/opencode/opencode.db` containing `deepseek-v4-pro` messages
- WHEN ingest runs
- THEN those messages SHALL become `TokenRecord`s tagged with source `opencode` and model
  `deepseek-v4-pro`, with their token counts preserved

#### Scenario: Claude sessions are ingested with timestamps
- GIVEN `~/.claude/projects/**/*.jsonl`
- WHEN ingest runs
- THEN each billed call SHALL become a `TokenRecord` carrying its millisecond timestamp

### Requirement: Date Coverage Reporting

For every ingested source the system SHALL compute and expose the earliest and latest
record dates, so downstream reporting can state exact coverage and never imply data it
does not have.

#### Scenario: Coverage is per source
- GIVEN Claude records spanning 2026-04 to 2026-07 and opencode records over a different span
- WHEN coverage is requested
- THEN the system SHALL report each source's own min and max dates independently

### Requirement: Unmeasurable Source Flagging

For sources whose logs lack token/cost data, the system SHALL record session counts and
date coverage but SHALL mark cost as unmeasured. It SHALL NOT synthesize token counts or
costs for such sources.

#### Scenario: Gemini is counted but not costed
- GIVEN `~/.gemini/tmp/*/logs.json` containing only user prompts
- WHEN ingest runs
- THEN Gemini SHALL contribute a session count and date range with cost marked
  `unmeasured`, and SHALL contribute no fabricated token or dollar figures
