# V2 Data Acquisition Plan

This file records the intended acquisition path for the V2 metro-year source stack. It is a planning document for Phase B, not a status report of completed downloads.

## Expected Environment Variables

- `CENSUS_API_KEY` for ACS API access
- `HUD_API_TOKEN` if the HUD FMR API route is used
- `BLS_API_KEY` is optional and may help with rate limits

## Planned Source Stack

| Source ID | Role | Access | Raw file | Geography | Primary/Fallback | URL |
| --- | --- | --- | --- | --- | --- | --- |
| `natality_cdc_county` | outcome | `manual_wonder` | `data/raw/cdc_natality_county_year.csv` | county-year upstream, aggregated to metro-year | primary | https://wonder.cdc.gov/natality-current.html |
| `cbsa_delineation_2023` | geography_crosswalk | `direct_download` | `data/raw/census_cbsa_delineation_2023.csv` | county-to-CBSA | primary | https://www.census.gov/programs-surveys/metro-micro/about/delineation-files.html |
| `acs_cbsa_1y` | income_demographics | `api` | `data/raw/acs_1y_cbsa_profile.csv` | metro-year | primary | https://www.census.gov/data/developers/data-sets/acs-1year.html |
| `acs_cbsa_5y` | income_demographics | `api` | `data/raw/acs_5y_cbsa_profile.csv` | metro-year | fallback | https://www.census.gov/data/developers/data-sets/acs-5year.html |
| `fhfa_hpi_metro` | housing_prices | `direct_download` | `data/raw/fhfa_hpi_metro.csv` | metro-year | primary | https://www.fhfa.gov/data/hpi/datasets |
| `hud_fmr_metro` | rents | `api_or_download` | `data/raw/hud_fmr_metro.csv` | metro-year / HUD metro market area | primary | https://www.huduser.gov/portal/datasets/fmr.html |
| `census_bps_cbsa` | housing_supply | `direct_download` | `data/raw/census_bps_cbsa.csv` | metro-year | primary | https://www.census.gov/construction/bps/index.html |
| `bls_laus_metro` | unemployment | `api_download` | `data/raw/bls_laus_metro.csv` | metro-year | primary | https://www.bls.gov/lau/ |
| `bls_qcew_metro` | employment_wages | `direct_download` | `data/raw/bls_qcew_metro.csv` | metro-year | supplemental | https://www.bls.gov/cew/ |

## Planned Acquisition Rules

### Outcome

The first V2 build will continue to rely on CDC WONDER for natality counts, but the export granularity changes from state-year to county-year.

Required output:

- one county-year births table

Important:

- metro-level natality will be built by aggregation after crosswalking counties to CBSAs
- county rates, if exported, are not the authoritative aggregated outcome

### Geography

Download a single official delineation vintage and freeze it for the first V2 panel.

Required output:

- one county-to-CBSA crosswalk file aligned to the July 2023 delineations

### ACS

Primary path:

- ACS 1-year API by metropolitan statistical area

Fallback path:

- ACS 5-year API by metropolitan statistical area

Important:

- ACS 5-year should only be used with explicit fallback flags

### FHFA

Preferred path:

- use metro/division HPI source files directly from FHFA datasets

Important:

- county developmental HPI is intentionally excluded from the first V2 build

### HUD FMR

Preferred path:

- use the HUD FMR API if tokenized access is straightforward

Fallback path:

- use downloadable annual FMR tables

Important:

- preserve raw HUD area identifiers because some HUD market areas are not a one-to-one CBSA match

### Census BPS

Preferred path:

- direct annual CBSA-level permit data

### BLS LAUS

Preferred path:

- metro unemployment data from the official LAUS data pipeline

### BLS QCEW

Preferred path:

- annual or quarterly downloadable metro-level employment and wage files

Important:

- any quarterly raw data must later document annualization rules

## Phase B Deliverable

Phase B is complete when:

- the V2 raw file list is fixed
- the canonical geographic key is fixed
- the county-to-CBSA crosswalk rule is fixed
- primary versus fallback sources are explicitly documented
