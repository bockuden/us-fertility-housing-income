# V2 Plan: County/Metro Upgrade Toward a Stronger Causal Story

## Progress Tracking

Current branch:

- `v2-county-causal-upgrade`

Current status summary:

- Phase A: completed
- Phase B: completed
- Phase C: completed
- Phase D: completed
- Phase E: completed
- Phase F: completed
- Phase G: completed
- Phase H: completed

## 1. Goal

V2 should move the project beyond the current state-year MVP by building a more granular panel and a stronger econometric design.

The target outcome for V2:

- use a more detailed geography: `metro-year` or `county-year`
- separate housing, income, and labor-market signals more cleanly
- upgrade the project from a purely associational MVP toward a stronger panel-based identification strategy
- keep the scope realistic for a public portfolio project built on public data

## 2. Guiding Principle

V2 should not try to become a full causal research paper in one jump.

The practical objective is:

- build a substantially better panel
- introduce a more mature identification logic
- make `two-way fixed effects` the default baseline
- add an `event-study` layer if a credible housing or policy shock can be documented
- treat `IV` as an optional stretch goal, not as the first required step

## 3. Preferred Unit of Analysis

### First choice

`metro-year`

Why:

- better alignment between housing affordability and labor markets
- less cross-county commuting noise
- higher odds of consistent joins across HUD, FHFA, and BLS
- easier to explain in the README and in interviews

### Backup choice

`county-year`

Why:

- potentially stronger and more detailed
- but more likely to create geography joins, missingness, and maintenance complexity

Working decision rule:

1. Test `metro-year` feasibility first.
2. Move to `county-year` only if the key public sources align well enough.

## 4. Core Public Data Sources

### Outcome

- `CDC / NCHS birth files` or another more flexible public natality source than the current CDC WONDER table export

Objective:

- obtain births or fertility-related outcomes at a more detailed geography or with more flexible slicing
- reduce dependence on manual WONDER exports

### Housing

- `FHFA House Price Index`
- `HUD Fair Market Rents`
- `Census Building Permits Survey`

Objective:

- separate price levels, rent pressure, and supply-side variation
- avoid relying only on ACS median housing variables

### Income and demographics

- `ACS`
- optionally `ACS PUMS` as a future extension

### Labor market

- `BLS` metro/county series, if coverage is stable enough

## 5. V2 Research Question

Stronger version of the question:

> How are within-area changes in housing affordability associated with changes in fertility after accounting for geography fixed effects, year shocks, and labor/income controls?

Careful causal-oriented version:

> Do housing affordability shocks show a consistent negative association with fertility once persistent area differences and national year effects are absorbed?

## 6. Execution Phases

## Phase A: Feasibility and Geography Selection

Status:

- completed

Completed how:

- reviewed official source pages for CDC WONDER, NCHS Vital Statistics Online, ACS 1-year, ACS 5-year, FHFA HPI, HUD FMR, Census BPS, BLS LAUS, and BLS QCEW
- created a compact feasibility matrix in `docs/v2_feasibility_matrix.csv`
- documented the full Phase A reasoning in `docs/v2_phase_a_feasibility.md`
- made the first formal V2 geography choice: `metro-year`

Tasks:

1. Review public natality options for `metro` and `county`.
2. Review which housing datasets align best by geography and year.
3. Build a coverage matrix for:
   - geography
   - years
   - join keys
   - missingness
4. Make the first formal choice: `metro-year` or `county-year`.

Success criterion:

- one primary geography with acceptable coverage over at least 10+ years

## Phase B: V2 Raw Contract

Status:

- completed

Completed how:

- defined the canonical V2 analytical key as `cbsa_code + year`
- fixed the frozen geography rule around the 2023 Census county-to-CBSA delineation vintage
- specified the required V2 raw files in `docs/v2_raw_data_contract.md`
- documented the acquisition plan and primary/fallback source rules in `docs/v2_data_acquisition.md`
- added the machine-readable source manifest in `data/reference/v2_data_sources_manifest.csv`
- clarified that county natality counts are an upstream layer and that the first merged analytical panel will be metro-year

