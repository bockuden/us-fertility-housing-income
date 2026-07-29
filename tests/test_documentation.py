import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = (
    PROJECT_ROOT / "README.md",
    PROJECT_ROOT / "docs" / "running.md",
    PROJECT_ROOT / "docs" / "data_acquisition.md",
    PROJECT_ROOT / "docs" / "studies" / "v1_state_year.md",
    PROJECT_ROOT / "docs" / "studies" / "v2_metro_year.md",
    PROJECT_ROOT / "docs" / "studies" / "v3_sipp_panel.md",
)


def test_core_documentation_links_resolve_locally():
    pattern = re.compile(r"!?\[[^]]*\]\(([^)]+)\)")
    for document in DOCUMENTS:
        text = document.read_text(encoding="utf-8")
        for target in pattern.findall(text):
            if target.startswith(("http://", "https://", "#")):
                continue
            relative_path = target.split("#", maxsplit=1)[0]
            assert (document.parent / relative_path).exists(), f"Broken link in {document}: {target}"


def test_makefile_builds_and_verifies_the_v3_evidence_package():
    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "Report generation will be added" not in makefile
    assert "report: v3-econometric v3-event-study" in makefile
    assert "-m fertility_housing report --study v3 --verify" in makefile
