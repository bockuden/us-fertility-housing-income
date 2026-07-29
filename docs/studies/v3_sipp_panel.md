# V3: SIPP Household Panel

## Status

Active and reproducible as a descriptive public-data study.

## Question

Can public longitudinal SIPP data identify whether changing housing conditions within the same person are followed by changes in fertility timing?

## Data And Unit

- Source: public 2024 SIPP primary public-use file.
- Unit: person-month, 2021-2024.
- Cleaned panel: 437,168 rows and 36,915 people.
- Analysis sample: women ages 18-44, 61,248 rows and 5,656 people.

Housing proxies are constructed from rent-related debt, income, value, and equity fields. The intended outcome is `birth_next_period`.

## What The Public Data Can Support

Pooled OLS with time dummies is available as a descriptive association model. The published full specification has R-squared 0.0422, compared with 0.0421 without the housing block. These values are not causal estimates.

The intended person fixed-effects and mover event-study layers are **not estimable**. Public SIPP reports child birth year rather than birth month; after the outcome is mapped to person-month data, it is constant within every person in the analytical sample. The evidence package records 880 marked events and zero people with within-person outcome variation.

## Interpretation

V3 does not establish that housing causes fertility changes. It establishes a transparent boundary of the public SIPP data: the panel has useful longitudinal housing information, but not public monthly child-birth timing needed for the proposed within-person design.

For exact outputs and hashes, see [the V3 evidence package](../../reports/published/v3/). For execution, see [running.md](../running.md).
