import pandas as pd

from src.clean_data import clean_source


def test_clean_source_normalizes_state_contract(tmp_path):
    raw = tmp_path / "raw"
    interim = tmp_path / "interim"
    ref = tmp_path / "ref"
    raw.mkdir()
    ref.mkdir()
    (ref / "state_fips.csv").write_text("state_fips,state_abbr,state_name\n01,AL,Alabama\n", encoding="utf-8")
    pd.DataFrame([{"state": "Alabama", "year": "2020", "fertility_rate": "58.1"}]).to_csv(raw / "cdc_natality_state_year.csv", index=False)
    out = clean_source("fertility", raw, interim, ref / "state_fips.csv")
    df = pd.read_csv(out, dtype={"state_fips": str})
    assert df.loc[0, "state_fips"] == "01"
    assert df.loc[0, "fertility_rate"] == 58.1


def test_clean_source_drops_cdc_footer_rows(tmp_path):
    raw = tmp_path / "raw"
    interim = tmp_path / "interim"
    ref = tmp_path / "ref"
    raw.mkdir()
    ref.mkdir()
    (ref / "state_fips.csv").write_text("state_fips,state_abbr,state_name\n01,AL,Alabama\n", encoding="utf-8")
    pd.DataFrame(
        [
            {"state": "Alabama", "year": "2020", "fertility_rate": "58.1"},
            {"Notes": "Footer note from CDC export", "state": "", "year": "", "fertility_rate": ""},
        ]
    ).to_csv(raw / "cdc_natality_state_year.csv", index=False)
    out = clean_source("fertility", raw, interim, ref / "state_fips.csv")
    df = pd.read_csv(out, dtype={"state_fips": str})
    assert len(df) == 1
    assert df.loc[0, "state_name"] == "Alabama"
