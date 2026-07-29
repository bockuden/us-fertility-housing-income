# Running The Project

## Environment

The verified environment is Python 3.13. Create it and install the pinned dependencies:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e .
```

See [reproducibility.md](reproducibility.md) for dependency and verification details.

## Active V3 Pipeline

Before running V3, manually download the public SIPP primary ZIP to `data/raw/sipp_2024_primary_puf.zip` as described in [data_acquisition.md](data_acquisition.md). No Census API key is needed for this V3 input.

```powershell
.\.venv\Scripts\python.exe -m fertility_housing data status --study v3
.\.venv\Scripts\python.exe -m fertility_housing run --study v3
```

`run --study v3` executes cleaning, panel construction, descriptive econometrics, the event-study feasibility check, and evidence publication. To preview or run a subset:

```powershell
.\.venv\Scripts\python.exe -m fertility_housing run --study v3 --dry-run
.\.venv\Scripts\python.exe -m fertility_housing run --study v3 --steps clean,panel
```

The earlier `src/v3_*.py` scripts remain supported as compatibility wrappers. Their outputs are deliberately the same as the CLI outputs.

After the editable installation, the equivalent console command is `fertility-housing`.

The final command writes `reports/published/v3/`. To verify an existing package without rebuilding it:

```powershell
.\.venv\Scripts\python.exe -m fertility_housing report --study v3 --verify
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
