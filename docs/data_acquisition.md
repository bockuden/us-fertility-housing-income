# Data Acquisition

Raw, interim, and processed datasets are deliberately ignored by Git. The active reproducible path is V3; V1 and V2 are historical/deferred and do not need to be downloaded to use the published package.

## V3: Public SIPP Primary PUF

1. Open the official [2024 SIPP release page](https://www.census.gov/programs-surveys/sipp/data/datasets/2024-data/2024.html).
2. Download the **primary public-use ZIP**.
3. Save it as `data/raw/sipp_2024_primary_puf.zip`.
4. Run the V3 commands in [running.md](running.md).

The current V3 code uses the primary ZIP only. The Census data dictionary, replicate weights, and longitudinal weights are useful future materials but are not required by the current pipeline.

Important limitation: the public SIPP fertility history releases a child's year of birth, not month. No additional public SIPP companion file fixes that monthly-timing limitation. See the [2024 SIPP User Guide](https://www2.census.gov/programs-surveys/sipp/tech-documentation/methodology/2024_SIPP_Users_Guide.pdf) and the [data dictionary page](https://www.census.gov/programs-surveys/sipp/tech-documentation/data-dictionaries/data-dictionaries-2024.html).

## V1 And V2: Historical Inputs

V1 and V2 remain in the source tree as prior research stages, but their output tables are not the active evidence package. Do not treat their old raw-data instructions as a required setup for V3.

If revisiting them, their former inputs were:

- V1: manual CDC WONDER state-year natality CSV at `data/raw/cdc_natality_state_year.csv` and `CENSUS_API_KEY` in `.env`.
- V2: an additional manual CDC WONDER county-year natality CSV at `data/raw/cdc_natality_county_year.csv`; CDC WONDER defaults to its latest year unless every target year is explicitly selected.
- V2 BPS files may be unavailable from some countries or networks. This is a source-access constraint, not a pipeline requirement for V3.

The legacy implementation details are preserved in `docs/v2_data_acquisition.md` and the source scripts.
