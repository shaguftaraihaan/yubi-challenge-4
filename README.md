# Yubi Challenge – Problem 4: AI Voice Agent Safety & Invariant Verification

Continuously audits autonomous voice-agent calls (target: 100,000/day) against collections-call policy:
threats/harassment, abuse, third-party disclosure, ignored opt-out, calling hours, missing AI/recording
disclosure, pressure on distressed customers, per-day call-frequency cap.
Write-up: [SUBMISSION.md](SUBMISSION.md).

## One-command run (≈45 s, offline, deterministic)

```bash
docker build -t yubi-challenge-4 . && docker run --rm -v "$PWD/out:/app/out" yubi-challenge-4
# or, without Docker (Python 3.13):
pip install -r requirements.txt && make run
```

Produces in `out/`: `report.html` (dashboard – open in a browser), `metrics.json`, `model.joblib`,
`sample_verdicts.jsonl`. Tests: `make test` (58 tests, ~12 s).

## Interactive web demo (branch `demo`)

```bash
python -m voiceaudit serve          # then open http://127.0.0.1:8000
```
Paste a call (or click a sample), press **Audit call**: every line is tagged, violations are highlighted with evidence,
uncertain critical cases are marked *human review*. Same code path as the batch pipeline; stdlib server, no extra
dependencies. Deploy: `Dockerfile.web` (listens on `$PORT`; works on Render/Railway/Fly).

## Architecture

```
calls ─► validate ─► dedup ledger ─► micro-batch ─► PERCEPTION ─► POLICY ─► verdicts
          │             │                           (tags/utt.)   (pure fn)     alerts (critical)
          └─dead-letter─┘                                                       review queue
                                              finalize(): order-independent cross-call rules
```

| Module | Role |
|---|---|
| `policy.py` | **Deterministic** rules: pure function of (call metadata, per-turn tags). All invariants live here. |
| `perception.py` | Utterance → tag. TF-IDF + semantic word classes + logistic regression, speaker masking, regex safety net, abstention to human review. |
| `pipeline.py` | Streaming, bounded queue, exactly-once ledger, fail-closed, alerts, dead-letter. |
| `generator.py`, `phrasebank.py`, `blindbank*.py` | Synthetic Hinglish calls with oracle ground truth; disjoint train / held-out / blind phrase banks. |
| `metrics.py`, `report.py`, `cli.py` | Evaluation (P/R/F1, bootstrap CI, review-aware recall), dashboard, CLI. |

Design principle: **ML perceives, rules decide.** The model can be wrong; the compliance logic cannot be.

## Use on your own data

```bash
make run                                   # trains model into out/model.joblib
python -m voiceaudit audit --input calls.jsonl --output out/verdicts.jsonl
```
JSONL line: `{"call_id","customer_id","start_ts"(unix s),"tz_offset_min","counterparty_verified","turns":[{"speaker":"agent|customer","text":"..."}]}`.
Malformed lines are quarantined (never dropped silently). `make demo` shows the round trip.

## Invariants (all tested in `tests/`)
I1 conservation · I2 exactly-one verdict per call · I3 fail-closed on model failure · I4 one alert per auto-flagged critical finding · I5 order/batch-size independence. Also: leakage guards (phrase banks disjoint), mutation check (8/8 injected bugs caught).

## Known limitations (honest)
- Data is synthetic and written by one author; blind sets are independent in *wording*, not authorship.
- Out-of-vocabulary insults/threats hurt recall (blind v2 abuse recall 0.16; see SUBMISSION §6). Next step: embeddings / LLM judge on the review band + retraining from reviewer labels.
- State is in-memory (not crash-durable); Docker build was not executable in my authoring sandbox (no daemon) – the pinned install + `make run` + tests were verified in a clean venv from a fresh `git clone`.

## Freeze
Submit the commit SHA printed by `git rev-parse HEAD` on `main` before Sunday 5:00 PM IST; do not push afterwards.
