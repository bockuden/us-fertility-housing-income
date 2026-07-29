from fertility_housing import cli
from fertility_housing.config import DEFAULT_CONFIG, PROJECT_ROOT, load_study_config


def test_v3_config_resolves_project_paths():
    config = load_study_config("v3")

    assert config.paths.root == PROJECT_ROOT
    assert config.paths.source_manifest == PROJECT_ROOT / "data" / "reference" / "v3_data_sources_manifest.csv"
    assert config.paths.published_dir == PROJECT_ROOT / "reports" / "published" / "v3"
    assert DEFAULT_CONFIG.exists()


def test_cli_dry_run_reports_the_full_v3_pipeline(capsys):
    cli.main(["run", "--study", "v3", "--dry-run"])

    assert "clean, panel, econometric, event-study, publish" in capsys.readouterr().out


def test_cli_report_dry_run_does_not_write_outputs(capsys):
    cli.main(["report", "--study", "v3", "--verify", "--dry-run"])

    assert "V3 report plan: verify" in capsys.readouterr().out


def test_cli_verifies_the_committed_v3_evidence_package(capsys):
    cli.main(["report", "--study", "v3", "--verify"])

    assert "verified V3 evidence package" in capsys.readouterr().out
