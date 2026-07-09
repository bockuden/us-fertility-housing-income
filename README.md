# US Fertility, Housing, and Income Drivers

This project builds a reproducible state-year panel for the United States to study whether fertility differences across states are associated with housing costs, housing structure, income, labour-market conditions, and demographic composition.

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

## Current Status

The current local pipeline has been run end-to-end on real raw inputs.

- `data/processed/us_state_year_panel.csv`: 918 state-year rows, 2007-2024, 50 states + DC.
- `data/processed/us_state_year_features.csv`: 918 rows, 54 columns.
- `model_ready_core` currently covers 510 rows for 2010-2019.

The usable modeling window is narrower than the raw natality window because:

- the current BLS public-API pull is cached at 2010-2019 after rate limiting;
- the current CDC export is missing `fertility_rate` values for 2021-2024.

## Current Results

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

## Outputs

Key local outputs:

- figures: `reports/figures/`
- model metrics: `reports/tables/model_metrics.csv`
- permutation importance: `reports/tables/permutation_importance.csv`
- housing ablation: `reports/tables/housing_ablation_metrics.csv`
- coefficient shift table: `reports/tables/income_housing_coefficient_shift.csv`
- short findings note: `reports/final_summary.md`

## Limitations

- This is a state-year associational MVP, not a causal design.
- The current modeling slice is effectively `2010-2019`, not the full raw period.
- `fertility_rate_lag1` dominates predictive performance, so incremental signal from structural covariates is harder to separate.
- Housing and income variables are correlated, so coefficient sign and size can move when the specification changes.

## Data Acquisition

The project expects raw files in `data/raw/`. These files are ignored by git.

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
