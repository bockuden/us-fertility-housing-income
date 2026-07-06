from src.download_data import load_manifest, run_download

def test_load_manifest_reads_sources(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.csv"
    manifest.write_text("source_id,raw_file,access,url,description\nacs,data/raw/acs.csv,api,https://example.com,ACS\n", encoding="utf-8")
    import src.download_data as download_data
    monkeypatch.setattr(download_data, "PROJECT_ROOT", tmp_path)
    sources = load_manifest(manifest)
    assert len(sources) == 1
    assert sources[0].raw_file == tmp_path / "data" / "raw" / "acs.csv"

def test_run_download_writes_doc(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.csv"
    docs = tmp_path / "docs" / "data_acquisition.md"
    manifest.write_text("source_id,raw_file,access,url,description\nacs,data/raw/acs.csv,api,https://example.com,ACS\n", encoding="utf-8")
    import src.download_data as download_data
    monkeypatch.setattr(download_data, "PROJECT_ROOT", tmp_path)
    run_download(manifest, docs, strict=False)
    assert "acs" in docs.read_text(encoding="utf-8")