Tasks:

1. Define the new raw files.
2. Define the geographic crosswalk layer.
3. Lock down identifiers:
   - county FIPS
   - CBSA codes
4. Document units, vintages, and allowed years.

Success criterion:

- a new raw contract and manifest for the V2 source stack

## Phase C: Ingestion and Cleaning

Status:

- completed

Completed how:

- upgraded `src/v2_download_data.py` from a manifest validator into a real Phase C acquisition script
- generated and refreshed the acquisition status report in `docs/v2_data_acquisition_status.md`
- downloaded metro-year ACS raw files with the Census API key from `.env`:
  - `data/raw/acs_1y_cbsa_profile.csv`
  - `data/raw/acs_5y_cbsa_profile.csv`
- documented the standard ACS 1-year gap for `2020` instead of treating it as a key failure
- downloaded and annualized FHFA metro HPI into `data/raw/fhfa_hpi_metro.csv`
- downloaded and reshaped HUD FMR metro-area rents into `data/raw/hud_fmr_metro.csv`
- built a provisional county-to-CBSA fallback crosswalk from HUD FMR county mappings in `data/raw/census_cbsa_delineation_2023.csv`
- downloaded and annualized BLS LAUS metro unemployment into `data/raw/bls_laus_metro.csv` after:
  - adding `BLS_API_KEY` support from `.env`
  - fixing the metro `series_id` format
  - skipping non-numeric monthly placeholders such as `-`
- recovered Census BPS through the working official `census.gov` text/xls routes and built:
  - `data/raw/census_bps_cbsa.csv`
- recovered BLS QCEW through the official annual singlefile archives and built:
  - `data/raw/bls_qcew_metro.csv`
- added resumable year-cache logic for the heavy QCEW source
- added `src/v2_clean_data.py` with working cleaning contracts for:
  - `natality_county`
  - `cbsa_crosswalk`
  - `acs_cbsa_1y`
  - `acs_cbsa_5y`
  - `fhfa_hpi_metro`
  - `hud_fmr_metro`
  - `census_bps_cbsa`
  - `bls_laus_metro`
  - `bls_qcew_metro`
- generated interim-ready cleaned outputs for every downloaded metro-year raw source in `data/interim/`
- added V2 unit tests in:
  - `tests/test_v2_download_data.py`
  - `tests/test_v2_clean_data.py`
- verified the V2 pytest subset now passes locally:
  - `9 passed`
- smoke-checked the new download helpers with direct Python assertions after hitting Windows temp-dir cleanup issues in pytest
- confirmed that the manual CDC WONDER county-year export is now present locally:
  - `data/raw/cdc_natality_county_year.csv`
- cleaned that raw outcome file into:
  - `data/interim/fertility_county_clean.csv` (`10908` rows)
- refreshed the generated acquisition report so `natality_cdc_county` now registers as `present_local`

Remaining for Phase C:

- no additional engineering work remains for the V2 source stack itself
- all currently planned Phase C raw inputs are now present locally and reproducibly cleaned

Tasks:

1. Implement loaders for the chosen sources.
2. Implement cleaning rules per source.
3. Cover loaders and cleaners with unit tests.
4. Write interim tables.

Success criterion:

- all V2 sources can be reproducibly collected and cleaned

## Phase D: Merge and Panel Build

Status:

- completed

Completed how:

- added `src/v2_merge_data.py` as the first dedicated V2 merge/panel builder
- aggregated county-level natality counts upward into `cbsa_code + year`
- added explicit handling for ambiguous county-to-CBSA fallback mappings instead of silently duplicating outcome rows
- built the first processed V2 metro-year analytical panel:
  - `data/processed/us_cbsa_year_panel_v2.csv`
