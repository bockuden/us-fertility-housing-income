# V3 Phase C: Cleaning and Panel Construction Pipeline

This document records the first coding pass for V3 Phase C.

## Intended Run Order

1. Download the public SIPP primary ZIP from the official Census SIPP 2024 release page and place it at `data/raw/sipp_2024_primary_puf.zip`.
2. If the raw column names need explicit renaming, copy `docs/v3_sipp_column_map_template.csv` to `docs/v3_sipp_column_map.csv` and fill in the source columns.
3. Run `src/v3_clean_data.py` to normalize the raw SIPP table into `data/interim/sipp_2024_person_month_clean.csv`.
4. Run `src/v3_panel.py` to build `data/processed/us_sipp_person_month_panel_v3.csv`.
5. Inspect `reports/tables/v3_cleaning_summary.csv` and `reports/tables/v3_panel_summary.csv`.

## Current Implementation Notes

- The cleaning script uses a flexible alias-based column resolver so the first pass can run even if the exact raw field names are still being confirmed.
- The cleaner reads only the relevant SIPP columns from the ZIP so the full raw file does not need to be loaded into memory.
- The panel builder adds lag columns and a first-pass `birth_next_period` label.
- The first sample-ready flag is `sample_ready_v3_core`.
- The code is intentionally conservative about required keys: `person_id`, `year`, and `month`.

## Open Issues

1. Confirm the exact public SIPP column names from the raw file.
2. Verify whether the raw file is pipe-delimited text, CSV, or another tabular format.
3. Decide if the first cleaned panel should keep a fallback annual mode or stay monthly only.
4. Confirm the best fertility indicator in the public file before Phase D modeling.
