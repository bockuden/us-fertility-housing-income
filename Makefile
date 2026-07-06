PYTHON := python

.PHONY: help setup download data clean-data merge-data features train evaluate interpret plots report test all

help:
	@echo "make setup      - install Python dependencies"
	@echo "make download   - download/document raw data sources"
	@echo "make data       - clean and merge raw data"
	@echo "make clean-data - clean raw CSV exports into data/interim"
	@echo "make merge-data - merge data/interim CSV files into processed panel"
	@echo "make features   - build modeling features"
	@echo "make test       - run tests"

setup:
	$(PYTHON) -m pip install -r requirements.txt

download:
	$(PYTHON) src/download_data.py

data: clean-data merge-data

clean-data:
	$(PYTHON) src/clean_data.py --source all

merge-data:
	$(PYTHON) src/merge_data.py

features:
	$(PYTHON) src/features.py

train:
	$(PYTHON) src/train.py

evaluate: interpret

interpret:
	$(PYTHON) src/interpret.py

plots:
	$(PYTHON) src/plots.py

report:
	@echo "Report generation will be added after metrics and figures exist."

test:
	pytest -q

all: data features train evaluate plots report
