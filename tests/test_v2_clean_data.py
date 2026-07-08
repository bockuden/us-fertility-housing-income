import pandas as pd

from src.v2_clean_data import clean_source


def test_clean_v2_natality_county_normalizes_codes_and_births(tmp_path):
    raw = tmp_path / "raw"
    interim = tmp_path / "interim"
    raw.mkdir()
    pd.DataFrame(
        [
            {"County Code": "1001", "County": "Autauga County", "Year": "2020", "Birth Count": "512"},
            {"Notes": "Footer note", "County Code": "", "County": "", "Year": "", "Birth Count": ""},
        ]
    ).to_csv(raw / "cdc_natality_county_year.csv", index=False)

    out = clean_source("natality_county", raw, interim)
    df = pd.read_csv(out, dtype={"county_fips": str})
    assert len(df) == 1
    assert df.loc[0, "county_fips"] == "01001"
    assert df.loc[0, "births"] == 512


def test_clean_v2_cbsa_crosswalk_normalizes_codes(tmp_path):
    raw = tmp_path / "raw"
    interim = tmp_path / "interim"
    raw.mkdir()
    pd.DataFrame(
        [
            {
                "CBSA Code": "10180",
                "CBSA Title": "Abilene, TX",
                "County Code": "48441",
                "County": "Taylor County",
                "State Code": "48",
                "State": "Texas",
            }
        ]
    ).to_csv(raw / "census_cbsa_delineation_2023.csv", index=False)

    out = clean_source("cbsa_crosswalk", raw, interim)
    df = pd.read_csv(out, dtype={"county_fips": str, "cbsa_code": str, "state_fips": str})
    assert df.loc[0, "county_fips"] == "48441"
    assert df.loc[0, "cbsa_code"] == "10180"
    assert df.loc[0, "state_fips"] == "48"
