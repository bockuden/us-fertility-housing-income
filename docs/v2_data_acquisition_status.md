# V2 Data Acquisition Status

This file is generated from the V2 source manifest and reports the latest local acquisition state.

Notes:

- ACS uses `CENSUS_API_KEY` from `.env` when present.
- Some Census file-server downloads can still fail independently of the API key because they are not API endpoints.

| Source ID | Priority | Access | Geography | Raw file | Status | Years | Rows | Notes | URL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `natality_cdc_county` | `primary` | `manual_wonder` | `county_year_upstream` | `data/raw/cdc_natality_county_year.csv` | `pending_manual_export` | - | - | CDC WONDER county-year natality still requires a manual export into data/raw. | https://wonder.cdc.gov/natality-current.html |
| `cbsa_delineation_2023` | `primary` | `direct_download` | `county_to_cbsa` | `data/raw/census_cbsa_delineation_2023.csv` | `fallback_from_hud` | - | 1976 | Official Census delineation file was blocked in this environment; this local crosswalk is the provisional HUD-based fallback. | https://www.census.gov/programs-surveys/metro-micro/about/delineation-files.html |
| `acs_cbsa_1y` | `primary` | `api` | `metro_year` | `data/raw/acs_1y_cbsa_profile.csv` | `present_local_with_gap` | 2010-2024 | 5416 | Raw input is present locally. ACS 1-year does not include 2020 in the current local slice, which is consistent with the missing standard 2020 ACS 1-year release. | https://www.census.gov/data/developers/data-sets/acs-1year.html |
| `acs_cbsa_5y` | `fallback` | `api` | `metro_year` | `data/raw/acs_5y_cbsa_profile.csv` | `present_local` | 2010-2024 | 5808 | Raw input is present locally and ready for V2 cleaning/merge work. | https://www.census.gov/data/developers/data-sets/acs-5year.html |
| `fhfa_hpi_metro` | `primary` | `direct_download` | `metro_year` | `data/raw/fhfa_hpi_metro.csv` | `present_local` | 2010-2024 | 6150 | Raw input is present locally and ready for V2 cleaning/merge work. | https://www.fhfa.gov/data/hpi/datasets |
| `hud_fmr_metro` | `primary` | `api_or_download` | `metro_year` | `data/raw/hud_fmr_metro.csv` | `present_local` | 2010-2024 | 8870 | Raw input is present locally and ready for V2 cleaning/merge work. | https://www.huduser.gov/portal/datasets/fmr.html |
| `census_bps_cbsa` | `primary` | `direct_download` | `metro_year` | `data/raw/census_bps_cbsa.csv` | `blocked_in_environment` | - | - | Census BPS direct files are currently blocked by the Census file server in this environment (HTTP 403). | https://www.census.gov/construction/bps/index.html |
| `bls_laus_metro` | `primary` | `api_download` | `metro_year` | `data/raw/bls_laus_metro.csv` | `blocked_in_environment` | - | - | BLS LAUS API hit the unauthenticated daily threshold in this environment. Add `BLS_API_KEY` to .env or rerun on a fresh quota window. | https://www.bls.gov/lau/ |
| `bls_qcew_metro` | `supplemental` | `direct_download` | `metro_year` | `data/raw/bls_qcew_metro.csv` | `blocked_in_environment` | - | - | BLS QCEW acquisition is deferred for now because the first V2 panel does not require it and the direct file path still needs a stable loader. | https://www.bls.gov/cew/ |
