import json

import pandas as pd
import pytest

from src import v3_publish_evidence as publisher


def test_publish_evidence_exports_only_aggregate_outputs(tmp_path, monkeypatch):
    tables = tmp_path / "tables"
    tables.mkdir()
    files = {
        "v3_panel_summary.csv": pd.DataFrame([{"row_count": 12, "person_count": 3}]),
        "v3_econometric_sample_summary.csv": pd.DataFrame([{"sample_name": "analysis", "rows": 8}]),
        "v3_econometric_model_summary.csv": pd.DataFrame([{"model_type": "pooled_ols", "spec_id": "pooled_ols_full", "rsquared": 0.04}, {"model_type": "twfe", "spec_id": "twfe_full", "rsquared": 0.0}]),
        "v3_econometric_key_coefficients.csv": pd.DataFrame([{"model_type": "pooled_ols", "term": "housing_pressure", "coef": 0.1}, {"model_type": "twfe", "term": "housing_pressure", "coef": 0.0}]),
        "v3_identification_diagnostics.csv": pd.DataFrame([{"twfe_status": "not_estimable"}]),
        "v3_event_study_summary.csv": pd.DataFrame([{"selected_candidate": "not_estimable"}]),
    }
    for name, frame in files.items():
        frame.to_csv(tables / name, index=False)
    monkeypatch.setattr(
        publisher,
        "PUBLISHED_TABLES",
        {
            "v3_panel_summary.csv": tables / "v3_panel_summary.csv",
            "v3_analysis_sample_summary.csv": tables / "v3_econometric_sample_summary.csv",
            "v3_pooled_model_summary.csv": tables / "v3_econometric_model_summary.csv",
            "v3_pooled_key_coefficients.csv": tables / "v3_econometric_key_coefficients.csv",
            "v3_identification_diagnostics.csv": tables / "v3_identification_diagnostics.csv",
            "v3_event_study_feasibility.csv": tables / "v3_event_study_summary.csv",
        },
    )

    publisher.publish_evidence(tmp_path / "published")

    manifest = json.loads((tmp_path / "published" / "manifest.json").read_text(encoding="utf-8"))
    assert (tmp_path / "published" / "v3_pooled_model_fit.png").exists()
    assert any(item["path"] == "v3_pooled_model_summary.csv" for item in manifest["files"])
    assert manifest["files"][0]["columns"] > 0
    assert manifest["command"] == "python src/v3_publish_evidence.py"
    assert set(pd.read_csv(tmp_path / "published" / "v3_pooled_model_summary.csv")["model_type"]) == {"pooled_ols"}
    publisher.verify_manifest(tmp_path / "published")


def test_validate_aggregate_table_rejects_person_identifiers(tmp_path):
    path = tmp_path / "unsafe.csv"
    pd.DataFrame([{"person_id": "private", "rows": 1}]).to_csv(path, index=False)

    with pytest.raises(ValueError, match="identifiers"):
        publisher.validate_aggregate_table(path)


def test_sha256_normalizes_text_line_endings(tmp_path):
    windows_text = tmp_path / "windows.csv"
    unix_text = tmp_path / "unix.csv"
    windows_text.write_bytes(b"column\r\nvalue\r\n")
    unix_text.write_bytes(b"column\nvalue\n")

    assert publisher.sha256(windows_text) == publisher.sha256(unix_text)
