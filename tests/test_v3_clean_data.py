from io import BytesIO
from zipfile import ZipFile

import pandas as pd

from src.v3_clean_data import clean_sipp_source, infer_column_map, load_column_map, read_tabular_file


def test_read_tabular_file_reads_zipped_pipe_delimited(tmp_path):
    raw_path = tmp_path / "sipp_2024_primary_puf.zip"
    with ZipFile(raw_path, "w") as archive:
        archive.writestr("sipp_2024_primary_puf.txt", "SSUID|YEAR|MONTH|FERTILITY|HOUSING_BURDEN\n1|2024|1|1|0.25\n")

    frame = read_tabular_file(raw_path)
    assert list(frame.columns) == ["SSUID", "YEAR", "MONTH", "FERTILITY", "HOUSING_BURDEN"]
    assert frame.loc[0, "YEAR"] == "2024"


def test_infer_column_map_matches_aliases():
    frame = pd.DataFrame(columns=["ssuid", "spanel", "monthcode", "tyear_fb", "tceb"])
    mapping = infer_column_map(frame)
    assert mapping["person_id"] == "ssuid"
    assert mapping["panel_year"] == "spanel"
    assert mapping["month"] == "monthcode"
    assert mapping["first_birth_year"] == "tyear_fb"
    assert mapping["children_ever_born"] == "tceb"


def test_clean_sipp_source_builds_canonical_table(tmp_path):
    raw_path = tmp_path / "sipp_2024_primary_puf.zip"
    with ZipFile(raw_path, "w") as archive:
        archive.writestr(
            "sipp_2024_primary_puf.txt",
            "SSUID|PNUM|ERESIDENCEID|SPANEL|SWAVE|MONTHCODE|TCEB|TYEAR_FB|HOUSING_BURDEN|TPTOTINC|TAGE\n"
            "0001|101|A1|2024|1|1|0||0.25|5000|30\n"
            "0001|101|A1|2024|1|2|1|2024|0.30|5100|30\n",
        )

    output_path = tmp_path / "interim" / "sipp_2024_person_month_clean.csv"
    cleaned_path, diagnostics = clean_sipp_source(raw_path, output_path, strict=True)
    assert cleaned_path == output_path
    assert diagnostics["row_count"] == 2

    frame = pd.read_csv(cleaned_path)
    assert list(frame["person_id"]) == ["0001-101", "0001-101"]
    assert list(frame["household_id"]) == ["0001-A1", "0001-A1"]
    assert list(frame["panel_year"]) == [2024, 2024]
    assert list(frame["birth_history"]) == [0, 1]
    assert list(frame["birth_event"]) == [0, 1]
    assert list(frame["time_key"]) == ["2024-01", "2024-02"]
    assert list(frame["month"]) == [1, 2]
