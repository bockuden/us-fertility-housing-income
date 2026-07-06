# Data Acquisition

Raw data files are not committed to git. Recreate direct/API-supported sources with `make download`, and export any remaining manual sources into `data/raw/`.

| Source ID | Access | Raw file | URL | Description |
| --- | --- | --- | --- | --- |
| `natality_cdc` | manual_wonder | `data/raw/cdc_natality_state_year.csv` | https://wonder.cdc.gov/natality-current.html | CDC WONDER natality counts/rates by state/year |
| `acs_profile` | api | `data/raw/acs_state_profile.csv` | https://api.census.gov/data.html | ACS state profile housing/income/demographic variables |
| `bea_income` | api_download | `data/raw/bea_personal_income_state.csv` | https://www.bea.gov/data/income-saving/personal-income-by-state | BEA state personal income |
| `bls_laus` | api_download | `data/raw/bls_laus_state.csv` | https://www.bls.gov/lau/ | BLS state unemployment data |
