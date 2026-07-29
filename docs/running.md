# Running The Project

## Environment

The verified environment is Python 3.13. Create it and install the pinned dependencies:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

See [reproducibility.md](reproducibility.md) for dependency and verification details.

## Active V3 Pipeline

Before running V3, manually download the public SIPP primary ZIP to `data/raw/sipp_2024_primary_puf.zip` as described in [data_acquisition.md](data_acquisition.md). No Census API key is needed for this V3 input.

```powershell
.\.venv\Scripts\python.exe src/v3_download_data.py
.\.venv\Scripts\python.exe src/v3_clean_data.py
.\.venv\Scripts\python.exe src/v3_panel.py
.\.venv\Scripts\python.exe src/v3_econometric.py
.\.venv\Scripts\python.exe -m src.v3_event_study
.\.venv\Scripts\python.exe src/v3_publish_evidence.py
```

`v3_download_data.py` checks and reports input availability. The event-study module must be run with `-m` so that its package import resolves correctly.

The final command writes `reports/published/v3/`. To verify an existing package without rebuilding it:

```powershell
.\.venv\Scripts\python.exe src/v3_publish_evidence.py --verify
```

If GNU Make is available, `make report PYTHON=.venv/Scripts/python.exe` executes the same V3 build and publication path.

## Quality Checks

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
```

## Historical V1 And V2

V1 and V2 are not part of `make report` and are not required for the active V3 workflow. Their scripts remain available for research history, but their data acquisition is deferred because the necessary legacy inputs are not presently reproducible in this repository.
