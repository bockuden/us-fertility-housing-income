# U.S. Fertility, Housing, and Income

Reproducible public-data research on the relationship between housing conditions and fertility in the United States.

The active study is **V3**, built on the public Survey of Income and Program Participation (SIPP) person-month file. Earlier V1 state-year and V2 metro-year work remains in the repository as historical, deferred research: its raw-data constraints prevent a currently reproducible rebuild.

## Research Question

Are housing conditions and fertility related after accounting for income and demographic differences, and can public longitudinal data support a within-person causal design?

## Executive Summary

V3 creates a 2021-2024 SIPP person-month panel with 437,168 rows and 36,915 distinct people. Its female age 18-44 analytical sample has 61,248 observed person-months across 5,656 people.

The available public SIPP fertility history records a child's **birth year**, not birth month. Mapping that annual field onto a person-month panel creates an outcome with zero within-person variation: 880 marked events, but zero people whose outcome changes over time. As a result, person fixed effects and event-study models are correctly reported as **not estimable**, rather than presented as zero effects.

The remaining pooled OLS models are descriptive associations only. Adding the current housing block changes R-squared from 0.0421 to 0.0422, which is not evidence of a causal housing effect.

![V3 pooled descriptive model fit](reports/published/v3/v3_pooled_model_fit.png)

## Published Evidence

The committed [V3 evidence package](reports/published/v3/) contains aggregate tables only, a figure, and a SHA-256 manifest. It deliberately excludes raw and person-level SIPP records.

| Evidence | What it shows |
| --- | --- |
| [Panel summary](reports/published/v3/v3_panel_summary.csv) | Coverage of the cleaned person-month panel |
| [Pooled model summary](reports/published/v3/v3_pooled_model_summary.csv) | Descriptive OLS fit with and without housing variables |
| [Identification diagnostics](reports/published/v3/v3_identification_diagnostics.csv) | Why TWFE is `not_estimable` |
| [Event-study feasibility](reports/published/v3/v3_event_study_feasibility.csv) | Why the public outcome cannot support an event study |
| [Manifest](reports/published/v3/manifest.json) | File hashes and provenance metadata |

## Scope And Limits

- V3 is a reproducible descriptive SIPP analysis, not causal evidence that housing changes fertility.
- Public SIPP birth timing prevents the intended within-person design. Restricted-use SIPP or a different longitudinal outcome source would be required for that question.
- V1 and V2 are retained for code and research-history context, but are not the current headline results.

## Quick Start

Use Python 3.13 and follow the complete [running guide](docs/running.md). The short path for V3 is:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Download the public SIPP primary ZIP manually into data/raw/ first.
.\.venv\Scripts\python.exe src/v3_clean_data.py
.\.venv\Scripts\python.exe src/v3_panel.py
.\.venv\Scripts\python.exe src/v3_econometric.py
.\.venv\Scripts\python.exe -m src.v3_event_study
.\.venv\Scripts\python.exe src/v3_publish_evidence.py
```

Run `make report` to rebuild the same V3 evidence package after the local SIPP input has been prepared.

## Documentation

- [Run the project](docs/running.md)
- [Acquire data](docs/data_acquisition.md)
- [Reproducible Python environment](docs/reproducibility.md)
- [V3 SIPP study](docs/studies/v3_sipp_panel.md)
- [V1 state-year history](docs/studies/v1_state_year.md)
- [V2 metro-year history](docs/studies/v2_metro_year.md)

## Project Layout

```text
src/                 Data preparation, estimation, and publishing scripts
tests/               Regression and reproducibility tests
reports/published/   Committed aggregate evidence packages
data/                Local-only raw, interim, and processed data
docs/                Running guides and study notes
```

## Verification

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe src/v3_publish_evidence.py --verify
```