- combined ACS sources with an explicit `acs_1y` primary rule and a documented `acs_5y` fallback only where annual ACS 1-year data are absent
- aggregated HUD FMR subdivisions into one metro-year rent value using `hud_county_rows` weighted averages
- merged FHFA, HUD FMR, BPS, LAUS, and QCEW layers into the metro-year panel with duplicate-key validation
- generated dedicated Phase D diagnostics in `reports/tables/`:
  - `v2_panel_missingness.csv`
  - `v2_panel_coverage_by_year.csv`
  - `v2_outcome_county_coverage_by_year.csv`
  - `v2_merge_diagnostics.csv`
  - `v2_unmatched_outcome_counties.csv`
  - `v2_ambiguous_crosswalk_counties.csv`
- verified the current real-data V2 panel shape:
  - `4661` rows
  - `315` CBSAs
  - `2010-2024`
- documented an important current limitation through the diagnostics rather than hiding it:
  - the present manual county natality extract covers only part of the full county universe, so a non-trivial share of metro-year outcome rows has partial county coverage
- smoke-checked the new merge logic with direct Python test harness assertions after the recurring Windows temp-dir cleanup issue interfered with `pytest` teardown
- confirmed key current diagnostics on the real merged panel:
  - `acs_fallback_rows = 309`
  - `partial_county_coverage_rows = 2499`
  - `mean_county_coverage_ratio = 0.728305`
  - `unmatched_outcome_unique_counties = 73`
  - `ambiguous_crosswalk_counties = 5`

Tasks:

1. Build the merged panel table.
2. Validate duplicates, missingness, and geography mismatches.
3. Produce coverage diagnostics.
4. Prepare the main analytical slice.

Success criterion:

- one stable merged panel ready for modeling

## Phase E: Feature Engineering

Status:

- completed

Completed how:

- added `src/v2_features.py` as the dedicated Phase E feature builder for the V2 metro-year panel
- built the first processed V2 feature table:
  - `data/processed/us_cbsa_year_features_v2.csv`
- expanded the panel from `39` base columns to `145` modeling-ready columns
- added core affordability and housing-structure features:
  - `rent_to_income_ratio`
  - `home_value_to_income_ratio`
  - `price_to_rent_ratio`
  - `permit_rate_per_1000_population`
  - `single_family_permit_share`
  - `multifamily_permit_share`
  - `fiveplus_permit_share`
- added labor-market affordability link features:
  - `qcew_pay_to_income_ratio`
  - `fmr_to_qcew_pay_ratio`
- added time-series features within each CBSA:
  - `lag1`
  - `lag2`
  - year-over-year `pct_change`
  - year-over-year `diff`
  - selected `ma3` rolling features
- added `log1p_` transforms for key scale-heavy variables
- added `winsor_p01_p99` versions for selected ratio and intensity features
- added explicit model-slice flags so downstream FE work can choose between wider and stricter analytical subsets:
  - `model_ready_v2_core`
  - `model_ready_v2_no_acs_fallback`
  - `model_ready_v2_full_county_coverage`
  - `model_ready_v2_strict`
- generated Phase E reports in `reports/tables/`:
  - `v2_feature_catalog.csv`
  - `v2_feature_coverage_by_year.csv`
  - `v2_model_readiness_summary.csv`
- added dedicated Phase E tests in:
  - `tests/test_v2_features.py`
- ran the real-data feature builder successfully on the current V2 panel
- smoke-checked the new feature logic with a direct Python harness after the recurring Windows temp-dir cleanup issue interfered with normal temporary-directory teardown
- confirmed current real-data readiness counts:
  - `model_ready_v2_core = 4142`
  - `model_ready_v2_no_acs_fallback = 3849`
  - `model_ready_v2_full_county_coverage = 1857`
  - `model_ready_v2_strict = 1722`

Tasks:

1. Add housing change features:
   - year-over-year growth
   - affordability change
   - permits per capita
