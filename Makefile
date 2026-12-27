# Raw HMDA files and the pickled models live outside the repo, in ../policy-mirror-internal by default.
DATA ?= $(CURDIR)/../policy-mirror-internal
PY = .venv/bin/python
RAW = $(DATA)/raw

.PHONY: env check fetch scope power freeze test-open fairness site

env:
	uv venv -p 3.12 .venv && uv pip install --python $(PY) -r requirements.txt

check:
	.venv/bin/ruff check . && $(PY) -m pytest -q

fetch:
	$(PY) -m policymirror.fetch 2024 "$(RAW)" && $(PY) -m policymirror.fetch 2025 "$(RAW)"

scope:
	$(PY) -m policymirror.data artefacts/scope.json "$(RAW)"/hmda_2024_*.csv "$(RAW)"/hmda_2025_*.csv

power:
	$(PY) -m policymirror.fit power "$(RAW)"

freeze:           # refuses if artefacts/frozen.json exists
	$(PY) -m policymirror.fit freeze "$(RAW)" "$(DATA)/models.pkl"

test-open:        # runs once; refuses if artefacts/holdout_result.json exists
	$(PY) -m policymirror.evaluate test "$(RAW)" "$(DATA)/models.pkl"

fairness:
	$(PY) -m policymirror.evaluate fairness "$(RAW)" "$(DATA)/models.pkl"

site:
	$(PY) -m policymirror.render
