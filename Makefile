PYTHON ?= python

.PHONY: help setup v3-download v3-clean v3-panel v3-econometric v3-event-study report verify-report test all

help:
	@echo "make setup          - install pinned Python dependencies"
	@echo "make report         - build the active V3 SIPP evidence package"
	@echo "make verify-report  - verify hashes in reports/published/v3"
	@echo "make test           - run the test suite"

setup:
	$(PYTHON) -m pip install -r requirements.txt

v3-download:
	$(PYTHON) src/v3_download_data.py

v3-clean:
	$(PYTHON) src/v3_clean_data.py

v3-panel: v3-clean
	$(PYTHON) src/v3_panel.py

v3-econometric: v3-panel
	$(PYTHON) src/v3_econometric.py

v3-event-study: v3-panel
	$(PYTHON) -m src.v3_event_study

report: v3-econometric v3-event-study
	$(PYTHON) src/v3_publish_evidence.py

verify-report:
	$(PYTHON) src/v3_publish_evidence.py --verify

test:
	$(PYTHON) -m pytest -q

all: report
