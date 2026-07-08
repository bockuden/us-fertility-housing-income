from io import BytesIO
from zipfile import ZipFile

from src.download_data import build_bls_series_id, load_dotenv, load_manifest, read_bea_zip_table, run_download


def test_load_manifest_reads_sources(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.csv"
    manifest.write_text("source_id,raw_file,access,url,description\nacs,data/raw/acs.csv,api,https://example.com,ACS\n", encoding="utf-8")
    import src.download_data as download_data

    monkeypatch.setattr(download_data, "PROJECT_ROOT", tmp_path)
    sources = load_manifest(manifest)
    assert len(sources) == 1
    assert sources[0].raw_file == tmp_path / "data" / "raw" / "acs.csv"


def test_load_dotenv_sets_missing_env_var(tmp_path, monkeypatch):
    env_path = tmp_path / ".env"
    env_path.write_text("CENSUS_API_KEY=test-key\n", encoding="utf-8")
    monkeypatch.delenv("CENSUS_API_KEY", raising=False)
    load_dotenv(env_path)
    assert __import__("os").environ["CENSUS_API_KEY"] == "test-key"


def test_run_download_writes_doc_and_local_provenance(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.csv"
    docs = tmp_path / "docs" / "data_acquisition.md"
    mapping = tmp_path / "state_fips.csv"
    manifest.write_text("source_id,raw_file,access,url,description\nacs,data/raw/acs.csv,api,https://example.com,ACS\n", encoding="utf-8")
    mapping.write_text("state_fips,state_name\n01,Alabama\n", encoding="utf-8")
    import src.download_data as download_data

    monkeypatch.setattr(download_data, "PROJECT_ROOT", tmp_path)
    run_download(manifest, docs, strict=False, years=[2024], mapping_path=mapping)

    provenance = tmp_path / "data" / "raw" / "source_provenance.json"
    assert "acs" in docs.read_text(encoding="utf-8")
    assert provenance.exists()


def test_build_bls_series_id_uses_state_fips():
    assert build_bls_series_id("11") == "LAUST110000000000003"


def test_read_bea_zip_table_finds_csv_with_expected_columns():
    archive_buffer = BytesIO()
    with ZipFile(archive_buffer, "w") as archive:
        archive.writestr(
            "SAINC.csv",
            "GeoFips,GeoName,LineCode,Description,Unit,2024\n01000,Alabama,30,Per capita personal income (dollars),Dollars,50000\n",
        )

    frame, member = read_bea_zip_table(archive_buffer.getvalue())
    assert member == "SAINC.csv"
    assert {"geofips", "geoname", "linecode", "description", "unit", "2024"} <= set(frame.columns)
