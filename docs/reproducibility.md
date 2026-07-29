# Reproducible Python Environment

The verified environment targets Python 3.13. The compatibility installer
automatically applies the exact pins in `constraints-py313.txt`.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e .
```

Verify the environment before running a pipeline:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
```

`pyproject.toml` declares the direct runtime and development dependencies.
`constraints-py313.txt` pins the complete tested dependency set. When updating a
dependency, update the declaration and compatibility requirements together,
regenerate or review the Python 3.13 constraints, then run the dependency
consistency tests and the full verification commands above.

The editable installation exposes the `fertility-housing` console command and
keeps it aligned with the checked-out active V3 pipeline.
