# Problem 4 – AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Shagufta Raihaan
**Institution & Roll Identifier:** Vellore Institute of Technology, Amaravati | 23BCE20337
**GitHub Repository Link:** https://github.com/shaguftaraihaan/yubi-challenge-4 *(confirm URL)*
**Target Commit Hash:** *(filled in at freeze; see README "Freeze")*

## 1. Problem Definition
Audit ~100,000 autonomous voice-agent calls/day for policy and safety breaches (threats, abuse, third-party disclosure, ignored opt-out, calling hours, mandatory disclosures, pressure on distressed customers, call-frequency cap). Missing a critical breach is costly; false alarms bury reviewers. So the system must be correct by construction, fail closed, and say "I'm unsure" instead of guessing.

## 2. Solution Approach with usecase
Compliance officer's view: calls stream in → each gets exactly one verdict with the offending turn quoted → critical findings alert immediately → uncertain calls land in a human-review queue → dashboard (`out/report.html`) shows precision/recall, review load, evidence.
- **Trade-off:** *ML perceives, rules decide.* A model only tags each utterance; every compliance decision is a pure function of tags + metadata. Rationale: policy is auditable and testable exactly; model errors cannot corrupt invariants.
- **Trade-off:** abstention. Low-confidence critical tags go to review, not auto-flag: fewer silent misses, more reviewer load.

## 3. User Interface Design
Dependency-free static HTML dashboard: KPI tiles, per-violation precision/recall bars (severity-coloured), baseline comparison with 95% CIs, sample flagged calls with evidence. JSONL in/out CLI (`audit`) for integration.

## 4. System Architecture & Technical Approach
`ingest → validate → dedup ledger → micro-batch → perception → policy → verdict store / alerts / review / dead-letter → finalize()`.
- **Perception:** TF-IDF (char 2–5 + word 1–2 + semantic word-class n-grams) → multinomial logistic regression, speaker-masked labels, memoised on normalised text; narrow regex safety net for critical tags. Chosen for ~µs/utterance inference, offline operation, and inspectability; transformer/LLM judge deliberately omitted (3-minute offline budget).
- **Policy:** 10 violation types, IST-aware hour window, "first 3 agent turns" disclosure rule, 1-turn grace after opt-out/distress.
- **Cross-call rule:** frequency cap ranks calls by (start_ts, call_id) per customer-day, so arrival order cannot change results.

## 5. Invariants, Concurrency & Edge Conditions
I1 conservation (ingested = audited + quarantined + duplicates); I2 exactly one verdict per call_id; I3 fail-closed (perception crash ⇒ review, never "clean"); I4 one alert per auto-flagged critical finding; I5 verdicts identical under shuffled order/any batch size/threaded vs sequential. 58 tests, incl. hour-boundary tests (07:59/08:00/18:59/19:00), conflicting duplicate IDs, malformed events, empty stream, bounded-queue back-pressure, randomized property tests, and **leakage tests** (train/held/blind phrase banks provably disjoint). Mutation check: 8/8 injected bugs caught.

## 6. Empirical Benchmarks & Performance Metrics
Synthetic Hinglish calls, seed 7, 2 vCPU, Python 3.13; evaluation = 4,000 calls/split, ≈40% contain ≥1 violation (enriched). Ground truth = policy applied to true tags.

| Split (ensemble) | Micro-F1 [95% CI] | Review rate |
|---|---|---|
| held-out phrasing | 0.961 [0.954, 0.968] | 1.6% |
| + heavy ASR noise | 0.944 | 1.5% |
| blind v1 (used for error analysis → validation) | 0.733 | 15.7% |
| **blind v2 (final, evaluated once)** | **0.712 [0.696, 0.726]** | 24.2% |

Baselines on blind v2: regex-only 0.155; ML-only 0.734. Ensemble cuts silently-missed critical calls (held 65→28 of 677; blind v2 283→236 of 718) at the price of review load.
**Honest weakness:** unseen vocabulary. Blind-v2 abuse recall is 0.16 (new insults), threat recall 0.46 (0.78 incl. review). I report this rather than tune to it.
**Throughput:** 100k calls (+3% replays, +1% malformed) in 12–15 s ≈ 6,700–8,300 calls/s, ≥5,800× the 100k/day requirement; p99 1,024-call batch 182–236 ms. Full `make run`: ~43 s.

## 7. Trade-Off Analysis & Scalability Limits
Linear model: speed/offline/explainability vs. semantic generalisation. In-memory ledger/state: simple vs. not crash-durable. At 10× (1M/day) throughput is not the bottleneck; first limits are (1) human-review volume (fix: active-learning retrain from reviewer labels, embedding or LLM judge only on the review band), (2) single-process state (fix: partition by customer_id, keyed state store, write-ahead ledger), (3) concept-lexicon coverage/drift (fix: monitor OOV rate). With another week: real transcripts, multilingual ASR noise, calibration curves, durable queue.

## 8. AI Assistance Audit Log
Claude (Anthropic) assisted design and code. Flaws found and fixed:
1. First classifier scored F1≈0.2 on unseen wording: 6 phrases/tag ⇒ pure n-gram memorisation. Diagnosed via confusion matrix; added compositional grammar + word-class features.
2. Regex `don't call` fired on "Don't call my office number" → 800+ false opt-outs. Narrowed to "… call me"; added scoped-preference hard negatives.
3. Word-class dict silently let later classes overwrite earlier ones ("system" made recordings look like AI disclosures). Found by error listing; removed.
4. Generator never produced compliant distress calls (payment ask always appended). Found by reading samples.
