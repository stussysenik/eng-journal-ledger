# Pricing — Delta

## ADDED Requirements

### Requirement: Complete Priced Coverage

Every model that appears in the ingested records SHALL resolve to an explicit price entry
or an explicit unmeasurable flag. A model that appears in the logs with neither SHALL
cause a build/run failure. The system SHALL NOT assign a silent `$0` or a guessed
fallback rate to an unpriced model.

#### Scenario: Unpriced ingested model fails the build
- GIVEN `deepseek-v4-pro` appears in the records but has no price entry
- WHEN the integrity check runs
- THEN it SHALL fail and name `deepseek-v4-pro` as unpriced

#### Scenario: Newly added models are priced
- GIVEN the models `deepseek-v4-pro`, `deepseek-v4-flash`, `minimax-m2.5`, `qwen3.6-plus`,
  `gemma-4`, `nemotron-3`, and `mimo-v2.5` in the records
- WHEN pricing resolves
- THEN each SHALL return an explicit price entry (not a fallback)

### Requirement: Cited Rates

Each added price entry SHALL carry a citation to the source of its published rate
(provider pricing page or equivalent), so any figure can be traced back to an external
authority. Where a rate cannot be sourced, the model SHALL be flagged unmeasurable rather
than assigned a guessed rate.

#### Scenario: Every added rate has a source
- GIVEN the set of newly added price entries
- WHEN they are reviewed
- THEN each SHALL reference the origin of its rate

### Requirement: Free-Tier and Local Models

Models used via a free tier or run locally SHALL be modelled with `$0` **spend** while
their **API-equivalent value** is still computed from the corresponding paid rate. The
zero SHALL be explicit (a deliberate free-tier classification), not a missing-price
accident.

#### Scenario: Free tier shows zero spend and real value
- GIVEN `deepseek-v4-flash-free` usage in the records
- WHEN the ledger computes it
- THEN spend SHALL be `$0` AND API-equivalent value SHALL be greater than `$0` using the
  paid `deepseek-v4-flash` rate

### Requirement: Spend vs Value Separation

The system SHALL distinguish *spend* (money actually paid: flat subscription, metered
API charges, or `$0`) from *API-equivalent value* (cost computed from pricing as if paid
per token). These SHALL be reported as distinct quantities.

#### Scenario: Subscription spend is flat, value is metered
- GIVEN Claude usage under a flat monthly subscription
- WHEN the ledger computes Claude
- THEN spend SHALL reflect the flat subscription amount while value SHALL reflect the
  per-token API-equivalent of the usage
