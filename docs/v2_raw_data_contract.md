# V2 Raw Data Contract

## Phase B Decision

V2 will use a `metro-year` analytical panel.

The canonical analytical key is:

- `cbsa_code`
- `year`

Supporting keys that may appear in raw or interim layers:

- `county_fips`
- `state_fips`
- `hud_area_code`
- `fhfa_metro_code`

The first implementation target is a clean `CBSA + year` panel for metropolitan areas. County-level raw outcome data may still be collected upstream, but counties are treated as an intermediate geography, not as the final modeling unit.

## Geography Contract

### Canonical V2 geography

`cbsa_code`

Rules:

- store `cbsa_code` as a five-character string
- store `county_fips` as a five-character string
- keep leading zeroes in all geographic identifiers
- use a single frozen CBSA delineation vintage for the full panel

### Frozen delineation choice

Use the Census metropolitan delineation files based on the 2020 standards and July 2023 delineations as the primary county-to-CBSA crosswalk reference.

Rationale:

- Phase A showed that the first V2 build should prioritize reproducibility and clean joins over time-varying geography maintenance
- freezing one delineation vintage avoids yearly boundary drift in the first V2 implementation

Source page:

- <https://www.census.gov/programs-surveys/metro-micro/about/delineation-files.html>

### Crosswalk rule

The outcome pipeline may begin with county-level natality counts from CDC WONDER.

Those county records will be aggregated upward into `cbsa_code` using the frozen county-to-CBSA crosswalk.

If a county:

- is nonmetropolitan
- belongs to a micropolitan area only
- or cannot be cleanly assigned to the target metro panel

then it is excluded from the first metro-year analytical panel unless an explicit inclusion rule is added later.

## Target Years

Primary target window:

- `2010-2024`

Why:

- this aligns with the current V1 coverage goal
- ACS 1-year, FHFA, HUD FMR, BPS, and BLS metro data all have modern annual coverage over this horizon
- it is recent enough for portfolio relevance while still long enough for panel estimation

Fallback window:

- `2010-2023`

This fallback is acceptable if one or more official sources lags by one publication cycle in the current collection pass.

## Required Local Raw Files

