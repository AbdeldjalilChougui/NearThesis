PY ?= python3

.PHONY: all fetch analyze build test scenario serve

all: fetch analyze build      ## fresh data -> analysis -> dashboard

fetch:                         ## download a new snapshot (network, ~3 min)
	$(PY) -m nearthesis fetch

analyze:                       ## offline: snapshot -> out/analysis.json + THESIS.md
	$(PY) -m nearthesis analyze

build:                         ## offline: -> docs/ static dashboard
	$(PY) -m nearthesis build

test:
	$(PY) -m unittest discover -s tests -v

scenario:
	$(PY) -m nearthesis scenario

serve:                         ## optional: serve docs/ on http://localhost:8000
	$(PY) -m http.server -d docs 8000
