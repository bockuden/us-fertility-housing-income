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

## Reproducible Workflow

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe src/download_data.py
.venv\Scripts\python.exe src/clean_data.py --source all
.venv\Scripts\python.exe src/merge_data.py
.venv\Scripts\python.exe src/features.py
.venv\Scripts\python.exe -m pytest tests
```

Raw data files are ignored by git. The repository tracks source manifests, contracts, cleaning/merge/feature code, tests, and reports.
