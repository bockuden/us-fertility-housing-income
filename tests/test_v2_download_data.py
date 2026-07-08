from src.v2_download_data import load_manifest, run_download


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
    results = run_download(manifest, docs, strict=False)
    assert results[0].status == "present_local"
    assert "acs" in docs.read_text(encoding="utf-8")

