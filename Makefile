PY ?= python3
export PYTHONPATH := src

.PHONY: run test docker-run demo serve clean

## one command: train, out-of-sample evaluation, 100k-call throughput run, HTML report (~35 s)
run:
	$(PY) -m voiceaudit run --out out

test:
	$(PY) -m pytest -q

## fully containerised run; results land in ./out
docker-run:
	docker build -t yubi-challenge-4 .
	docker run --rm -v "$(CURDIR)/out:/app/out" yubi-challenge-4

## audit your own JSONL transcripts with the trained model (run `make run` first)
demo:
	$(PY) -m voiceaudit generate --n 200 --split blind2 --output out/sample_calls.jsonl
	$(PY) -m voiceaudit audit --input out/sample_calls.jsonl --output out/verdicts.jsonl

## interactive web UI on http://127.0.0.1:8000
serve:
	$(PY) -m voiceaudit serve

clean:
	rm -rf out/* .pytest_cache
	touch out/.gitkeep
