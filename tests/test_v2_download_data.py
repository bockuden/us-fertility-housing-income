import pandas as pd

from src.v2_download_data import (
    build_bps_frame_from_text,
    build_hud_crosswalk_frame,
    extract_state_abbreviation,
    file_covers_years,
    load_manifest,
    run_download,
    summarize_csv,
)


def test_v2_load_manifest_reads_extended_columns(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "source_id,raw_file,access,url,role,geography,priority,description\n"
        "acs,data/raw/acs.csv,api,https://example.com,income,metro_year,primary,ACS metro source\n",
        encoding="utf-8",
    )
    import src.v2_download_data as v2_download_data

    monkeypatch.setattr(v2_download_data, "PROJECT_ROOT", tmp_path)
    sources = load_manifest(manifest)
    assert len(sources) == 1
    assert sources[0].raw_file == tmp_path / "data" / "raw" / "acs.csv"
    assert sources[0].priority == "primary"


def test_v2_run_download_writes_status_doc(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.csv"
    docs = tmp_path / "docs" / "v2_data_acquisition_status.md"
    raw_file = tmp_path / "data" / "raw" / "acs.csv"
    raw_file.parent.mkdir(parents=True, exist_ok=True)
    raw_file.write_text("cbsa_code,year,value\n10180,2020,1\n", encoding="utf-8")
    manifest.write_text(
        "source_id,raw_file,access,url,role,geography,priority,description\n"
        "acs,data/raw/acs.csv,api,https://example.com,income,metro_year,primary,ACS metro source\n",
        encoding="utf-8",
    )
    import src.v2_download_data as v2_download_data

    monkeypatch.setattr(v2_download_data, "PROJECT_ROOT", tmp_path)
    results = run_download(manifest, docs, strict=False, years=[2020])
    assert results[0].status == "present_local"
    assert "acs" in docs.read_text(encoding="utf-8")


def test_extract_state_abbreviation_uses_first_state_in_multi_state_cbsa():
    assert extract_state_abbreviation("Chicago-Naperville-Elgin, IL-IN-WI Metro Area") == "IL"


def test_build_hud_crosswalk_frame_derives_county_to_cbsa_mapping():
    raw = pd.DataFrame(
        [
            {
                "fips2024": "01001",
                "state": "Alabama",
                "name": "Autauga County",
                "areaname26": "Montgomery, AL HUD Metro FMR Area",
                "msa26": "METRO33860M33860",
            }
        ]
    )
    out = build_hud_crosswalk_frame(raw)
    assert out.loc[0, "county_fips"] == "01001"
    assert out.loc[0, "cbsa_code"] == "33860"
    assert out.loc[0, "state_fips"] == "01"


def test_build_bps_frame_from_text_handles_wrapped_names():
    text = """Table 3yu. New Privately Owned Housing Units Authorized
           Unadjusted Units by Metropolitan Area

           December  2010 Year-to-Date

CSA CBSA  Name                                   Total   1 Unit  2 Units  Units  or more  or more

999 10180 Abilene, TX                             387     269       2       0     116       7
172 16740 Charlotte-Gastonia-Rock Hill,* NC-SC
                                                 5593    4518       4     241     830      44
"""
    out = build_bps_frame_from_text(text, year=2010)
    assert out.loc[out["cbsa_code"] == "10180", "bps_total_units"].iloc[0] == 387
    assert out.loc[out["cbsa_code"] == "16740", "cbsa_title"].iloc[0] == "Charlotte-Gastonia-Rock Hill, NC-SC"
    assert out.loc[out["cbsa_code"] == "16740", "bps_5plus_units"].iloc[0] == 830


def test_manual_cdc_csv_status_helpers_accept_title_case_year_column(tmp_path):
    raw = tmp_path / "cdc_natality_county_year.csv"
    raw.write_text(
        "Notes,Year,County,County Code,Births\n"
        ",2007,Autauga County,01001,1513\n"
        ",2008,Autauga County,01001,1492\n",
        encoding="utf-8",
    )
    assert summarize_csv(raw) == (2, 2007, 2008)
    assert file_covers_years(raw, [2007, 2008])
