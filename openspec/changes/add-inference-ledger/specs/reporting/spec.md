# Reporting — Delta

## ADDED Requirements

### Requirement: Net Position

The system SHALL compute, per provider and in aggregate, three quantities: total spend,
total API-equivalent value, and net position (value − spend). Cache savings SHALL be
included in the value side. Unmeasurable sources SHALL appear in the report with cost
columns marked `unmeasured` and SHALL NOT contribute to the numeric totals.

#### Scenario: Net position per provider and total
- GIVEN records for claude, deepseek-v4-pro, and glm-5.1
- WHEN net position is computed
- THEN each provider SHALL show spend, value, and net = value − spend, and an aggregate
  row SHALL sum the measurable providers

#### Scenario: Unmeasurable excluded from totals
- GIVEN Gemini flagged as unmeasured
- WHEN totals are computed
- THEN Gemini SHALL be listed with `unmeasured` cost and SHALL add `$0` to spend and value totals

### Requirement: Any-Granularity Rollup

The system SHALL roll records up by second, minute, hour, day, week, or month from their
millisecond timestamps. Second and minute granularities SHALL present a timeline of
individual calls; hour, day, week, and month SHALL present aggregated buckets.

#### Scenario: Monthly rollup buckets records
- GIVEN records across 2026-04 through 2026-07
- WHEN reported by month
- THEN there SHALL be one bucket per calendar month, each summing that month's records

#### Scenario: Second granularity is a call timeline
- GIVEN multiple calls within one minute
- WHEN reported by second
- THEN each call SHALL appear as its own timestamped entry rather than a single sum

### Requirement: Insight-First Narration

Each report SHALL lead with a stated finding in words (e.g. the largest net contributor,
the best value-at-zero-spend source, or the biggest mover), with the numeric table
presented as supporting evidence beneath it.

#### Scenario: Report opens with a finding
- GIVEN a computed net position where DeepSeek returned value at zero spend
- WHEN the report renders
- THEN the first line SHALL be a sentence naming that finding, before any table

### Requirement: Date Coverage Always Shown

Every rendered report SHALL display the exact date coverage of the data it summarizes,
per source, so a reader never mistakes partial history for complete history.

#### Scenario: Coverage header present
- GIVEN any report view
- WHEN it renders
- THEN it SHALL include the date range for each contributing source

### Requirement: No Under- or Over-Report Guarantee

The reported totals SHALL equal the sum of the underlying priced records with no silent
omission or duplication. This SHALL be enforced by an automated test that fails the build
if any ingested model is unpriced-and-unflagged or if a total diverges from the sum of
its records.

#### Scenario: Totals reconcile to records
- GIVEN a fixed set of records with known costs
- WHEN totals are computed
- THEN the total SHALL equal the exact sum of those records' costs

#### Scenario: Test guards the guarantee
- GIVEN the test suite
- WHEN it runs
- THEN it SHALL include a case that fails if an ingested model lacks a price-or-flag
