from src.v3_download_data import build_status_frame, load_manifest, write_status_doc


def test_build_status_frame_marks_missing_and_present(tmp_path):
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "source_id,raw_file,access,url,role,granularity,priority,description\n"
        "sipp,data/raw/sipp_2024_primary_puf.zip,direct_download,https://example.com,primary_panel,person_month,primary,SIPP\n",
        encoding="utf-8",
    )

    raw_path = tmp_path / "data" / "raw" / "sipp_2024_primary_puf.zip"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(b"")

    sources = load_manifest(manifest)
    frame = build_status_frame(sources)
    assert frame.loc[0, "status"] == "present_local"

    output = tmp_path / "docs" / "v3_data_acquisition_status.md"
    write_status_doc(frame, output)
    assert output.exists()

