# TUI — Delta

## ADDED Requirements

### Requirement: Journal Command

The system SHALL provide a `journal` terminal command, rendered with `rich`, that
displays the ledger in one invocation. `rich` SHALL be the only runtime dependency and
SHALL be confined to the render layer; the ingest/pricing engine SHALL remain
dependency-free.

#### Scenario: One command renders the ledger
- GIVEN synced data
- WHEN `journal` is run
- THEN it SHALL render the net-position view and exit `0`

### Requirement: Ledger View

The default view SHALL be a net-position table with one row per provider showing spend,
API-equivalent value, and net, plus an aggregate row. Unmeasurable sources SHALL render
their cost cells as an explicit `⚠ unmeasured` marker.

#### Scenario: Provider rows and aggregate
- GIVEN measurable providers and one unmeasurable source
- WHEN the ledger view renders
- THEN each measurable provider SHALL show spend/value/net, the unmeasurable source SHALL
  show `⚠ unmeasured`, and an aggregate row SHALL summarize the measurable providers

### Requirement: Trend View

The system SHALL render per-provider trend sparklines over the selected granularity, so
movement over time is visible at a glance.

#### Scenario: Sparkline over months
- GIVEN a provider with activity across several months
- WHEN the trend view renders by month
- THEN that provider SHALL show a sparkline with one mark per month

### Requirement: Provenance Drill-Down

The system SHALL let the user drill from an aggregate figure down to the contributing
records (source, model, date, tokens, cost), so any number can be traced to its origin.

#### Scenario: Drill to source records
- GIVEN a provider's net figure
- WHEN the user drills into it
- THEN the contributing records SHALL be listed with their source, model, date, tokens, and cost

### Requirement: Granularity Selection

The `journal` command SHALL accept a granularity argument selecting second, minute, hour,
day, week, or month, and SHALL re-bucket the views accordingly.

#### Scenario: Granularity flag changes buckets
- GIVEN synced data
- WHEN `journal` is run with the granularity set to week
- THEN the views SHALL bucket records by week
