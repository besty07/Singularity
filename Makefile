PY := $(shell if [ -x .venv/Scripts/python ]; then echo .venv/Scripts/python; else echo .venv/bin/python; fi)
.PHONY: test seed run dev cache
test:
	cd backend && ../$(PY) -m pytest -q tests
	cd frontend && npx vitest run
seed:
	cd backend && ../$(PY) -m app.seed
cache:
	$(PY) scripts/build_route_cache.py
run:
	./run.sh
dev:
	./run.sh dev
