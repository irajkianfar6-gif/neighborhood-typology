.PHONY: install test p0 repro lint registry snapshot demo serve docker batch citywide

install:  ; pip install -e ".[api,dev]"
registry: ; nscope validate-registry
test:     ; pytest -q
p0:       ; pytest -q -m p0
repro:    ; pytest -q tests/reproducibility
lint:     ; ruff check src tests
snapshot: ; python scripts/make_synthetic_snapshot.py && nscope snapshot tests/reproducibility/snapshots/synthetic_hood --out data/outputs
demo:     ; nscope analyze --name "$(HOOD)" --city "$(CITY)" --period $(PERIOD)
serve:    ; nscope serve --port 8000
docker:   ; docker compose up --build
batch:    ; nscope batch --hoods hoods.yaml --period $(PERIOD) --citywide
citywide: ; nscope citywide --period $(PERIOD)
