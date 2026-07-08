"""Download or validate raw USA source exports for the MVP pipeline."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ACS_DATASET_TEMPLATE = "https://api.census.gov/data/{year}/acs/acs5"
BEA_SAINC_ZIP_URL = "https://apps.bea.gov/regional/zip/SAINC.zip"
BLS_TIMESERIES_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"

ACS_VARS = {
    "median_household_income": "B19013_001E",
    "median_gross_rent": "B25064_001E",
    "median_home_value": "B25077_001E",
    "total_population": "B01003_001E",
}
ACS_FEMALE_15_44_VARS = (
    "B01001_030E",
    "B01001_031E",
    "B01001_032E",
    "B01001_033E",
    "B01001_034E",
    "B01001_035E",
    "B01001_036E",
    "B01001_037E",
    "B01001_038E",
)


@dataclass(frozen=True)
class Source:
    source_id: str
    raw_file: Path
    access: str
    url: str
    description: str


@dataclass
class DownloadResult:
    source_id: str
    raw_file: str
    access: str
    url: str
    status: str
    message: str
    row_count: int | None = None
    min_year: int | None = None
    max_year: int | None = None
    downloaded_at: str | None = None
    sha256: str | None = None
    details: dict[str, object] = field(default_factory=dict)


def load_manifest(path: Path) -> list[Source]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"source_id", "raw_file", "access", "url", "description"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Manifest is missing columns: {sorted(missing)}")
        return [
            Source(
                source_id=row["source_id"].strip(),
                raw_file=PROJECT_ROOT / row["raw_file"].strip(),
                access=row["access"].strip().lower(),
                url=row["url"].strip(),
                description=row["description"].strip(),
            )
            for row in reader
        ]


def load_state_mapping(path: Path) -> pd.DataFrame:
    mapping = pd.read_csv(path, dtype=str).fillna("")
    required = {"state_fips", "state_name"}
    missing = required - set(mapping.columns)
    if missing:
        raise ValueError(f"State mapping is missing columns: {sorted(missing)}")
    mapping["state_fips"] = mapping["state_fips"].str.zfill(2)
    return mapping[["state_fips", "state_name"]].drop_duplicates()


def default_years(start_year: int = 2010, end_year: int = 2024) -> list[int]:
    if end_year < start_year:
        raise ValueError("end_year must be greater than or equal to start_year")
    return list(range(start_year, end_year + 1))


def normalize_external_column(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def provenance_path() -> Path:
    return PROJECT_ROOT / "data" / "raw" / "source_provenance.json"


def load_dotenv(path: Path | None = None) -> None:
    env_path = path or PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def summarize_frame(df: pd.DataFrame) -> tuple[int | None, int | None, int | None]:
    row_count = int(len(df))
    if "year" not in df.columns or df.empty:
        return row_count, None, None
    years = pd.to_numeric(df["year"], errors="coerce").dropna()
    if years.empty:
        return row_count, None, None
    return row_count, int(years.min()), int(years.max())


def write_csv(df: pd.DataFrame, path: Path) -> None:
    ensure_parent(path)
    df.to_csv(path, index=False)


def build_result(source: Source, status: str, message: str, frame: pd.DataFrame | None = None, details: dict[str, object] | None = None) -> DownloadResult:
    downloaded_at = None
    sha256 = None
    row_count = None
    min_year = None
    max_year = None
    if source.raw_file.exists():
        downloaded_at = datetime.now(timezone.utc).isoformat()
        sha256 = sha256_file(source.raw_file)
    if frame is not None:
        row_count, min_year, max_year = summarize_frame(frame)
    return DownloadResult(
        source_id=source.source_id,
        raw_file=source.raw_file.relative_to(PROJECT_ROOT).as_posix(),
        access=source.access,
        url=source.url,
        status=status,
        message=message,
        row_count=row_count,
        min_year=min_year,
        max_year=max_year,
        downloaded_at=downloaded_at,
        sha256=sha256,
        details=details or {},
    )


def chunked(items: list[str], size: int) -> list[list[str]]:
    return [items[index : index + size] for index in range(0, len(items), size)]


def chunk_years(years: list[int], size: int) -> list[list[int]]:
    return [years[index : index + size] for index in range(0, len(years), size)]


def validate_unique_state_year(df: pd.DataFrame, source_id: str) -> None:
    duplicates = df.duplicated(subset=["state_fips", "year"], keep=False)
    if duplicates.any():
        sample = df.loc[duplicates, ["state_fips", "year"]].drop_duplicates().head(10).to_dict("records")
        raise ValueError(f"{source_id} produced duplicate state_fips-year rows: {sample}")


def download_cdc_manual(source: Source) -> DownloadResult:
    if source.raw_file.exists():
        frame = pd.read_csv(source.raw_file, dtype=str)
        return build_result(
            source,
            status="present_manual",
            message="Manual CDC WONDER export already present locally.",
            frame=frame,
            details={"manual_action": "none"},
        )
    return build_result(
        source,
        status="pending_manual_export",
        message="CDC WONDER natality remains a manual/browser export. Place the CSV into data/raw/ and rerun.",
        details={"manual_action": "export CDC WONDER state-year natality CSV to data/raw/cdc_natality_state_year.csv"},
    )


def download_acs_profile(source: Source, session: requests.Session, mapping: pd.DataFrame, years: list[int]) -> DownloadResult:
    api_key = os.getenv("CENSUS_API_KEY", "").strip()
    if not api_key:
        return build_result(
            source,
            status="skipped_missing_key",
            message="Set CENSUS_API_KEY to download ACS data.",
            details={"required_env": "CENSUS_API_KEY"},
        )

    query_vars = list(ACS_VARS.values()) + list(ACS_FEMALE_15_44_VARS)
    frames: list[pd.DataFrame] = []
    for year in years:
        response = session.get(
            ACS_DATASET_TEMPLATE.format(year=year),
            params={"get": ",".join(query_vars), "for": "state:*", "key": api_key},
            timeout=90,
        )
        response.raise_for_status()
        if "invalid key" in response.text.lower():
            raise ValueError(
                "Invalid Census API key. Request a valid key at https://api.census.gov/data/key_signup.html, "
                "activate it from the Census email, and update .env."
            )
        payload = response.json()
        if not payload or len(payload) < 2:
            raise ValueError(f"ACS response for {year} is empty")
        frame = pd.DataFrame(payload[1:], columns=payload[0])
        frame["year"] = year
        frames.append(frame)

    raw = pd.concat(frames, ignore_index=True)
    raw = raw.rename(columns={"state": "state_fips"})
    raw["state_fips"] = raw["state_fips"].astype(str).str.zfill(2)
    raw = raw.merge(mapping, on="state_fips", how="inner")
    raw["female_15_44"] = raw.loc[:, ACS_FEMALE_15_44_VARS].apply(pd.to_numeric, errors="coerce").sum(axis=1)

    output = pd.DataFrame(
        {
            "state_fips": raw["state_fips"],
            "state_name": raw["state_name"],
            "year": raw["year"].astype(int),
            "median_household_income": pd.to_numeric(raw[ACS_VARS["median_household_income"]], errors="coerce"),
            "median_gross_rent": pd.to_numeric(raw[ACS_VARS["median_gross_rent"]], errors="coerce"),
            "median_home_value": pd.to_numeric(raw[ACS_VARS["median_home_value"]], errors="coerce"),
            "total_population": pd.to_numeric(raw[ACS_VARS["total_population"]], errors="coerce"),
            "female_15_44": raw["female_15_44"],
        }
    ).sort_values(["state_fips", "year"])
    validate_unique_state_year(output, source.source_id)
    write_csv(output, source.raw_file)
    return build_result(
        source,
        status="downloaded",
        message="Downloaded ACS state-year panel via Census ACS 5-year API.",
        frame=output,
        details={
            "dataset": "acs/acs5",
            "years": years,
            "resolved_url_template": ACS_DATASET_TEMPLATE,
            "variables": {**ACS_VARS, "female_15_44_sum": list(ACS_FEMALE_15_44_VARS)},
        },
    )


def read_bea_zip_table(content: bytes) -> tuple[pd.DataFrame, str]:
    with ZipFile(BytesIO(content)) as archive:
        preferred_name = next((name for name in archive.namelist() if name.startswith("SAINC4__ALL_AREAS_") and name.lower().endswith(".csv")), None)
        if preferred_name is not None:
            frame = pd.read_csv(BytesIO(archive.read(preferred_name)), dtype=str, encoding="utf-8-sig", low_memory=False)
            normalized = {column: normalize_external_column(column) for column in frame.columns}
            return frame.rename(columns=normalized), preferred_name

        csv_names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if not csv_names:
            raise ValueError("BEA SAINC.zip did not contain any CSV files")
        for name in csv_names:
            file_bytes = archive.read(name)
            for encoding in ("utf-8-sig", "latin-1"):
                for skiprows in range(0, 4):
                    try:
                        frame = pd.read_csv(BytesIO(file_bytes), dtype=str, encoding=encoding, low_memory=False, skiprows=skiprows)
                    except UnicodeDecodeError:
                        continue
                    normalized = {column: normalize_external_column(column) for column in frame.columns}
                    frame = frame.rename(columns=normalized)
                    required = {"geofips", "geoname", "linecode", "description", "unit"}
                    if required.issubset(frame.columns):
                        return frame, name
        raise ValueError("Could not find a BEA table with GeoFips/GeoName/LineCode columns in SAINC.zip")


def download_bea_income(source: Source, session: requests.Session, mapping: pd.DataFrame, years: list[int]) -> DownloadResult:
    response = session.get(BEA_SAINC_ZIP_URL, timeout=180)
    response.raise_for_status()
    frame, archive_member = read_bea_zip_table(response.content)

    year_columns = [column for column in frame.columns if re.fullmatch(r"\d{4}", column)]
    if not year_columns:
        raise ValueError("BEA table does not contain year columns")

    frame["geofips"] = frame["geofips"].astype(str).str.replace('"', "", regex=False).str.strip()
    frame["geoname"] = frame["geoname"].astype(str).str.replace("*", "", regex=False).str.strip()
    frame["description"] = frame["description"].astype(str).str.strip()
    frame["unit"] = frame["unit"].astype(str).str.strip()
    filtered = frame.loc[
        frame["linecode"].astype(str).str.strip().eq("30")
        & frame["geofips"].astype(str).str.fullmatch(r"\d{5}")
        & frame["geofips"].astype(str).str.endswith("000")
        & ~frame["geofips"].astype(str).eq("00000")
    ].copy()
    filtered["state_fips"] = filtered["geofips"].astype(str).str[:2]
    filtered = filtered.merge(mapping, on="state_fips", how="inner")
    filtered = filtered.loc[
        filtered["description"].astype(str).str.contains("per capita personal income", case=False, na=False)
    ].copy()
    if filtered.empty:
        raise ValueError("BEA LineCode 30 rows were not found after filtering the SAINC table")

    melted = filtered.melt(
        id_vars=["state_fips", "state_name", "geoname", "linecode", "description", "unit"],
        value_vars=year_columns,
        var_name="year",
        value_name="per_capita_personal_income",
    )
    melted["year"] = pd.to_numeric(melted["year"], errors="coerce").astype("Int64")
    melted = melted[melted["year"].isin(years)].copy()
    melted["per_capita_personal_income"] = pd.to_numeric(melted["per_capita_personal_income"], errors="coerce")

    output = (
        melted[["state_fips", "state_name", "year", "per_capita_personal_income"]]
        .dropna(subset=["year"])
        .assign(year=lambda df: df["year"].astype(int))
        .sort_values(["state_fips", "year"])
    )
    validate_unique_state_year(output, source.source_id)
    write_csv(output, source.raw_file)
    return build_result(
        source,
        status="downloaded",
        message="Downloaded BEA SAINC.zip and reshaped LineCode 30 into state-year format.",
        frame=output,
        details={
            "resolved_url": BEA_SAINC_ZIP_URL,
            "archive_member": archive_member,
            "line_code": 30,
        },
    )


def build_bls_series_id(state_fips: str) -> str:
    return f"LAUST{state_fips}0000000000003"


def download_bls_laus(source: Source, session: requests.Session, mapping: pd.DataFrame, years: list[int]) -> DownloadResult:
    series_ids = [build_bls_series_id(state_fips) for state_fips in mapping["state_fips"].tolist()]
    registration_key = os.getenv("BLS_API_KEY", "").strip()
    frames: list[pd.DataFrame] = []
    year_windows = chunk_years(sorted(years), size=10)

    try:
        for year_window in year_windows:
            for series_chunk in chunked(series_ids, size=25):
                payload: dict[str, object] = {
                    "seriesid": series_chunk,
                    "startyear": str(min(year_window)),
                    "endyear": str(max(year_window)),
                }
                if registration_key:
                    payload["registrationkey"] = registration_key
                response = session.post(BLS_TIMESERIES_URL, json=payload, timeout=120)
                response.raise_for_status()
                parsed = response.json()
                if parsed.get("status") != "REQUEST_SUCCEEDED":
                    raise ValueError(f"BLS API failed for chunk starting {series_chunk[0]}: {parsed.get('message')}")
                series_list = parsed.get("Results", {}).get("series", [])
                for series in series_list:
                    series_id = series["seriesID"]
                    state_fips = series_id[5:7]
                    for item in series.get("data", []):
                        period = item.get("period", "")
                        if not re.fullmatch(r"M(0[1-9]|1[0-2])", period):
                            continue
                        frames.append(
                            pd.DataFrame(
                                [
                                    {
                                        "state_fips": state_fips,
                                        "year": int(item["year"]),
                                        "month": int(period[1:]),
                                        "unemployment_rate": float(item["value"]),
                                    }
                                ]
                            )
                        )
    except ValueError as exc:
        if "daily threshold" in str(exc).lower() and source.raw_file.exists():
            cached = pd.read_csv(source.raw_file)
            return build_result(
                source,
                status="cached_after_rate_limit",
                message="BLS API daily threshold was reached; using the existing local raw file. Add BLS_API_KEY or rerun later to refresh/extend coverage.",
                frame=cached,
                details={
                    "resolved_url": BLS_TIMESERIES_URL,
                    "series_id_pattern": "LAUST{state_fips}0000000000003",
                    "registration_key_used": bool(registration_key),
                    "api_error": str(exc),
                },
            )
        raise

    if not frames:
        raise ValueError("BLS API returned no monthly LAUS observations")

    monthly = pd.concat(frames, ignore_index=True)
    monthly = monthly[monthly["year"].isin(years)].copy()
    annual = (
        monthly.groupby(["state_fips", "year"], as_index=False)
        .agg(unemployment_rate=("unemployment_rate", "mean"), bls_month_observations=("month", "nunique"))
        .merge(mapping, on="state_fips", how="inner")
    )
    annual["unemployment_rate"] = annual["unemployment_rate"].round(4)
    output = annual[["state_fips", "state_name", "year", "unemployment_rate"]].sort_values(["state_fips", "year"])
    validate_unique_state_year(output, source.source_id)
    write_csv(output, source.raw_file)
    return build_result(
        source,
        status="downloaded",
        message="Downloaded BLS LAUS monthly data and aggregated annual average unemployment rates.",
        frame=output,
        details={
            "resolved_url": BLS_TIMESERIES_URL,
            "series_id_pattern": "LAUST{state_fips}0000000000003",
            "registration_key_used": bool(registration_key),
        },
    )


def write_provenance(results: list[DownloadResult], output_path: Path | None = None) -> None:
    output_path = output_path or provenance_path()
    ensure_parent(output_path)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "results": [asdict(result) for result in results],
    }
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_data_acquisition_doc(sources: list[Source], results: list[DownloadResult], output_path: Path) -> None:
    result_lookup = {result.source_id: result for result in results}
    lines = [
        "# Data Acquisition",
        "",
        "Raw data files are not committed to git. This file summarizes the latest local acquisition attempt.",
        "",
        f"Last acquisition run date: {date.today().isoformat()}",
        "",
        "Environment variables:",
        "",
        "- `CENSUS_API_KEY` is required for ACS downloads.",
        "- `BLS_API_KEY` is optional for BLS and can raise rate limits if present.",
        "",
        "| Source ID | Access | Raw file | Status | Years | Rows | Notes | URL |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for source in sources:
        result = result_lookup.get(source.source_id)
        years = "-"
        rows = "-"
        notes = source.description
        status = "not_run"
        if result is not None:
            if result.min_year is not None and result.max_year is not None:
                years = f"{result.min_year}-{result.max_year}"
            rows = "-" if result.row_count is None else str(result.row_count)
            notes = result.message
            status = result.status
        raw_file = source.raw_file.relative_to(PROJECT_ROOT).as_posix()
        lines.append(f"| `{source.source_id}` | {source.access} | `{raw_file}` | `{status}` | {years} | {rows} | {notes} | {source.url} |")
    lines.extend(
        [
            "",
            "Manual note for CDC WONDER:",
            "",
            "- Export the natality state-year query as CSV into `data/raw/cdc_natality_state_year.csv` and rerun `make download`.",
            "",
            f"Machine-readable provenance is stored locally in `{provenance_path().relative_to(PROJECT_ROOT).as_posix()}`.",
            "",
        ]
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")


def handle_source(source: Source, session: requests.Session, mapping: pd.DataFrame, years: list[int]) -> DownloadResult:
    if source.source_id == "natality_cdc":
        return download_cdc_manual(source)
    if source.source_id == "acs_profile":
        return download_acs_profile(source, session, mapping, years)
    if source.source_id == "bea_income":
        return download_bea_income(source, session, mapping, years)
    if source.source_id == "bls_laus":
        return download_bls_laus(source, session, mapping, years)
    return build_result(source, status="unhandled_manifest_source", message="No downloader implemented for this manifest source.")


def run_download(
    manifest_path: Path,
    docs_path: Path,
    strict: bool,
    years: list[int] | None = None,
    source_filter: set[str] | None = None,
    mapping_path: Path | None = None,
) -> list[DownloadResult]:
    years = years or default_years()
    sources = load_manifest(manifest_path)
    mapping = load_state_mapping(mapping_path or PROJECT_ROOT / "data" / "reference" / "state_fips.csv")
    results: list[DownloadResult] = []
    failures: list[str] = []

    with requests.Session() as session:
        session.headers.update({"User-Agent": "usa-mvp-data-loader/0.1"})
        for source in sources:
            if source_filter and source.source_id not in source_filter:
                continue
            try:
                result = handle_source(source, session, mapping, years)
            except Exception as exc:  # noqa: BLE001
                result = build_result(source, status="failed", message=str(exc))
            results.append(result)
            print(f"{result.source_id}: {result.status} -> {result.raw_file}")
            if strict and result.status not in {"downloaded", "present_manual"}:
                failures.append(f"- {result.source_id}: {result.status} ({result.message})")

    write_provenance(results)
    write_data_acquisition_doc(sources, results, docs_path)
    if strict and failures:
        raise RuntimeError("Strict download check failed:\n" + "\n".join(failures))
    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=PROJECT_ROOT / "data" / "reference" / "data_sources_manifest.csv")
    parser.add_argument("--docs", type=Path, default=PROJECT_ROOT / "docs" / "data_acquisition.md")
    parser.add_argument("--mapping", type=Path, default=PROJECT_ROOT / "data" / "reference" / "state_fips.csv")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--start-year", type=int, default=2010)
    parser.add_argument("--end-year", type=int, default=2024)
    parser.add_argument("--source", action="append", dest="sources", help="Optional source_id filter. Repeat for multiple sources.")
    return parser.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()
    run_download(
        manifest_path=args.manifest,
        docs_path=args.docs,
        strict=args.strict,
        years=default_years(args.start_year, args.end_year),
        source_filter=set(args.sources) if args.sources else None,
        mapping_path=args.mapping,
    )


if __name__ == "__main__":
    main()