2. Add lags.
3. Build control blocks for:
   - income
   - unemployment
   - demographics
4. Apply transforms where useful:
   - winsorization
   - log transforms

Success criterion:

- a modeling-ready V2 feature table

## Phase F: Baseline Econometric Layer

Status:

- completed

Completed how:

- added `statsmodels` to `requirements.txt` so the V2 econometric layer can estimate OLS models with clustered standard errors
- added `src/v2_econometric.py` as the dedicated Phase F econometric runner
- estimated the first V2 pooled OLS baseline specifications on the current feature table
- estimated the first V2 `two-way fixed effects` specifications with:
  - `CBSA` fixed effects
  - `year` fixed effects
  - cluster-robust standard errors at the `cbsa_code` level
- ran each specification in two variants:
  - without lagged outcome
  - with `fertility_rate_lag1`
- ran the current econometric stack on two analytical slices:
  - `core`
  - `strict`
- generated dedicated Phase F outputs in `reports/tables/`:
  - `v2_econometric_model_summary.csv`
  - `v2_econometric_key_coefficients.csv`
  - `v2_econometric_all_coefficients.csv`
  - `v2_econometric_sample_summary.csv`
- added Phase F tests in:
  - `tests/test_v2_econometric.py`
- verified the real-data econometric run completes successfully on the current V2 feature table
- smoke-checked the econometric runner with a synthetic Python harness after the recurring Windows temp-dir cleanup issue made standard temporary-directory teardown unreliable
- confirmed the current sample sizes used by the real-data Phase F layer:
  - `core` slice: `4142` rows, `294` CBSAs
  - `strict` slice: `1722` rows, `136` CBSAs
- confirmed the lagged-outcome versions materially raise fit, as expected:
  - `core_pooled_ols_no_lag R2 = 0.1424`
  - `core_pooled_ols_with_lag R2 = 0.9540`
  - `core_twfe_no_lag R2 = 0.9320`
  - `core_twfe_with_lag R2 = 0.9655`
  - `strict_twfe_no_lag R2 = 0.9475`
  - `strict_twfe_with_lag R2 = 0.9673`
- confirmed that key housing terms remain active in the FE layer on the current specification:
  - `permit_rate_per_1000_population_winsor_p01_p99` is positive and statistically significant in the current FE runs
  - `home_value_to_income_ratio_winsor_p01_p99` is negative in the current FE runs, and significant in the lagged FE specifications
  - `rent_to_income_ratio_winsor_p01_p99` stays positive in the current FE specifications, but its significance is weaker and more specification-sensitive than the permit term

Tasks:

1. Fit pooled OLS as a weak baseline.
2. Fit `two-way fixed effects`:
   - geography fixed effects
   - year fixed effects
3. Add clustered standard errors.
4. Check robustness with and without lagged outcomes.

Success criterion:

- a default specification that is clearly stronger than the V1 MVP

## Phase G: Event Study or Shock Layer

Status:

- completed

Completed how:

- added `src/v2_event_study.py` as the dedicated Phase G shock-screen and provisional event-study runner
- screened multiple common-event shock candidates directly on the current V2 `core` panel rather than forcing an arbitrary single design
- used a balanced `2018-2024` metro-year sample and a common `2022` event year
- defined treatment candidates using large `2019 -> 2022` changes in:
  - `rent_to_income_ratio`
  - `housing_cost_index`
  - `home_value_to_income_ratio`
  - `permit_rate_per_1000_population`
  - `unemployment_rate`
- generated dedicated Phase G outputs in `reports/tables/`:
  - `v2_shock_screen.csv`
  - `v2_event_study_summary.csv`
  - `v2_event_study_coefficients.csv`
  - `v2_event_study_sample.csv`
  - `v2_event_study_treatment_sample.csv`
- added Phase G tests in:
  - `tests/test_v2_event_study.py`
