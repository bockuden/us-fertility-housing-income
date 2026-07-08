# V2 Data Acquisition Status

This file is generated from the V2 source manifest and reports which raw inputs are already available locally.

| Source ID | Priority | Access | Geography | Raw file | Status | Years | Rows | Notes | URL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `natality_cdc_county` | `primary` | `manual_wonder` | `county_year_upstream` | `data/raw/cdc_natality_county_year.csv` | `pending_acquisition` | - | - | Expected V2 raw input is not present yet. Prepare cdc_natality_county_year.csv and rerun validation. | https://wonder.cdc.gov/natality-current.html |
| `cbsa_delineation_2023` | `primary` | `direct_download` | `county_to_cbsa` | `data/raw/census_cbsa_delineation_2023.csv` | `pending_acquisition` | - | - | Expected V2 raw input is not present yet. Prepare census_cbsa_delineation_2023.csv and rerun validation. | https://www.census.gov/programs-surveys/metro-micro/about/delineation-files.html |
| `acs_cbsa_1y` | `primary` | `api` | `metro_year` | `data/raw/acs_1y_cbsa_profile.csv` | `pending_acquisition` | - | - | Expected V2 raw input is not present yet. Prepare acs_1y_cbsa_profile.csv and rerun validation. | https://www.census.gov/data/developers/data-sets/acs-1year.html |
| `acs_cbsa_5y` | `fallback` | `api` | `metro_year` | `data/raw/acs_5y_cbsa_profile.csv` | `pending_acquisition` | - | - | Expected V2 raw input is not present yet. Prepare acs_5y_cbsa_profile.csv and rerun validation. | https://www.census.gov/data/developers/data-sets/acs-5year.html |
| `fhfa_hpi_metro` | `primary` | `direct_download` | `metro_year` | `data/raw/fhfa_hpi_metro.csv` | `pending_acquisition` | - | - | Expected V2 raw input is not present yet. Prepare fhfa_hpi_metro.csv and rerun validation. | https://www.fhfa.gov/data/hpi/datasets |
| `hud_fmr_metro` | `primary` | `api_or_download` | `metro_year` | `data/raw/hud_fmr_metro.csv` | `pending_acquisition` | - | - | Expected V2 raw input is not present yet. Prepare hud_fmr_metro.csv and rerun validation. | https://www.huduser.gov/portal/datasets/fmr.html |
| `census_bps_cbsa` | `primary` | `direct_download` | `metro_year` | `data/raw/census_bps_cbsa.csv` | `pending_acquisition` | - | - | Expected V2 raw input is not present yet. Prepare census_bps_cbsa.csv and rerun validation. | https://www.census.gov/construction/bps/index.html |
| `bls_laus_metro` | `primary` | `api_download` | `metro_year` | `data/raw/bls_laus_metro.csv` | `pending_acquisition` | - | - | Expected V2 raw input is not present yet. Prepare bls_laus_metro.csv and rerun validation. | https://www.bls.gov/lau/ |
| `bls_qcew_metro` | `supplemental` | `direct_download` | `metro_year` | `data/raw/bls_qcew_metro.csv` | `pending_acquisition` | - | - | Expected V2 raw input is not present yet. Prepare bls_qcew_metro.csv and rerun validation. | https://www.bls.gov/cew/ |