```text
data/raw/
|- cdc_natality_county_year.csv
|- census_cbsa_delineation_2023.csv
|- acs_1y_cbsa_profile.csv
|- acs_5y_cbsa_profile.csv
|- fhfa_hpi_metro.csv
|- hud_fmr_metro.csv
|- census_bps_cbsa.csv
|- bls_laus_metro.csv
`- bls_qcew_metro.csv
```

## Primary vs Fallback Source Rules

### Outcome

Primary:

- `cdc_natality_county_year.csv`

Notes:

- this should contain county-level births counts by year from CDC WONDER
- metro-level outcome values will be built by aggregating counties into CBSAs
- if fertility rates are required, they will be computed after aggregation using population denominators rather than averaged directly from county rates

### Crosswalk

Primary:

- `census_cbsa_delineation_2023.csv`

Notes:

- this is the frozen county-to-CBSA lookup
- it must preserve both `county_fips` and `cbsa_code`
- it should also retain human-readable names for auditability

### Income, demographics, and ACS-based housing controls

Primary:

- `acs_1y_cbsa_profile.csv`

Fallback:

- `acs_5y_cbsa_profile.csv`

Rule:

- prefer ACS 1-year wherever the metro-year panel is available
- use ACS 5-year only as a documented fallback, not as a silent replacement

### Housing prices

Primary:

- `fhfa_hpi_metro.csv`

Rule:

- use FHFA metro/division HPI series as the core house-price signal
- treat county developmental HPI as out of scope for the first V2 build

### Rents

Primary:

- `hud_fmr_metro.csv`

Rule:

- use HUD annual FMR data as the rent benchmark layer
- preserve the raw HUD area code and area name because some HUD market areas are metropolitan subdivisions rather than a simple one-to-one CBSA mapping

### Housing supply

Primary:

- `census_bps_cbsa.csv`

Rule:

- use annual privately-owned residential permit counts at the CBSA level

### Labor market

Primary:

- `bls_laus_metro.csv`

Supplemental:

- `bls_qcew_metro.csv`

Rule:

- LAUS is the default unemployment source
- QCEW is the default employment/wage supplement, not a replacement unemployment series

## Raw File Expectations

### 1. `cdc_natality_county_year.csv`

Required raw identifiers:

- `county_fips`
- `county_name`
- `year`

Required outcome fields:

- `births`

Preferred additional fields:

- `birth_rate`
- `fertility_rate`

Important rule:

- births counts are authoritative for metro aggregation
- rate fields from county exports are informational only unless the final aggregation logic explicitly validates them

### 2. `census_cbsa_delineation_2023.csv`

Required fields:

- `cbsa_code`
- `cbsa_title`
- `county_fips`
- `county_name`
- `state_fips`
- `state_name`

Preferred additional fields:

- metropolitan/micropolitan flag
- central/outlying county flag

### 3. `acs_1y_cbsa_profile.csv`

Required fields:

- `cbsa_code`
- `cbsa_title`
- `year`
- `median_household_income`
- `total_population`
- `female_15_44`

Preferred housing fields:

- `median_gross_rent`
- `median_home_value`
- `gross_rent_as_pct_income`

Preferred demographics:

- age structure
- education
- household composition

### 4. `acs_5y_cbsa_profile.csv`

Required fields:

- same core fields as `acs_1y_cbsa_profile.csv`

Additional required metadata:

- `acs_window_start`
- `acs_window_end`

Important rule:

- ACS 5-year values must never be merged into the annual panel without an explicit flag that marks them as rolling-window fallback values

### 5. `fhfa_hpi_metro.csv`

Required fields:

- `cbsa_code`
- `year`
- `fhfa_hpi`

Preferred metadata:

- raw frequency
- index type
- seasonal adjustment flag

Important rule:

- if the raw source is quarterly, Phase C must document the annualization rule before producing the clean table

### 6. `hud_fmr_metro.csv`

Required fields:

- `hud_area_code`
- `hud_area_name`
- `year`
- `fmr_2br`

Preferred additional fields:

- `fmr_0br`
- `fmr_1br`
- `fmr_3br`
- `fmr_4br`

Important rule:

- `fmr_2br` is the default headline rent benchmark for V2 unless replaced by a better documented rent measure

### 7. `census_bps_cbsa.csv`

Required fields:

- `cbsa_code`
- `year`
- `residential_permits_total`

Preferred details:

- single-family permits
- multifamily permits

### 8. `bls_laus_metro.csv`

Required fields:

- `cbsa_code`
- `year`
- `unemployment_rate`

Preferred additional fields:

- labor force
- employed
- unemployed

Important rule:

- if the raw source is monthly, Phase C must document the annualization rule before producing the clean table

### 9. `bls_qcew_metro.csv`

Required fields:

- `cbsa_code`
- `year`
- `employment`
- `average_weekly_wage`

Preferred additional fields:

- establishments
- total wages

## Cleaned Source Schemas

- `fertility_county_clean.csv`: `county_fips`, `county_name`, `year`, `births`
- `cbsa_crosswalk_clean.csv`: `county_fips`, `cbsa_code`, `cbsa_title`
- `acs_cbsa_clean.csv`: `cbsa_code`, `cbsa_title`, `year`, `median_household_income`, `median_gross_rent`, `median_home_value`, `total_population`, `female_15_44`, `acs_source_type`
- `fhfa_hpi_clean.csv`: `cbsa_code`, `year`, `fhfa_hpi`
- `hud_fmr_clean.csv`: `hud_area_code`, `hud_area_name`, `cbsa_code`, `year`, `fmr_2br`
- `bps_cbsa_clean.csv`: `cbsa_code`, `year`, `residential_permits_total`
- `laus_cbsa_clean.csv`: `cbsa_code`, `year`, `unemployment_rate`
- `qcew_cbsa_clean.csv`: `cbsa_code`, `year`, `employment`, `average_weekly_wage`

## Analytical Panel Minimum Fields

The first V2 merged panel should be able to produce at least:

- `cbsa_code`
- `cbsa_title`
- `year`
- `births`
- `female_15_44`
- `fertility_rate`
- `median_household_income`
- `median_gross_rent`
- `median_home_value`
- `fhfa_hpi`
- `fmr_2br`
- `residential_permits_total`
- `unemployment_rate`

Derived fields expected later in Phase E:

- `births_per_1000_women_15_44`
- `rent_to_income_ratio`
- `home_price_to_income_proxy`
- `permit_rate_per_1000_population`
- `fhfa_hpi_yoy`
- `fmr_2br_yoy`

## Validation Rules

- `cbsa_code` must be a five-character string
- `county_fips` must be a five-character string
- no duplicate rows on `cbsa_code + year` after cleaned source standardization
- no duplicate rows on `county_fips + year` in the county outcome layer
- no silent substitution of ACS 5-year data for ACS 1-year data
- all annualized series must document their aggregation rule from monthly/quarterly raw data
- any unresolved HUD-to-CBSA geography mapping must be explicitly logged rather than silently dropped
