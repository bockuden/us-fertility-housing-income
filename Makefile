PYTHON ?= python

.PHONY: help setup v3-download v3-clean v3-panel v3-econometric v3-event-study report verify-report test all

help:
	@echo "make setup          - install pinned Python dependencies"
	@echo "make report         - build the active V3 SIPP evidence package"
	@echo "make verify-report  - verify hashes in reports/published/v3"
	@echo "make test           - run the test suite"

setup:
	$(PYTHON) -m pip install -r requirements.txt
	$(PYTHON) -m pip install -e .

v3-download:
	$(PYTHON) -m fertility_housing data status --study v3

v3-clean:
	$(PYTHON) -m fertility_housing run --study v3 --steps clean

v3-panel: v3-clean
	$(PYTHON) -m fertility_housing run --study v3 --steps panel

v3-econometric: v3-panel
	$(PYTHON) -m fertility_housing run --study v3 --steps econometric

v3-event-study: v3-panel
	$(PYTHON) -m fertility_housing run --study v3 --steps event-study

report: v3-econometric v3-event-study
	$(PYTHON) -m fertility_housing report --study v3

verify-report:
	$(PYTHON) -m fertility_housing report --study v3 --verify

test:
	$(PYTHON) -m pytest -q

all: report