- verified the real-data shock screen and event-study runner complete successfully on the current V2 feature table
- smoke-checked the Phase G logic with a direct Python harness after the recurring Windows temporary-directory cleanup issue made teardown unreliable
- found that the best screened candidate on the current real panel is:
  - `rent_burden_surge`
- confirmed the current selected event-study sample shape:
  - `1470` rows
  - `210` CBSAs
  - `53` treated CBSAs
  - `157` control CBSAs
- reached the key methodological conclusion for the current MVP/V2 state:
  - the provisional event-study layer is feasible to run, but it is not yet persuasive enough to upgrade the project into a credible event-study story
- documented why the current selected candidate does not clear the bar:
  - pre-period coefficients are not statistically alarming, but they are similar in magnitude to post-period coefficients
  - post-period coefficients are also weak and not statistically significant in the current common-event design
  - this means the current shock screen is useful as a design probe, but not yet as a strong causal layer
- formal Phase G decision on the current data stack:
  - keep the project anchored on the Phase F fixed-effects baseline
  - treat the current event-study output as a documented exploratory layer rather than as the headline identification strategy

Tasks:

1. Identify a realistic housing-related shock:
   - zoning or rent policy
   - permits or supply shock
   - sharp affordability jump
2. Test whether treatment and control logic is feasible.
3. If feasible, implement an event-study design.

Success criterion:

- either a working event-study design
- or a documented decision to stay with the fixed-effects panel design only

## Phase H: Interpretation and Reporting

Status:

- completed

Completed how:

- updated `README.md` so the repository now clearly reads as a two-stage project:
  - `V1` state-year MVP
  - `V2` metro-year fixed-effects upgrade
- moved the portfolio framing away from "just a prediction pipeline" and toward a research-engineering narrative about improving identification strategy
- added a dedicated V2 workflow block to the README so the metro-year stack can be run end-to-end without reading the code first
- updated the README `Current Status` section to distinguish:
  - V1 state-year assets
  - V2 metro-year assets
- updated the README `Current Results` section so it now explains:
  - what V1 shows
  - what V2 adds
  - why the FE layer is the current headline result
  - why the event-study layer is exploratory rather than a clean causal claim
- expanded `reports/final_summary.md` from a narrow MVP note into a full project summary covering:
  - V1 baseline
  - V2 methodology upgrade
  - FE interpretation
  - event-study conclusion
  - portfolio framing
- made the final V2 narrative explicit:
  - the project is materially stronger than the original state-year MVP
  - the current best identification layer is the fixed-effects baseline
  - the current event-study implementation is useful as a design probe, but not yet strong enough to headline the project as a causal study
- completed the internal V2 execution narrative so the branch now documents the full path from Phase A through Phase H

Tasks:

1. Compare the V1 and V2 narratives.
2. Show what the finer geography adds.
3. Show what the fixed-effects design adds.
4. Update the README and portfolio framing.

Success criterion:

- V2 reads as a genuine methodological upgrade rather than just another round of scripts

## 7. What Counts as Success

Minimum success:

- a new metro/county panel is built
- `two-way fixed effects` are estimated
- the interpretation is stronger and cleaner than the state-year MVP

Good success:

- housing affordability pressure shows a stable negative association with fertility in FE specifications
- robustness checks are clean and interpretable

Great success:

- a credible public-shock event study is successfully implemented

## 8. What Not to Do First

- do not jump straight into a complex IV design
- do not add too many new sources at once
- do not build a dashboard before the panel and econometric core is stable
- do not move to individual microdata unless the metro-level design clearly fails the portfolio goal

## 9. Practical Starting Point

The original Phase A-H execution path has now been completed on the current branch.

The next operational step is:

1. either polish the branch for publication and README presentation
2. or design a true next-step causal layer with a better external shock or policy treatment source
3. or return to data quality work, especially county-outcome completeness, before making stronger causal claims
4. keep the current headline anchored on the FE baseline unless the event-study design improves materially
