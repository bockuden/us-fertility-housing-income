# Data Acquisition

Raw data files are not committed to git. This file summarizes the latest local acquisition attempt.

Last acquisition run date: 2026-07-07

Environment variables:

- `CENSUS_API_KEY` is required for ACS downloads.
- `BLS_API_KEY` is optional for BLS and can raise rate limits if present.

| Source ID | Access | Raw file | Status | Years | Rows | Notes | URL |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `natality_cdc` | manual_wonder | `data/raw/cdc_natality_state_year.csv` | `present_manual` | - | 1003 | Manual CDC WONDER export already present locally. | https://wonder.cdc.gov/natality-current.html |
| `acs_profile` | api | `data/raw/acs_state_profile.csv` | `downloaded` | 2010-2024 | 765 | Downloaded ACS state-year panel via Census ACS 5-year API. | https://api.census.gov/data.html |
| `bea_income` | api_download | `data/raw/bea_personal_income_state.csv` | `downloaded` | 2010-2024 | 765 | Downloaded BEA SAINC.zip and reshaped LineCode 30 into state-year format. | https://apps.bea.gov/regional/zip/SAINC.zip |
| `bls_laus` | api_download | `data/raw/bls_laus_state.csv` | `cached_after_rate_limit` | 2010-2019 | 510 | BLS API daily threshold was reached; using the existing local raw file. Add BLS_API_KEY or rerun later to refresh/extend coverage. | https://api.bls.gov/publicAPI/v2/timeseries/data/ |

Manual note for CDC WONDER:

- Export the natality state-year query as CSV into `data/raw/cdc_natality_state_year.csv` and rerun `make download`.

Machine-readable provenance is stored locally in `data/raw/source_provenance.json`.
