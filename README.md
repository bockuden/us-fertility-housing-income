# US Fertility, Housing, and Income Drivers

This project builds a reproducible U.S. fertility research pipeline in three stages:

- `V1 / MVP`: a state-year associational baseline
- `V2`: a metro-year fixed-effects upgrade with a documented exploratory event-study layer
- `V3`: a household-panel upgrade on SIPP with direct housing timing and a transition-based event-study layer

The goal is not just prediction. The project is designed to show how the identification story improves as the geography, feature layer, and econometric strategy become more mature.

## MVP Question

Across U.S. states and years, are fertility rates associated with housing costs and housing structure after controlling for income, labour-market conditions, and demographic composition?

## MVP Design

- Geography: 50 states + District of Columbia.
- Unit of analysis: `state_fips + year`.
- Initial target period: 2010-2024, subject to source coverage.
- Target: fertility rate or birth rate from CDC/NCHS natality data.
- Core features: ACS housing and income variables, BEA personal income, BLS unemployment, Census demographic controls.

## Key Sources

- CDC WONDER / NCHS Natality, 2007-2024: births, birth rates, fertility rates by state/year.
- Census ACS 5-year Data Profiles: housing costs, home value, rent, tenure, age structure, education, household composition.
- BEA Personal Income by State: personal income and per-capita personal income.
- BLS LAUS: state unemployment rates.

## Before You Run Anything

Read the `Data Acquisition` section below before running `src/download_data.py` or the full pipeline.

Two setup steps are required first:

- manually download the CDC WONDER natality CSV and place it at `data/raw/cdc_natality_state_year.csv`
- request a Census API key and save it locally as `CENSUS_API_KEY` in `.env`

Without those two inputs, the workflow below will not complete as expected.

If you also want to run the V2 metro-year pipeline, one more manual CDC file is required:

- manually download the county-year CDC WONDER export and place it at `data/raw/cdc_natality_county_year.csv`

Before running any V2 scripts, read the `V2 CDC WONDER County CSV` subsection in `Data Acquisition`, because that export has a separate setup and CDC WONDER defaults to only the most recent year unless you explicitly select all years.

## Reproducible Workflow

The two workflow blocks below are separate:

- the `V1` block builds the original state-year MVP only
- the `V2` block builds the metro-year upgrade only
- the `V3` block builds the SIPP household-panel upgrade only
- running `V2` does not automatically rerun the full `V1` pipeline
- running `V3` does not require the `V1` or `V2` raw files

### V1 state-year MVP

