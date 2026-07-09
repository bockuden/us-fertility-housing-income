"""Download and document V2 raw metro-year source inputs."""

from __future__ import annotations

import argparse
import csv
import re
from dataclasses import dataclass
from io import BytesIO, StringIO
import os
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import requests

try:
    from src.download_data import PROJECT_ROOT, load_dotenv
except ModuleNotFoundError:
    from download_data import PROJECT_ROOT, load_dotenv  # type: ignore


ACS_QUERY_VARS = {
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
ACS_DATASET_BY_SOURCE = {
    "acs_cbsa_1y": "acs/acs1",
    "acs_cbsa_5y": "acs/acs5",
}
FHFA_HPI_METRO_URL = "https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_at_metro.csv"
HUD_FMR_LANDING_URL = "https://www.huduser.gov/portal/datasets/fmr.html"
HUD_FMR_CSV_URL = "https://www.huduser.gov/portal/datasets/FMR/FMR_2Bed_1983_2026.csv"
BLS_TIMESERIES_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
QCEW_ANNUAL_SINGLEFILE_TEMPLATE = "https://data.bls.gov/cew/data/files/{year}/csv/{year}_annual_singlefile.zip"
CENSUS_CBSA_DELINEATION_URL = (
    "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/"
    "delineation-files/list1_2023.xlsx"
)
BPS_HISTORICAL_TEXT_TEMPLATE = "https://www.census.gov/construction/bps/txt/t3yu{year}12.txt"
BPS_MSA_XLS_TEMPLATE = "https://www.census.gov/construction/bps/xls/msaannual_{year}99.xls"
BPS_CBSA_XLS_TEMPLATE = "https://www.census.gov/construction/bps/xls/cbsaannual_{year}99.xls"
DEFAULT_START_YEAR = 2010
DEFAULT_END_YEAR = 2024
STATE_ABBR_TO_FIPS = {
    "AL": "01",
    "AK": "02",
    "AZ": "04",
    "AR": "05",
    "CA": "06",
    "CO": "08",
    "CT": "09",
    "DE": "10",
    "DC": "11",
    "FL": "12",
    "GA": "13",
    "HI": "15",
    "ID": "16",
    "IL": "17",
    "IN": "18",
    "IA": "19",
    "KS": "20",
    "KY": "21",
    "LA": "22",
    "ME": "23",
    "MD": "24",
    "MA": "25",
    "MI": "26",
    "MN": "27",
    "MS": "28",
    "MO": "29",
    "MT": "30",
    "NE": "31",
    "NV": "32",
    "NH": "33",
    "NJ": "34",
    "NM": "35",
    "NY": "36",
    "NC": "37",
    "ND": "38",
    "OH": "39",
    "OK": "40",
    "OR": "41",
    "PA": "42",
    "RI": "44",
    "SC": "45",
    "SD": "46",
    "TN": "47",
    "TX": "48",
    "UT": "49",
    "VT": "50",
    "VA": "51",
    "WA": "53",
    "WV": "54",
    "WI": "55",
    "WY": "56",
    "PR": "72",
}


@dataclass(frozen=True)
class V2Source:
    source_id: str
    raw_file: Path
    access: str
    url: str
    role: str
    geography: str
    priority: str
    description: str


@dataclass
class V2SourceStatus:
    source_id: str
    access: str
    raw_file: str
    status: str
    priority: str
    geography: str
    row_count: int | None
    min_year: int | None
    max_year: int | None
    message: str
    url: str


class DownloadError(RuntimeError):
    """Raised when a remote source cannot be acquired in this environment."""


BPS_TEXT_ROW_RE = re.compile(
    r"^\s*(?P<csa>\d{3})\s+(?P<cbsa>\d{5})\s+(?P<name>.+?)\s+"
    r"(?P<total>\d+)\s+(?P<one_unit>\d+)\s+(?P<two_units>\d+)\s+"
    r"(?P<three_four_units>\d+)\s+(?P<five_plus_units>\d+)\s+(?P<five_plus_structures>\d+)\s*$"
)


def load_manifest(path: Path) -> list[V2Source]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"source_id", "raw_file", "access", "url", "role", "geography", "priority", "description"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Manifest is missing columns: {sorted(missing)}")
        return [
            V2Source(
                source_id=row["source_id"].strip(),
                raw_file=PROJECT_ROOT / row["raw_file"].strip(),
                access=row["access"].strip().lower(),
                url=row["url"].strip(),
                role=row["role"].strip(),
                geography=row["geography"].strip(),
                priority=row["priority"].strip().lower(),
                description=row["description"].strip(),
            )
            for row in reader
        ]


def summarize_csv(path: Path) -> tuple[int | None, int | None, int | None]:
    try:
        df = pd.read_csv(path, dtype=str)
    except Exception:
        return None, None, None
    row_count = int(len(df))
    normalized = {normalize_label(column): column for column in df.columns}
    year_column = normalized.get("year")
    if year_column is None or df.empty:
        return row_count, None, None
    years = pd.to_numeric(df[year_column], errors="coerce").dropna()
    if years.empty:
        return row_count, None, None
    return row_count, int(years.min()), int(years.max())


def file_covers_years(path: Path, years: list[int]) -> bool:
    try:
        frame = pd.read_csv(path, dtype=str)
    except Exception:
        return False
    normalized = {normalize_label(column): column for column in frame.columns}
    year_column = normalized.get("year")
    if year_column is None:
        return False
    available_years = set(pd.to_numeric(frame[year_column], errors="coerce").dropna().astype(int).tolist())
    return set(years).issubset(available_years)


def default_years(start_year: int = DEFAULT_START_YEAR, end_year: int = DEFAULT_END_YEAR) -> list[int]:
    if end_year < start_year:
        raise ValueError("end_year must be greater than or equal to start_year")
    return list(range(start_year, end_year + 1))


def normalize_code(value: object, width: int) -> str | None:
    match = re.search(r"(\d+)", "" if value is None else str(value))
    if not match:
        return None
    code = match.group(1).zfill(width)
    if code == "0" * width:
        return None
    return code


def first_available_column(columns: list[str], patterns: tuple[str, ...]) -> str | None:
    lowered = {column.lower(): column for column in columns}
    for pattern in patterns:
        for key, original in lowered.items():
            if key.startswith(pattern):
                return original
    return None


def parse_numeric_series(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.astype(str).str.replace(",", "", regex=False).str.strip(), errors="coerce")


def normalize_label(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
    )
    return session


def read_frame(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str)


def load_state_lookup() -> pd.DataFrame:
    path = PROJECT_ROOT / "data" / "reference" / "state_fips.csv"
    return pd.read_csv(path, dtype=str)[["state_fips", "state_name"]].drop_duplicates()


def load_qcew_cbsa_lookup() -> pd.DataFrame:
    cbsa = load_cbsa_reference().copy()
    cbsa = cbsa[cbsa["cbsa_code"].astype(str).str.fullmatch(r"\d{5}")].drop_duplicates(subset=["cbsa_code"])
    cbsa["qcew_area_fips"] = "C" + cbsa["cbsa_code"].astype(str).str[:4]
    return cbsa[["cbsa_code", "cbsa_title", "qcew_area_fips"]]


def existing_status(source: V2Source) -> V2SourceStatus:
    row_count, min_year, max_year = summarize_csv(source.raw_file)
    status = V2SourceStatus(
        source_id=source.source_id,
        access=source.access,
        raw_file=source.raw_file.relative_to(PROJECT_ROOT).as_posix(),
        status="present_local",
        priority=source.priority,
        geography=source.geography,
        row_count=row_count,
        min_year=min_year,
        max_year=max_year,
        message="Raw input is present locally and ready for V2 cleaning/merge work.",
        url=source.url,
    )
    if source.source_id == "natality_cdc_county":
        status.message = (
            "Manual CDC WONDER county-year natality export is present locally and ready for V2 cleaning/merge work."
        )
    if source.source_id == "acs_cbsa_1y" and source.raw_file.exists():
        frame = pd.read_csv(source.raw_file, dtype=str, usecols=["year"])
        years = sorted(pd.to_numeric(frame["year"], errors="coerce").dropna().astype(int).unique().tolist())
        if 2020 not in years:
            status.status = "present_local_with_gap"
            status.message = (
                "Raw input is present locally. ACS 1-year does not include 2020 in the current local slice, "
                "which is consistent with the missing standard 2020 ACS 1-year release."
            )
    if source.source_id == "cbsa_delineation_2023" and source.raw_file.exists():
        try:
            frame = pd.read_csv(source.raw_file, dtype=str, usecols=["source_vintage"])
            if frame["source_vintage"].astype(str).str.startswith("hud_fmr_").any():
                status.status = "fallback_from_hud"
                status.message = (
                    "Official Census delineation file was blocked in this environment; this local crosswalk is the "
                    "provisional HUD-based fallback."
                )
        except Exception:
            pass
    return status


def inspect_source(source: V2Source) -> V2SourceStatus:
    if source.raw_file.exists():
        return existing_status(source)
    return V2SourceStatus(
        source_id=source.source_id,
        access=source.access,
        raw_file=source.raw_file.relative_to(PROJECT_ROOT).as_posix(),
        status="pending_acquisition",
        priority=source.priority,
        geography=source.geography,
        row_count=None,
        min_year=None,
        max_year=None,
        message=f"Expected V2 raw input is not present yet. Prepare {source.raw_file.name} and rerun validation.",
        url=source.url,
    )


def fetch_acs_cbsa(source: V2Source, session: requests.Session, years: list[int]) -> V2SourceStatus:
    api_key = os.getenv("CENSUS_API_KEY", "").strip()
    if not api_key:
        return V2SourceStatus(
            source_id=source.source_id,
            access=source.access,
            raw_file=source.raw_file.relative_to(PROJECT_ROOT).as_posix(),
            status="skipped_missing_key",
            priority=source.priority,
            geography=source.geography,
            row_count=None,
            min_year=None,
            max_year=None,
            message="CENSUS_API_KEY is missing. Add it to .env before running ACS acquisition.",
            url=source.url,
        )

    dataset = ACS_DATASET_BY_SOURCE[source.source_id]
    query_vars = list(ACS_QUERY_VARS.values()) + list(ACS_FEMALE_15_44_VARS)
    frames: list[pd.DataFrame] = []
    skipped_years: list[int] = []
    for year in years:
        response = session.get(
            f"https://api.census.gov/data/{year}/{dataset}",
            params={
                "get": ",".join(["NAME", *query_vars]),
                "for": "metropolitan statistical area/micropolitan statistical area:*",
                "key": api_key,
            },
            timeout=120,
        )
        if response.status_code == 404 and dataset == "acs/acs1":
            skipped_years.append(year)
            continue
        response.raise_for_status()
        payload = response.json()
        if not payload or len(payload) < 2:
            raise DownloadError(f"ACS returned an empty payload for {source.source_id} {year}.")
        frame = pd.DataFrame(payload[1:], columns=payload[0])
        frame["year"] = year
        frames.append(frame)

    raw = pd.concat(frames, ignore_index=True)
    raw = raw[raw["NAME"].astype(str).str.contains("Metro Area", case=False, na=False)].copy()
    if raw.empty:
        raise DownloadError(f"No metropolitan rows were returned for {source.source_id}.")

    raw["cbsa_code"] = raw["metropolitan statistical area/micropolitan statistical area"].astype(str).str.zfill(5)
    raw["female_15_44"] = raw.loc[:, ACS_FEMALE_15_44_VARS].apply(parse_numeric_series).sum(axis=1)

    output = pd.DataFrame(
        {
            "cbsa_code": raw["cbsa_code"],
            "cbsa_title": raw["NAME"].astype(str).str.strip(),
            "year": raw["year"].astype(int),
            "median_household_income": parse_numeric_series(raw[ACS_QUERY_VARS["median_household_income"]]),
            "median_gross_rent": parse_numeric_series(raw[ACS_QUERY_VARS["median_gross_rent"]]),
            "median_home_value": parse_numeric_series(raw[ACS_QUERY_VARS["median_home_value"]]),
            "total_population": parse_numeric_series(raw[ACS_QUERY_VARS["total_population"]]),
            "female_15_44": raw["female_15_44"],
            "acs_dataset": dataset.replace("/", "_"),
        }
    ).sort_values(["cbsa_code", "year"])
    output = output.drop_duplicates(subset=["cbsa_code", "year"], keep="first")
    source.raw_file.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(source.raw_file, index=False)
    status = existing_status(source)
    if skipped_years:
        status.status = "present_local_with_gap"
        status.message = (
            "Raw input is present locally. ACS 1-year was downloaded for all reachable years; "
            f"skipped unavailable release years: {skipped_years}."
        )
    return status


def fetch_fhfa_hpi(source: V2Source, session: requests.Session, years: list[int]) -> V2SourceStatus:
    response = session.get(FHFA_HPI_METRO_URL, timeout=180)
    response.raise_for_status()
    raw = pd.read_csv(StringIO(response.text), header=None, dtype=str)
    if raw.shape[1] < 5:
        raise DownloadError("FHFA metro file did not contain the expected columns.")

    numeric_scores = {
        column: parse_numeric_series(raw[column]).notna().sum()
        for column in raw.columns[4:]
    }
    hpi_column = max(numeric_scores, key=numeric_scores.get)
    frame = pd.DataFrame(
        {
            "cbsa_title": raw[0].astype(str).str.strip(),
            "cbsa_code": raw[1].astype(str).str.zfill(5),
            "year": parse_numeric_series(raw[2]),
            "quarter": parse_numeric_series(raw[3]),
            "fhfa_hpi": parse_numeric_series(raw[hpi_column]),
        }
    )
    frame = frame.dropna(subset=["cbsa_code", "year", "quarter", "fhfa_hpi"]).copy()
    frame["year"] = frame["year"].astype(int)
    frame = frame[frame["year"].isin(years)].copy()
    annual = (
        frame.groupby(["cbsa_code", "year"], as_index=False)
        .agg(
            cbsa_title=("cbsa_title", "first"),
            fhfa_hpi=("fhfa_hpi", "mean"),
            fhfa_quarters=("quarter", "nunique"),
        )
        .sort_values(["cbsa_code", "year"])
    )
    annual["fhfa_hpi"] = annual["fhfa_hpi"].round(4)
    source.raw_file.parent.mkdir(parents=True, exist_ok=True)
    annual.to_csv(source.raw_file, index=False)
    return existing_status(source)


def download_hud_raw(session: requests.Session) -> pd.DataFrame:
    landing = session.get(HUD_FMR_LANDING_URL, timeout=120)
    landing.raise_for_status()
    response = session.get(
        HUD_FMR_CSV_URL,
        headers={"Referer": HUD_FMR_LANDING_URL, "Accept": "text/csv,*/*;q=0.8"},
        timeout=180,
    )
    response.raise_for_status()
    return pd.read_csv(StringIO(response.text), dtype=str, low_memory=False)


def build_hud_fmr_frame(raw: pd.DataFrame, years: list[int]) -> pd.DataFrame:
    area_name_column = first_available_column(list(raw.columns), ("areaname",))
    county_name_column = first_available_column(list(raw.columns), ("name",))
    state_name_column = first_available_column(list(raw.columns), ("state",))
    county_fips_column = "fips2024" if "fips2024" in raw.columns else "fips"
    long_frames: list[pd.DataFrame] = []

    for year in years:
        suffix = str(year)[-2:]
        msa_column = f"msa{suffix}"
        rent_column = f"fmr{suffix}_2"
        if msa_column not in raw.columns or rent_column not in raw.columns:
            continue
        frame = pd.DataFrame(
            {
                "county_fips": raw[county_fips_column].astype(str).str.extract(r"(\d{5})")[0],
                "county_name": raw[county_name_column].astype(str).str.strip() if county_name_column else "",
                "state_name": raw[state_name_column].astype(str).str.strip() if state_name_column else "",
                "hud_area_code": raw[msa_column].astype(str).str.strip(),
                "hud_area_name": raw[area_name_column].astype(str).str.strip() if area_name_column else "",
                "year": year,
                "fmr_2br": parse_numeric_series(raw[rent_column]),
            }
        )
        frame["cbsa_code"] = frame["hud_area_code"].str.extract(r"^METRO(\d{5})")[0]
        frame = frame.dropna(subset=["cbsa_code", "county_fips", "fmr_2br"]).copy()
        long_frames.append(frame)

    if not long_frames:
        raise DownloadError("HUD FMR file did not expose usable metro year columns.")

    long_frame = pd.concat(long_frames, ignore_index=True)
    output = (
        long_frame.groupby(["cbsa_code", "hud_area_code", "year"], as_index=False)
        .agg(
            hud_area_name=("hud_area_name", "first"),
            fmr_2br=("fmr_2br", "mean"),
            hud_county_rows=("county_fips", "nunique"),
        )
        .sort_values(["cbsa_code", "year", "hud_area_code"])
    )
    output["fmr_2br"] = output["fmr_2br"].round(4)
    return output


def build_hud_crosswalk_frame(raw: pd.DataFrame) -> pd.DataFrame:
    msa_columns = [column for column in raw.columns if re.fullmatch(r"msa\d{2}", column)]
    if not msa_columns:
        raise DownloadError("HUD FMR file did not contain msaXX columns for fallback crosswalk creation.")

    def hud_column_actual_year(column: str) -> int:
        suffix = int(column[-2:])
        return 2000 + suffix if suffix <= 26 else 1900 + suffix

    latest_msa_column = max(msa_columns, key=hud_column_actual_year)
    latest_suffix = latest_msa_column[-2:]
    county_fips_column = "fips2024" if "fips2024" in raw.columns else "fips"
    area_name_column = first_available_column(list(raw.columns), ("areaname",))
    county_name_column = first_available_column(list(raw.columns), ("name",))
    state_name_column = first_available_column(list(raw.columns), ("state",))

    frame = pd.DataFrame(
        {
            "county_fips": raw[county_fips_column].astype(str).str.extract(r"(\d{5})")[0],
            "county_name": raw[county_name_column].astype(str).str.strip() if county_name_column else "",
            "state_name": raw[state_name_column].astype(str).str.strip() if state_name_column else "",
            "hud_area_code": raw[latest_msa_column].astype(str).str.strip(),
            "cbsa_title": raw[area_name_column].astype(str).str.strip() if area_name_column else "",
        }
    )
    frame["cbsa_code"] = frame["hud_area_code"].str.extract(r"^METRO(\d{5})")[0]
    frame["state_fips"] = frame["county_fips"].str[:2]
    frame["source_vintage"] = f"hud_fmr_{latest_suffix}"
    frame = frame.dropna(subset=["county_fips", "cbsa_code"]).copy()
    frame = frame.drop(columns=["state_name"], errors="ignore").merge(load_state_lookup(), on="state_fips", how="left")
    frame = frame[
        ["county_fips", "county_name", "state_fips", "state_name", "cbsa_code", "cbsa_title", "source_vintage"]
    ].drop_duplicates()
    return frame.sort_values(["cbsa_code", "county_fips"]).reset_index(drop=True)


def fetch_hud_fmr(source: V2Source, session: requests.Session, years: list[int]) -> V2SourceStatus:
    raw = download_hud_raw(session)
    output = build_hud_fmr_frame(raw, years)
    source.raw_file.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(source.raw_file, index=False)
    return existing_status(source)


def fetch_cbsa_crosswalk(source: V2Source, session: requests.Session) -> V2SourceStatus:
    try:
        response = session.get(CENSUS_CBSA_DELINEATION_URL, timeout=180)
        response.raise_for_status()
    except Exception:
        raw = download_hud_raw(session)
        output = build_hud_crosswalk_frame(raw)
        source.raw_file.parent.mkdir(parents=True, exist_ok=True)
        output.to_csv(source.raw_file, index=False)
        status = existing_status(source)
        status.status = "fallback_from_hud"
        status.message = (
            "Official Census delineation file was blocked in this environment; created a provisional county-to-CBSA "
            "crosswalk from HUD FMR county mappings instead."
        )
        return status

    try:
        frame = pd.read_excel(BytesIO(response.content), dtype=str)
    except Exception as exc:  # noqa: BLE001
        raise DownloadError(f"Could not parse Census delineation workbook: {exc}") from exc

    normalized = {column: re.sub(r"[^a-z0-9]+", "_", str(column).strip().lower()).strip("_") for column in frame.columns}
    frame = frame.rename(columns=normalized)
    required = {
        "cbsa_code",
        "metropolitan_micropolitan_statistical_area_title",
        "fips_state_code",
        "fips_county_code",
        "county_county_equivalent",
    }
    if not required.issubset(frame.columns):
        raise DownloadError("Parsed Census delineation workbook did not expose the expected columns.")
    output = pd.DataFrame(
        {
            "county_fips": frame["fips_state_code"].astype(str).str.zfill(2) + frame["fips_county_code"].astype(str).str.zfill(3),
            "county_name": frame["county_county_equivalent"].astype(str).str.strip(),
            "state_fips": frame["fips_state_code"].astype(str).str.zfill(2),
            "cbsa_code": frame["cbsa_code"].astype(str).str.zfill(5),
            "cbsa_title": frame["metropolitan_micropolitan_statistical_area_title"].astype(str).str.strip(),
            "source_vintage": "census_2023",
        }
    ).drop_duplicates()
    output = output.merge(load_state_lookup(), on="state_fips", how="left")
    output = output[
        ["county_fips", "county_name", "state_fips", "state_name", "cbsa_code", "cbsa_title", "source_vintage"]
    ]
    source.raw_file.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(source.raw_file, index=False)
    return existing_status(source)


def extract_state_abbreviation(cbsa_title: str) -> str | None:
    if "," not in cbsa_title:
        return None
    tail = cbsa_title.rsplit(",", 1)[-1].strip()
    match = re.search(r"([A-Z]{2})", tail)
    if not match:
        return None
    return match.group(1)


def load_cbsa_reference() -> pd.DataFrame:
    candidate_paths = [
        PROJECT_ROOT / "data" / "raw" / "acs_1y_cbsa_profile.csv",
        PROJECT_ROOT / "data" / "raw" / "fhfa_hpi_metro.csv",
        PROJECT_ROOT / "data" / "raw" / "hud_fmr_metro.csv",
    ]
    for path in candidate_paths:
        if not path.exists():
            continue
        frame = pd.read_csv(path, dtype=str)
        if {"cbsa_code", "cbsa_title"}.issubset(frame.columns):
            return frame[["cbsa_code", "cbsa_title"]].dropna().drop_duplicates()
    raise DownloadError("No local CBSA reference table was available for BLS metro series construction.")


def fetch_bls_laus(source: V2Source, session: requests.Session, years: list[int]) -> V2SourceStatus:
    cbsa = load_cbsa_reference().copy()
    cbsa["state_abbr"] = cbsa["cbsa_title"].map(extract_state_abbreviation)
    cbsa["state_fips"] = cbsa["state_abbr"].map(STATE_ABBR_TO_FIPS)
    cbsa = cbsa.dropna(subset=["cbsa_code", "state_fips"]).drop_duplicates(subset=["cbsa_code"])
    if cbsa.empty:
        raise DownloadError("Could not derive metro state FIPS codes for BLS LAUS series IDs.")

    series_to_meta = {
        f"LAUMT{row.state_fips}{row.cbsa_code}00000003": (row.cbsa_code, row.cbsa_title, row.state_fips)
        for row in cbsa.itertuples(index=False)
    }
    registration_key = os.getenv("BLS_API_KEY", "").strip()
    frames: list[pd.DataFrame] = []
    series_ids = list(series_to_meta)
    for start in range(0, len(series_ids), 25):
        chunk = series_ids[start : start + 25]
        payload: dict[str, object] = {
            "seriesid": chunk,
            "startyear": str(min(years)),
            "endyear": str(max(years)),
        }
        if registration_key:
            payload["registrationkey"] = registration_key
        response = session.post(BLS_TIMESERIES_URL, json=payload, timeout=180)
        response.raise_for_status()
        parsed = response.json()
        if parsed.get("status") != "REQUEST_SUCCEEDED":
            message = str(parsed.get("message"))
            if "daily threshold" in message.lower():
                return blocked_status(
                    source,
                    "BLS LAUS API hit the unauthenticated daily threshold in this environment. "
                    "Add `BLS_API_KEY` to .env or rerun on a fresh quota window.",
                )
            raise DownloadError(f"BLS LAUS request failed: {parsed.get('message')}")
        for series in parsed.get("Results", {}).get("series", []):
            meta = series_to_meta.get(series["seriesID"])
            if meta is None:
                continue
            cbsa_code, cbsa_title, state_fips = meta
            for item in series.get("data", []):
                period = item.get("period", "")
                if not re.fullmatch(r"M(0[1-9]|1[0-2])", period):
                    continue
                value = item.get("value")
                try:
                    unemployment_rate = float(value)
                except (TypeError, ValueError):
                    continue
                frames.append(
                    pd.DataFrame(
                        [
                            {
                                "cbsa_code": cbsa_code,
                                "cbsa_title": cbsa_title,
                                "state_fips": state_fips,
                                "year": int(item["year"]),
                                "month": int(period[1:]),
                                "unemployment_rate": unemployment_rate,
                            }
                        ]
                    )
                )
    if not frames:
        raise DownloadError("BLS LAUS returned no metro monthly observations.")
    monthly = pd.concat(frames, ignore_index=True)
    monthly = monthly[monthly["year"].isin(years)].copy()
    output = (
        monthly.groupby(["cbsa_code", "cbsa_title", "state_fips", "year"], as_index=False)
        .agg(unemployment_rate=("unemployment_rate", "mean"), laus_months=("month", "nunique"))
        .sort_values(["cbsa_code", "year"])
    )
    output["unemployment_rate"] = output["unemployment_rate"].round(4)
    source.raw_file.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(source.raw_file, index=False)
    return existing_status(source)


def bps_annual_url(year: int) -> str:
    if year <= 2018:
        return BPS_HISTORICAL_TEXT_TEMPLATE.format(year=year)
    if year <= 2023:
        return BPS_MSA_XLS_TEMPLATE.format(year=year)
    return BPS_CBSA_XLS_TEMPLATE.format(year=year)


def build_bps_frame_from_text(text: str, year: int) -> pd.DataFrame:
    started = False
    buffer: str | None = None
    rows: list[dict[str, object]] = []
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if not started:
            if "CSA CBSA" in line and "Name" in line:
                started = True
            continue
        if not line.strip():
            continue
        if line.lstrip().startswith(("Source:", "Released:", "Metropolitan Building Permits")):
            break
        if re.match(r"^\s*\d{3}\s+\d{5}\s+", line):
            buffer = line.strip()
        elif buffer is not None:
            buffer = f"{buffer} {line.strip()}"
        else:
            continue
        match = BPS_TEXT_ROW_RE.match(buffer)
        if match:
            rows.append(
                {
                    "cbsa_code": match.group("cbsa"),
                    "cbsa_title": match.group("name").replace("*", "").strip(),
                    "year": year,
                    "bps_total_units": int(match.group("total")),
                    "bps_1_unit": int(match.group("one_unit")),
                    "bps_2_units": int(match.group("two_units")),
                    "bps_3_4_units": int(match.group("three_four_units")),
                    "bps_5plus_units": int(match.group("five_plus_units")),
                    "bps_5plus_structures": int(match.group("five_plus_structures")),
                    "bps_source_file": f"t3yu{year}12.txt",
                }
            )
            buffer = None
    if not rows:
        raise DownloadError(f"BPS historical text parser found no metro rows for {year}.")
    return pd.DataFrame(rows)


def build_bps_frame_from_excel(content: bytes, year: int) -> pd.DataFrame:
    engine = "openpyxl" if content[:2] == b"PK" else "xlrd"
    workbook = pd.ExcelFile(BytesIO(content), engine=engine)
    frame = workbook.parse(sheet_name=workbook.sheet_names[0], header=None, dtype=str)
    header_row = None
    for index in range(min(len(frame), 12)):
        row = [str(value).strip() for value in frame.iloc[index].tolist()]
        if len(row) >= 3 and row[0] == "CSA" and row[1] == "CBSA" and row[2] == "Name":
            header_row = index
            break
    if header_row is None:
        raise DownloadError(f"BPS annual workbook did not expose the expected header row for {year}.")

    header = [normalize_label(value) for value in frame.iloc[header_row].tolist()]
    data = frame.iloc[header_row + 2 :].copy()
    data.columns = header
    rename_map = {
        "cbsa": "cbsa_code",
        "name": "cbsa_title",
        "metro_micro_code": "metro_micro_code",
        "total": "bps_total_units",
        "1_unit": "bps_1_unit",
        "2_units": "bps_2_units",
        "3_and_4_units": "bps_3_4_units",
        "5_units_or_more": "bps_5plus_units",
        "num_of_structures_with_5_units_or_more": "bps_5plus_structures",
    }
    data = data.rename(columns=rename_map)
    data["cbsa_code"] = data["cbsa_code"].astype(str).str.extract(r"(\d{5})")[0]
    data = data.dropna(subset=["cbsa_code"]).copy()
    if "metro_micro_code" in data.columns:
        data = data[data["metro_micro_code"].astype(str).str.strip().eq("2")].copy()
    for column in [
        "bps_total_units",
        "bps_1_unit",
        "bps_2_units",
        "bps_3_4_units",
        "bps_5plus_units",
        "bps_5plus_structures",
    ]:
        data[column] = parse_numeric_series(data[column])
    data = data.dropna(subset=["bps_total_units"]).copy()
    output = data[
        [
            "cbsa_code",
            "cbsa_title",
            "bps_total_units",
            "bps_1_unit",
            "bps_2_units",
            "bps_3_4_units",
            "bps_5plus_units",
            "bps_5plus_structures",
        ]
    ].copy()
    output["cbsa_title"] = output["cbsa_title"].astype(str).str.replace("*", "", regex=False).str.strip()
    output["year"] = year
    output["bps_source_file"] = Path(bps_annual_url(year)).name
    return output.sort_values(["cbsa_code"]).reset_index(drop=True)


def fetch_bps_cbsa(source: V2Source, session: requests.Session, years: list[int]) -> V2SourceStatus:
    frames: list[pd.DataFrame] = []
    for year in years:
        url = bps_annual_url(year)
        response = session.get(url, timeout=300)
        response.raise_for_status()
        if year <= 2018:
            frames.append(build_bps_frame_from_text(response.text, year))
        else:
            frames.append(build_bps_frame_from_excel(response.content, year))
    output = pd.concat(frames, ignore_index=True)
    output = output.drop_duplicates(subset=["cbsa_code", "year"], keep="first").sort_values(["cbsa_code", "year"])
    source.raw_file.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(source.raw_file, index=False)
    return existing_status(source)


def fetch_qcew_metro(source: V2Source, session: requests.Session, years: list[int]) -> V2SourceStatus:
    lookup = load_qcew_cbsa_lookup()
    area_map = {
        row.qcew_area_fips: (row.cbsa_code, row.cbsa_title)
        for row in lookup.drop_duplicates(subset=["qcew_area_fips"]).itertuples(index=False)
    }
    target_area_fips = set(area_map)
    cache_dir = source.raw_file.parent / "_qcew_year_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    frames: list[pd.DataFrame] = []
    for year in years:
        year_cache = cache_dir / f"bls_qcew_metro_{year}.csv"
        if year_cache.exists():
            frames.append(pd.read_csv(year_cache, dtype=str))
            continue
        year_chunks: list[pd.DataFrame] = []
        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                response = session.get(QCEW_ANNUAL_SINGLEFILE_TEMPLATE.format(year=year), timeout=300)
                response.raise_for_status()
                archive = ZipFile(BytesIO(response.content))
                member = next((name for name in archive.namelist() if name.lower().endswith(".csv")), None)
                if member is None:
                    raise DownloadError(f"QCEW archive for {year} did not contain a CSV payload.")
                year_chunks = []
                with archive.open(member) as handle:
                    for chunk in pd.read_csv(handle, dtype=str, chunksize=200000):
                        subset = chunk[
                            chunk["area_fips"].isin(target_area_fips)
                            & chunk["own_code"].astype(str).eq("0")
                            & chunk["industry_code"].astype(str).eq("10")
                            & chunk["agglvl_code"].astype(str).eq("40")
                            & chunk["qtr"].astype(str).eq("A")
                        ].copy()
                        if subset.empty:
                            continue
                        year_chunks.append(
                            subset[
                                [
                                    "area_fips",
                                    "year",
                                    "annual_avg_estabs",
                                    "annual_avg_emplvl",
                                    "total_annual_wages",
                                    "annual_avg_wkly_wage",
                                    "avg_annual_pay",
                                ]
                            ]
                        )
                break
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                if attempt == 3:
                    raise DownloadError(f"QCEW download failed for {year} after 3 attempts: {exc}") from exc
        if not year_chunks:
            detail = f" Last error: {last_error}" if last_error is not None else ""
            raise DownloadError(f"QCEW annual singlefile did not return any metro total rows for {year}.{detail}")
        year_frame = pd.concat(year_chunks, ignore_index=True)
        year_frame["cbsa_code"] = year_frame["area_fips"].map(lambda value: area_map[value][0])
        year_frame["cbsa_title"] = year_frame["area_fips"].map(lambda value: area_map[value][1])
        year_frame = year_frame.rename(columns={"area_fips": "qcew_area_fips"})
        year_frame.to_csv(year_cache, index=False)
        frames.append(year_frame)
    output = pd.concat(frames, ignore_index=True)
    output = output.drop_duplicates(subset=["cbsa_code", "year"], keep="first").sort_values(["cbsa_code", "year"])
    source.raw_file.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(source.raw_file, index=False)
    return existing_status(source)


def blocked_status(source: V2Source, message: str) -> V2SourceStatus:
    return V2SourceStatus(
        source_id=source.source_id,
        access=source.access,
        raw_file=source.raw_file.relative_to(PROJECT_ROOT).as_posix(),
        status="blocked_in_environment",
        priority=source.priority,
        geography=source.geography,
        row_count=None,
        min_year=None,
        max_year=None,
        message=message,
        url=source.url,
    )


def acquire_source(source: V2Source, session: requests.Session, years: list[int]) -> V2SourceStatus:
    if source.source_id == "natality_cdc_county" and source.raw_file.exists():
        row_count, _, _ = summarize_csv(source.raw_file)
        if row_count and row_count > 0:
            return existing_status(source)
    if source.raw_file.exists():
        row_count, _, _ = summarize_csv(source.raw_file)
        if row_count and row_count > 0 and file_covers_years(source.raw_file, years):
            return existing_status(source)
    if source.source_id == "natality_cdc_county":
        return V2SourceStatus(
            source_id=source.source_id,
            access=source.access,
            raw_file=source.raw_file.relative_to(PROJECT_ROOT).as_posix(),
            status="pending_manual_export",
            priority=source.priority,
            geography=source.geography,
            row_count=None,
            min_year=None,
            max_year=None,
            message="CDC WONDER county-year natality still requires a manual export into data/raw.",
            url=source.url,
        )
    if source.source_id in ACS_DATASET_BY_SOURCE:
        return fetch_acs_cbsa(source, session, years)
    if source.source_id == "fhfa_hpi_metro":
        return fetch_fhfa_hpi(source, session, years)
    if source.source_id == "hud_fmr_metro":
        return fetch_hud_fmr(source, session, years)
    if source.source_id == "cbsa_delineation_2023":
        return fetch_cbsa_crosswalk(source, session)
    if source.source_id == "bls_laus_metro":
        return fetch_bls_laus(source, session, years)
    if source.source_id == "census_bps_cbsa":
        return fetch_bps_cbsa(source, session, years)
    if source.source_id == "bls_qcew_metro":
        return fetch_qcew_metro(source, session, years)
    return blocked_status(source, "No acquisition rule is implemented for this V2 source yet.")


def write_status_doc(results: list[V2SourceStatus], output_path: Path) -> None:
    lines = [
        "# V2 Data Acquisition Status",
        "",
        "This file is generated from the V2 source manifest and reports the latest local acquisition state.",
        "",
        "Notes:",
        "",
        "- ACS uses `CENSUS_API_KEY` from `.env` when present.",
        "- Some Census file-server downloads can still fail independently of the API key because they are not API endpoints.",
        "",
        "| Source ID | Priority | Access | Geography | Raw file | Status | Years | Rows | Notes | URL |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for result in results:
        years = "-" if result.min_year is None or result.max_year is None else f"{result.min_year}-{result.max_year}"
        rows = "-" if result.row_count is None else str(result.row_count)
        lines.append(
            f"| `{result.source_id}` | `{result.priority}` | `{result.access}` | `{result.geography}` | `{result.raw_file}` | `{result.status}` | {years} | {rows} | {result.message} | {result.url} |"
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_download(
    manifest_path: Path,
    output_path: Path,
    strict: bool = False,
    years: list[int] | None = None,
    source_filter: set[str] | None = None,
) -> list[V2SourceStatus]:
    load_dotenv()
    sources = load_manifest(manifest_path)
    years = years or default_years()
    results: list[V2SourceStatus] = []
    with build_session() as session:
        for source in sources:
            if source_filter and source.source_id not in source_filter:
                continue
            try:
                result = acquire_source(source, session, years)
            except Exception as exc:  # noqa: BLE001
                result = V2SourceStatus(
                    source_id=source.source_id,
                    access=source.access,
                    raw_file=source.raw_file.relative_to(PROJECT_ROOT).as_posix(),
                    status="failed",
                    priority=source.priority,
                    geography=source.geography,
                    row_count=None,
                    min_year=None,
                    max_year=None,
                    message=str(exc),
                    url=source.url,
                )
            results.append(result)
    write_status_doc(results, output_path)
    if strict:
        allowed = {"present_local", "fallback_from_hud"}
        missing = [result for result in results if result.status not in allowed]
        if missing:
            source_ids = [result.source_id for result in missing]
            raise ValueError(f"Missing V2 raw inputs: {source_ids}")
    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=PROJECT_ROOT / "data" / "reference" / "v2_data_sources_manifest.csv",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "docs" / "v2_data_acquisition_status.md",
    )
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--source", action="append", dest="sources")
    parser.add_argument("--start-year", type=int, default=DEFAULT_START_YEAR)
    parser.add_argument("--end-year", type=int, default=DEFAULT_END_YEAR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_download(
        args.manifest,
        args.output,
        strict=args.strict,
        years=default_years(args.start_year, args.end_year),
        source_filter=set(args.sources) if args.sources else None,
    )


if __name__ == "__main__":
    main()
