from src.v3_download_data import build_status_frame, load_manifest, write_status_doc


def test_load_manifest_resolves_relative_paths_from_manifest_directory(tmp_path):
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "source_id,raw_file,access,url,role,granularity,priority,description\n"
        "sipp,data/raw/portable_sipp_fixture.zip,direct_download,https://example.com,primary_panel,person_month,primary,SIPP\n",
        encoding="utf-8",
    )

    raw_path = tmp_path / "data" / "raw" / "portable_sipp_fixture.zip"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(b"")

    sources = load_manifest(manifest)
    assert sources[0].raw_file == raw_path.resolve()

    frame = build_status_frame(sources, base_dir=tmp_path)
    assert frame.loc[0, "status"] == "present_local"
    assert frame.loc[0, "raw_file"] == "data/raw/portable_sipp_fixture.zip"

    output = tmp_path / "docs" / "v3_data_acquisition_status.md"
    write_status_doc(frame, output)
    assert output.exists()


def test_load_manifest_uses_explicit_base_dir_for_project_relative_paths(tmp_path):
    manifest = tmp_path / "data" / "reference" / "manifest.csv"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(
        "source_id,raw_file,access,url,role,granularity,priority,description\n"
        "sipp,data/raw/project_relative_fixture.zip,direct_download,https://example.com,primary_panel,person_month,primary,SIPP\n",
        encoding="utf-8",
    )
    raw_path = tmp_path / "data" / "raw" / "project_relative_fixture.zip"
    raw_path.parent.mkdir(parents=True)
    raw_path.write_bytes(b"")

    sources = load_manifest(manifest, base_dir=tmp_path)

    assert sources[0].raw_file == raw_path.resolve()
    assert build_status_frame(sources, base_dir=tmp_path).loc[0, "status"] == "present_local"


def test_build_status_frame_handles_missing_external_absolute_path(tmp_path):
    missing_path = (tmp_path.parent / "external-missing.zip").resolve()
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "source_id,raw_file,access,url,role,granularity,priority,description\n"
        f"sipp,{missing_path.as_posix()},direct_download,https://example.com,primary_panel,person_month,primary,SIPP\n",
        encoding="utf-8",
    )

    frame = build_status_frame(load_manifest(manifest), base_dir=tmp_path)

    assert frame.loc[0, "status"] == "missing_local"
    assert frame.loc[0, "raw_file"] == missing_path.as_posix()