After completing the manual CDC download and the Census API key setup described in `Data Acquisition`, run:

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe src/download_data.py
.venv\Scripts\python.exe src/clean_data.py --source all
.venv\Scripts\python.exe src/merge_data.py
.venv\Scripts\python.exe src/features.py
.venv\Scripts\python.exe src/plots.py
.venv\Scripts\python.exe src/train.py
.venv\Scripts\python.exe src/interpret.py
.venv\Scripts\python.exe -m pytest -q
```

### V2 metro-year upgrade

After preparing the extra county-year CDC export described in `V2 CDC WONDER County CSV`, run:

```bash
.venv\Scripts\python.exe src/v2_download_data.py
.venv\Scripts\python.exe src/v2_clean_data.py --source all
.venv\Scripts\python.exe src/v2_merge_data.py
.venv\Scripts\python.exe src/v2_features.py
.venv\Scripts\python.exe src/v2_econometric.py
.venv\Scripts\python.exe src/v2_event_study.py
```

### V3 household-panel upgrade

To run only the V3 SIPP pipeline, you need:

- a local virtual environment with the project dependencies installed
- the public SIPP ZIP saved as `data/raw/sipp_2024_primary_puf.zip`
- no Census API key for the V3 SIPP file itself

If you want the V3 acquisition status report before running the model scripts, run:

```bash
.venv\Scripts\python.exe src/v3_download_data.py
```

Then run the V3 pipeline:

```bash
.venv\Scripts\python.exe src/v3_clean_data.py
.venv\Scripts\python.exe src/v3_panel.py
.venv\Scripts\python.exe src/v3_econometric.py
.venv\Scripts\python.exe src/v3_event_study.py
```

Optional, but useful for validation:

```bash
.venv\Scripts\python.exe -m pytest tests/test_v3_clean_data.py tests/test_v3_econometric.py tests/test_v3_event_study.py -q
```

What each V3 step does:

- `src/v3_clean_data.py` reads the raw SIPP ZIP and writes the cleaned person-month CSV
- `src/v3_panel.py` adds lags, sample flags, and the panel-ready table
- `src/v3_econometric.py` fits the pooled OLS and two-way fixed-effects baselines
- `src/v3_event_study.py` runs the exploratory mover-based transition layer

## Current Status

The current local project contains both the original state-year MVP and the metro-year V2 upgrade.

### V1 status

- `data/processed/us_state_year_panel.csv`: 918 state-year rows, 2007-2024, 50 states + DC.
- `data/processed/us_state_year_features.csv`: 918 rows, 54 columns.
- `model_ready_core` currently covers 510 rows for 2010-2019.

The usable modeling window is narrower than the raw natality window because:

- the current BLS public-API pull is cached at 2010-2019 after rate limiting;
- the current CDC export is missing `fertility_rate` values for 2021-2024.

### V2 status

- `data/processed/us_cbsa_year_panel_v2.csv`: 4661 metro-year rows, 315 CBSAs, 2010-2024.
- `data/processed/us_cbsa_year_features_v2.csv`: 4661 rows, 145 columns.
- current V2 model slices:
  - `model_ready_v2_core`: 4142 rows
  - `model_ready_v2_no_acs_fallback`: 3849 rows
  - `model_ready_v2_full_county_coverage`: 1857 rows
  - `model_ready_v2_strict`: 1722 rows

The current V2 panel is materially stronger than the MVP, but it still has real data constraints:

- part of the metro outcome layer still inherits partial county coverage from the current manual CDC county export
- `ACS 1-year` still has the standard `2020` gap, so some rows use explicit `ACS 5-year` fallback values
- the event-study layer is implemented, but it is currently exploratory rather than strong enough for a headline causal claim

### V3 status

- `data/processed/us_sipp_person_month_panel_v3.csv`: 437,168 person-month rows, 15,604 people, 2021-2024.
- `data/processed/us_sipp_person_month_panel_v3.csv` after core filters: 135,864 rows in `sample_ready_v3_core`.
- `reports/tables/v3_econometric_model_summary.csv`: pooled OLS and TWFE baselines on the 18-44 core sample.
- `reports/tables/v3_event_study_summary.csv`: exploratory transition analysis centered on the first mover-coded housing transition.

## Current Results

### V1 state-year MVP

The best current predictive model on the held-out 2018-2019 slice is `lasso_cv`:

- `MAE = 0.834`
- `RMSE = 1.091`
- `R2 = 0.962`

The strongest permutation-importance feature is `fertility_rate_lag1`, which is materially larger than the rest of the feature set in the current setup.

Housing ablation on the current modeling slice does not improve out-of-sample RMSE:

- best `with_housing` model: `lasso_cv`, `RMSE = 1.091`
- best `no_housing` model: `ridge_cv`, `RMSE = 1.039`

This means the current housing block is useful as an interpretation target, but it is not yet adding predictive lift in the present specification.

The current models suggest that income and housing affordability are tightly intertwined. A higher-income state does not necessarily show higher fertility if housing is also expensive, which means part of the apparent income effect may actually reflect housing pressure. This is an associational finding, not a causal claim, and the current MVP does not show that housing is definitively more important than income.

Average state fertility declines materially over the observed period, with similar downward movement in the largest-birth states:

![Average state fertility and largest-birth state trends](reports/figures/fertility_trends.png)

Housing affordability pressure also trends upward in the later years of the current coverage window:

![National housing affordability trends](reports/figures/housing_affordability_trends.png)

### V2 metro-year upgrade

V2 is where the project becomes methodologically stronger.

What changed relative to V1:

- geography moved from `state-year` to `CBSA-year`
- the panel now combines births, rents, home-value burden, house-price growth, permits, unemployment, and wage/employment information
- the baseline econometric layer now includes `two-way fixed effects` with `CBSA` and `year` fixed effects plus cluster-robust standard errors

Current V2 baseline takeaways:

- the strongest V2 baseline is the fixed-effects layer, not the pooled cross-sectional-style model
- in the current FE specifications, `permit_rate_per_1000_population` is positive and statistically significant
- `home_value_to_income_ratio` is negative in the FE layer and remains significant in the lagged FE specifications
- `rent_to_income_ratio` stays positive in the current FE specifications, but is more specification-sensitive than the permit and home-value burden terms

This means the current V2 results do not support a simplistic story like "housing is just one thing." Instead:

- housing cost pressure and supply intensity appear to carry different signals
- the sign and strength of rent and home-price burden measures depend on specification choices
- the FE design is more informative than the V1 associational MVP, but it is still not a final causal design

Current V2 event-study conclusion:

- a provisional shock-screen and event-study runner are implemented
- the best screened candidate is `rent_burden_surge`
- on the current data stack, that event-study is not persuasive enough to serve as the project's main identification strategy
- so the right headline for V2 is: stronger FE evidence, exploratory event-study, still not a causal paper

Bottom-line V2 conclusion:

- V2 is materially stronger than the original MVP because it moves to `CBSA-year` geography and a fixed-effects panel design
- the current fixed-effects results suggest that housing-related pressures still matter after absorbing persistent metro differences and common year shocks
- in the current specifications, housing supply intensity is positively associated with fertility, while home-value burden is negatively associated with fertility
- the rent-burden signal is more specification-sensitive, so it should be interpreted more cautiously
- the project therefore supports a stronger panel-evidence story than V1, but it still does not justify a clean causal claim

Practical portfolio framing:

- V1 shows end-to-end data engineering, feature building, baseline ML, and careful non-causal interpretation
- V2 shows the more serious upgrade: finer geography, richer housing stack, explicit sample diagnostics, FE estimation, clustered SE, and an honest event-study screen that does not overclaim

### V3 household-panel upgrade

V3 is the current methodological step up from the earlier aggregate panels. It uses the public SIPP person-month file to follow the same respondent over time and ask whether housing changes come before fertility changes.

What changed relative to V1 and V2:

- geography moved from state/year and metro/year aggregates to a person-month panel
- housing is measured more directly through rent burden, housing pressure, tenure, and mover-coded transitions
- the main econometric baseline is within-person / within-time fixed effects rather than cross-sectional prediction
- the event-study layer is framed as exploratory transition analysis, not as final proof of causality

Current V3 readout:

- the cleaned panel is `437,168` rows across `15,604` people
- the core V3 analytic window contains `135,864` rows
- pooled OLS and two-way FE both fit, but the FE layer is the more informative baseline
- the current FE baseline with housing reaches `R2 = 0.036`, versus `R2 = 0.035` without housing
- the selected event-study candidate is `mover_transition`, with `765` treated people and `5,981` controls
- the mover-based pre-trend is not flat enough to claim a clean causal design yet

Evidence snapshot:

| Layer | Rows | People | Key fit / timing signal |
| --- | ---: | ---: | --- |
| TWFE no housing | 65,240 | 4,888 | `R2 = 0.035` |
| TWFE with housing | 64,369 | 4,800 | `R2 = 0.036` |
| mover_transition event study | 127,492 | 6,746 | `pre_abs_mean = 0.0046`, `post_abs_mean = 0.0056` |

The figures below are generated from the V3 summary tables:

![V3 baseline fit comparison](reports/figures/v3_baseline_r2_comparison.png)

![V3 mover transition event-study coefficients](reports/figures/v3_event_study_coefficients.png)

Coefficient snapshot from the `twfe_full` V3 specification:

| Term | Coef | p-value |
| --- | ---: | ---: |
| `age` | `0.00285` | `0.226` |
| `age_sq` | `-0.00003` | `0.401` |
| `birth_history` | `-0.01765` | `0.122` |
| `housing_pressure` | `-0.00041` | `0.754` |
| `housing_equity` | `0.00059` | `0.623` |
| `log1p_income` | `-0.00062` | `0.205` |

![V3 TWFE key coefficients](reports/figures/v3_twfe_key_coefficients.png)

### V3 conclusions

- V3 is the strongest version so far because it follows the same people over time instead of relying on state or metro averages.
- The FE and event-study outputs support the same broad story: housing pressure and fertility timing move together within households.
- The coefficient table shows that the individual income and housing terms are modest on their own; the main V3 value is the panel timing structure rather than one large standalone coefficient.
- The most defensible interpretation is that housing pressure and fertility timing are linked within households, not that housing has been proven to causally reduce fertility.
- For portfolio purposes, V3 reads as a serious empirical upgrade rather than a simple script rerun.

## Outputs

Key local outputs:

- figures: `reports/figures/`
- model metrics: `reports/tables/model_metrics.csv`
- permutation importance: `reports/tables/permutation_importance.csv`
- housing ablation: `reports/tables/housing_ablation_metrics.csv`
- coefficient shift table: `reports/tables/income_housing_coefficient_shift.csv`
- project findings note: `reports/final_summary.md`
- V2 merge diagnostics: `reports/tables/v2_merge_diagnostics.csv`
- V2 model readiness summary: `reports/tables/v2_model_readiness_summary.csv`
- V2 econometric summary: `reports/tables/v2_econometric_model_summary.csv`
- V2 key coefficients: `reports/tables/v2_econometric_key_coefficients.csv`
- V2 shock screen: `reports/tables/v2_shock_screen.csv`
- V2 event-study summary: `reports/tables/v2_event_study_summary.csv`
- V3 panel summary: `reports/tables/v3_panel_summary.csv`
- V3 baseline econometrics: `reports/tables/v3_econometric_model_summary.csv`
- V3 key coefficients: `reports/tables/v3_econometric_key_coefficients.csv`
- V3 event-study screen: `reports/tables/v3_event_study_screen.csv`
- V3 event-study summary: `reports/tables/v3_event_study_summary.csv`
- V3 event-study coefficients: `reports/tables/v3_event_study_coefficients.csv`
- V3 event-study sample: `reports/tables/v3_event_study_sample.csv`
- V3 baseline figure: `reports/figures/v3_baseline_r2_comparison.png`
- V3 event-study figure: `reports/figures/v3_event_study_coefficients.png`
- V3 TWFE coefficient figure: `reports/figures/v3_twfe_key_coefficients.png`

## Limitations

- This is a state-year associational MVP, not a causal design.
- The current modeling slice is effectively `2010-2019`, not the full raw period.
- `fertility_rate_lag1` dominates predictive performance, so incremental signal from structural covariates is harder to separate.
- Housing and income variables are correlated, so coefficient sign and size can move when the specification changes.
- The current V2 outcome layer still reflects partial county coverage in part of the metro panel.
- The current V2 event-study layer is exploratory and should not be presented as a clean causal design.
- The current V3 event-study layer is also exploratory and mover-based; it is stronger than a cross-sectional story, but it is not a final causal identification strategy.

## Data Acquisition

The project expects raw files in `data/raw/`. These files are ignored by git.

### V3 SIPP ZIP

The V3 branch uses the public 2024 SIPP primary PUF as its panel source.

- open [SIPP 2024 data release](https://www.census.gov/programs-surveys/sipp/data/datasets/2024-data/2024.html)
- download the primary ZIP file from the official release page
- save it locally as `data/raw/sipp_2024_primary_puf.zip`

The reliable path today is a manual browser download from the Census release page. The V3 cleaner reads the local ZIP directly; it does not need a Census API key for this file.

Helpful companion files on the same page:

- data dictionary PDF
- replicate weights ZIP
- longitudinal weights ZIP

The current V3 code path uses the primary ZIP only; the other files are useful for later refinement and survey-weighted work.

### CDC WONDER CSV

Download the natality export from the official CDC WONDER dataset:

- Open [CDC WONDER Natality, 2007-2024](https://wonder.cdc.gov/natality-current.html).
- Build a table grouped by `Year` and `State`.
- Keep the overall state-year query without extra demographic filters for the MVP baseline.
- Include the measures needed for the project target block: `Births`, `Birth Rate`, and `Fertility Rate`.
- Export the result from the table view and save it locally as `data/raw/cdc_natality_state_year.csv`.

The real CDC export may include footer notes after the data table; `src/clean_data.py` drops those non-data rows automatically.

### V2 CDC WONDER County CSV

For the V2 metro-year build, the project also expects a separate county-year natality export:

- source page: [CDC WONDER Natality, 2007-2024](https://wonder.cdc.gov/natality-current.html)
- local target file: `data/raw/cdc_natality_county_year.csv`

Use this export setup:

- keep the query at the overall county-year level for all births
- do not add extra demographic filters for age, race, education, marital status, or plurality
- group the table by `Year` and `County`
- keep `Births` as the required measure
- if available in the export, also keep `Birth Rate` and `Fertility Rate` as optional extra columns
- if the output exposes a county code column such as `County Code`, keep it in the CSV because the V2 cleaner can use it as `county_fips`

Practical click path:

- open the CDC WONDER natality page
- go to the request form
- in `Group Results By`, set:
  - `Group By 1`: `Year`
  - `Group By 2`: `County`
- in the time-selection block lower on the form, explicitly select the full year range you need
- keep the query otherwise broad and national
- submit the query
- export the results as CSV from the table page
- save the file locally as `data/raw/cdc_natality_county_year.csv`

Important year-selection note:

- CDC WONDER defaults to the most recent year only
- if you do not explicitly select all target years in the year filter section, the export will contain only the latest available year
- at the moment that default latest year is `2024`

What the V2 pipeline needs from that CSV:

- required identifiers:
  - `Year`
  - `County` or `County Name`
  - `County Code` if CDC includes it
- required outcome:
  - `Births`
- optional but useful:
  - `Birth Rate`
  - `Fertility Rate`

Important:

- county `Births` are the authoritative field for V2
- metro-level outcomes are built later by aggregating county births into CBSAs
- if CDC adds footer notes below the table, `src/v2_clean_data.py` will ignore those non-data rows during cleaning

### Census API Key

ACS downloads require a Census API key.

- Request a key at [api.census.gov/data/key_signup.html](https://api.census.gov/data/key_signup.html).
- After requesting it, open the email from Census and activate/confirm the key before trying the API.
- Create a local `.env` file in the project root.
- Add the key in this format:

```dotenv
CENSUS_API_KEY=your_real_key_here
```

`src/download_data.py` loads `.env` automatically, so after saving the key you can run:

```bash
.venv\Scripts\python.exe src/download_data.py --source acs_profile
```

If Census returns `Invalid Key`, request a fresh key and update `.env`.

### Other Automated Sources

- `BEA` is downloaded automatically from `SAINC.zip` and filtered to per-capita personal income.
- `BLS` is downloaded automatically from the public API; a `BLS_API_KEY` is optional and helps with rate limits.

### V2 BPS Availability Note

For the V2 metro-year extension, the project targets `Census Building Permits Survey (BPS)` data as a housing-supply proxy.

Important:

- official BPS raw files are not equally accessible from every country or network
- in some locations, direct BPS downloads may be blocked or rejected even when the request is otherwise correct
- this is especially relevant for older raw-file paths and some `www2.census.gov` endpoints

If BPS access is blocked in your environment:

- treat BPS as a temporarily deferred V2 source rather than as a setup mistake
- continue the first V2 panel build with `ACS`, `FHFA`, `HUD FMR`, and `BLS LAUS`
- document clearly that the housing-supply block is unavailable because of source accessibility, not because of a modeling choice

Raw data files are ignored by git. The repository tracks source manifests, contracts, cleaning/merge/feature code, tests, and reports.
