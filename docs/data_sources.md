# Data Sources Audit

## Phase 1 Decision

The USA MVP will use a `state-year` panel as the primary dataset.

- Primary geography: U.S. states + District of Columbia.
- Target period: 2010-2024 if source coverage permits.
- Master key: `state_fips + year`.
- Master table: CDC/NCHS natality fertility rates.

## Source Register

| ID | Source | URL | Variables to Extract | Geography | Years | Access | Raw File | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| natality_cdc | CDC WONDER Natality 2007-2024 | https://wonder.cdc.gov/natality-current.html | births, birth_rate, fertility_rate | State, county | 2007-2024 | Public WONDER query/export | `data/raw/cdc_natality_state_year.csv` | Master target source; current MVP keeps this as manual browser export. |
| acs_profile | Census ACS 5-year API | https://api.census.gov/data.html | median gross rent, median home value, household income, total population, women 15-44 | State | 2010 onward | API key | `data/raw/acs_state_profile.csv` | Main housing and demographic source; loader expects `CENSUS_API_KEY`. |
| bea_income | BEA SAINC annual state income table | https://apps.bea.gov/regional/zip/SAINC.zip | per-capita personal income | State | Long annual series | Public zip download | `data/raw/bea_personal_income_state.csv` | Filter LineCode 30 for per-capita personal income. |
| bls_laus | BLS Local Area Unemployment Statistics API | https://api.bls.gov/publicAPI/v2/timeseries/data/ | unemployment rate | State | Long annual/monthly series | Public API | `data/raw/bls_laus_state.csv` | Loader uses series pattern `LAUST{state_fips}0000000000003` and aggregates annual averages from monthly values. |

## MVP Dataset Contract

The first processed dataset should be `data/processed/us_state_year_panel.csv`.

Expected required columns: `state_fips`, `state_name`, `year`, `fertility_rate`, `female_15_44`, `total_population`, `median_household_income`, `per_capita_personal_income`, `median_gross_rent`, `median_home_value`, `unemployment_rate`.
