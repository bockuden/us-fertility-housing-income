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


def test_clean_v2_acs_cbsa_profile_coerces_numeric_columns(tmp_path):
    raw = tmp_path / "raw"
    interim = tmp_path / "interim"
    raw.mkdir()
    pd.DataFrame(
        [
            {
                "CBSA Code": "10180",
                "CBSA Title": "Abilene, TX Metro Area",
                "Year": "2024",
                "Median Household Income": "63,390",
                "Median Gross Rent": "812",
                "Median Home Value": "201000",
                "Total Population": "181969",
                "Female 15 44": "35000",
                "ACS Dataset": "acs_acs1",
            }
        ]
    ).to_csv(raw / "acs_1y_cbsa_profile.csv", index=False)

    out = clean_source("acs_cbsa_1y", raw, interim)
    df = pd.read_csv(out, dtype={"cbsa_code": str})
    assert df.loc[0, "cbsa_code"] == "10180"
    assert df.loc[0, "median_household_income"] == 63390
    assert df.loc[0, "female_15_44"] == 35000


def test_clean_v2_qcew_metro_preserves_area_fips_and_numeric_metrics(tmp_path):
    raw = tmp_path / "raw"
    interim = tmp_path / "interim"
    raw.mkdir()
    pd.DataFrame(
        [
            {
                "CBSA Code": "10180",
                "CBSA Title": "Abilene, TX Metro Area",
                "QCEW Area FIPS": "C1018",
                "Year": "2024",
                "Annual Avg Estabs": "5,002",
                "Annual Avg Emplvl": "74,282",
                "Total Annual Wages": "4,128,261,214",
                "Annual Avg Wkly Wage": "1,069",
                "Avg Annual Pay": "55,532",
            }
        ]
    ).to_csv(raw / "bls_qcew_metro.csv", index=False)

    out = clean_source("bls_qcew_metro", raw, interim)
    df = pd.read_csv(out, dtype={"cbsa_code": str, "qcew_area_fips": str})
    assert df.loc[0, "cbsa_code"] == "10180"
    assert df.loc[0, "qcew_area_fips"] == "C1018"
    assert df.loc[0, "annual_avg_emplvl"] == 74282
