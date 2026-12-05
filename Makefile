.PHONY: run test smoke
run:
	python scripts/run.py
smoke:
	python scripts/smoke.py
test:
	python -m unittest discover -s tests -v

