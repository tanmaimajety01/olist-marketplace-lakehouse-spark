PY ?= python
export PYTHONPATH := src

.PHONY: setup data build charts test clean

setup:
	$(PY) -m pip install -r requirements.txt

data:
	$(PY) scripts/download_data.py

build:            ## bronze -> silver -> data quality -> gold -> results/
	$(PY) -m olist_lakehouse.pipeline

charts:           ## re-render docs/charts/*.svg from results/
	$(PY) -m olist_lakehouse.charts

test:
	$(PY) -m pytest -q tests

clean:
	rm -rf data/lake derby.log spark-warehouse
