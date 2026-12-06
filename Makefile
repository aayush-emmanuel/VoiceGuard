.PHONY: run test smoke evaluate evaluate-semantics benchmark data-fetch data-import api-demo
run:
	python scripts/run.py
smoke:
	python scripts/smoke.py
test:
	python -m unittest discover -s tests -v
evaluate:
	python scripts/evaluate.py --count 80
evaluate-semantics:
	python scripts/evaluate_semantics.py
benchmark:
	python scripts/benchmark.py
data-fetch:
	python scripts/fetch_data.py
data-import:
	python scripts/import_corpora.py --count 50
api-demo:
	python scripts/demo_api.py
