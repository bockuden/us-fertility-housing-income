# Raw Data Contract

## Phase 2 Decision

- Raw source exports stay in `data/raw/` and are not committed.
- All cleaned files must normalize to the common key `state_fips + year`.
- `state_fips` is stored as a two-character string, including leading zeroes.
- The District of Columbia is included as `11`.

## Required Local Files

```text
data/raw/
├── cdc_natality_state_year.csv
├── acs_state_profile.csv
├── bea_personal_income_state.csv
└── bls_laus_state.csv
```

## Cleaned Source Schemas

- `fertility_clean.csv`: `state_fips`, `state_name`, `year`, `fertility_rate`; preferred `birth_count`, `birth_rate`.
- `acs_clean.csv`: `state_fips`, `state_name`, `year`, `median_household_income`, `median_gross_rent`, `median_home_value`, `total_population`, `female_15_44`.
- `bea_income_clean.csv`: `state_fips`, `state_name`, `year`, `per_capita_personal_income`.
- `bls_laus_clean.csv`: `state_fips`, `state_name`, `year`, `unemployment_rate`.
