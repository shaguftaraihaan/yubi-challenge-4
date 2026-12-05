"""CLI.   python -m voiceaudit run | audit | generate"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import time
from dataclasses import asdict
from typing import Dict, List

import numpy as np

from .generator import flatten_utterances, generate_dataset
from .metrics import evaluate
from .perception import Perceiver
from .pipeline import Pipeline
from .policy import Call, Turn, VIOLATIONS, SEVERITY_RANK
from .report import render

SEED = 7


# ------------------------------------------------------------------ io
def call_from_json(d: dict) -> Call:
    return Call(call_id=str(d["call_id"]), customer_id=str(d["customer_id"]),
                start_ts=int(d["start_ts"]), tz_offset_min=int(d.get("tz_offset_min", 330)),
                counterparty_verified=bool(d.get("counterparty_verified", True)),
                turns=tuple(Turn(t["speaker"], t["text"]) for t in d["turns"]),
                language=d.get("language", "en"))


def call_to_json(c: Call) -> dict:
    return {"call_id": c.call_id, "customer_id": c.customer_id, "start_ts": c.start_ts,
            "tz_offset_min": c.tz_offset_min, "counterparty_verified": c.counterparty_verified,
            "language": c.language, "turns": [{"speaker": t.speaker, "text": t.text} for t in c.turns]}


def verdict_digest(verdicts: Dict[str, object]) -> str:
    h = hashlib.sha256()
    for cid in sorted(verdicts):
        v = verdicts[cid]
        h.update(f"{cid}:{','.join(sorted(f'{f.violation}@{f.turn_index}:{int(f.needs_review)}' for f in v.findings))};".encode())
    return h.hexdigest()[:16]


def verdict_json(v, calls: Dict[str, Call]) -> dict:
    return {"call_id": v.call_id, "max_severity": v.max_severity, "needs_review": v.needs_review,
            "degraded": v.degraded,
            "findings": [dict(violation=f.violation, severity=f.severity, turn_index=f.turn_index,
                              evidence=f.evidence, needs_review=f.needs_review) for f in v.findings]}


# ------------------------------------------------------------------ run
def cmd_run(a):
    os.makedirs(a.out, exist_ok=True)
    M: dict = {"config": vars(a), "seed": SEED}
    t0 = time.perf_counter()

    print(f"[1/5] generating {a.n_train:,} training calls and fitting perception model ...")
    tr = generate_dataset(a.n_train, "train", SEED)
    X, y = flatten_utterances(tr)
    base = Perceiver("ml").fit(X, y)
    base.save(os.path.join(a.out, "model.joblib"))
    M["train"] = {"calls": a.n_train, "utterances": len(X), "unique_utterances": len(set(X))}

    print(f"[2/5] out-of-sample evaluation ({a.n_eval:,} calls x 3 splits x 3 perception modes) ...")
    evals: Dict[str, Dict[str, dict]] = {m: {} for m in ("lexicon", "ml", "ensemble")}
    examples: List[dict] = []
    for si, split in enumerate(("held", "adv", "blind", "blind2")):
        data = generate_dataset(a.n_eval, split, 100 + si)
        calls = [lc.call for lc in data]
        for mode in ("lexicon", "ml", "ensemble"):
            p = Perceiver(mode)
            p.__dict__.update({k: v for k, v in base.__dict__.items() if k not in ("mode", "_cache")})
            p._cache = {}
            pl = Pipeline(p, batch_size=1024).process(calls)
            vs = pl.finalize()
            assert pl.conservation_ok()
            evals[mode][split] = evaluate(data, vs)
            if mode == "ensemble" and split == "held":
                flagged = [v for v in vs.values() if v.max_severity == "critical"][:6]
                examples = [verdict_json(v, pl.calls) for v in flagged]
    M["eval"] = evals

    print(f"[3/5] throughput: {a.n_throughput:,} calls through the streaming pipeline "
          f"(+3% replayed duplicates, +1% malformed) ...")
    big = generate_dataset(a.n_throughput, "held", 999)
    calls = [lc.call for lc in big]
    rng = random.Random(1)
    stream: list = list(calls)
    stream += [rng.choice(calls) for _ in range(int(0.03 * len(calls)))]            # replays
    stream += [Call("", "x", 1, 0, True, (), "en") for _ in range(int(0.01 * len(calls)))]  # malformed
    rng.shuffle(stream)
    ens = Perceiver("ensemble")
    ens.__dict__.update({k: v for k, v in base.__dict__.items() if k not in ("mode", "_cache")})
    ens._cache = {}
    bs = 1024
    pl = Pipeline(ens, batch_size=bs)
    pl.process_threaded(stream)
    big_v = pl.finalize()
    s = pl.stats
    batch = np.array(s.batch_ms)
    M["throughput"] = dict(
        n_calls=len(calls), events_ingested=s.ingested, audited=s.audited, quarantined=s.quarantined,
        duplicates_dropped=s.duplicates_dropped, conservation_ok=pl.conservation_ok(),
        wall_s=s.wall_s, calls_per_sec=s.audited / s.wall_s, batch_size=bs,
        batch_ms_p50=float(np.percentile(batch, 50)), batch_ms_p99=float(np.percentile(batch, 99)),
        capacity_vs_100k_per_day=(s.audited / s.wall_s) / (100_000 / 86_400),
        max_queue_depth=s.max_queue_depth, alerts=len(pl.alerts),
        review_queue=len(pl.review_queue()),
        distinct_ids_equals_verdicts=(len(big_v) == len({c.call_id for c in calls})))
    assert M["throughput"]["distinct_ids_equals_verdicts"]

    print("[4/5] determinism check (shuffled arrival order, different batch size) ...")
    sub = calls[:8000]
    d1 = verdict_digest(Pipeline(ens, batch_size=256).process(sub).finalize())
    sh = sub[:]; random.Random(3).shuffle(sh)
    d2 = verdict_digest(Pipeline(ens, batch_size=1500).process(sh).finalize())
    M["determinism"] = dict(digest_a=d1, digest_b=d2, identical=(d1 == d2))
    assert d1 == d2, "order-dependence detected"

    print("[5/5] writing outputs ...")
    M["total_runtime_s"] = time.perf_counter() - t0
    json.dump(M, open(os.path.join(a.out, "metrics.json"), "w"), indent=2, default=str)
    with open(os.path.join(a.out, "sample_verdicts.jsonl"), "w") as f:
        for cid in sorted(big_v)[:200]:
            f.write(json.dumps(verdict_json(big_v[cid], pl.calls)) + "\n")
    render(M, examples, os.path.join(a.out, "report.html"))
    e = evals["ensemble"]
    print("\n=== SUMMARY (ensemble, micro-averaged) ===")
    for split in ("held", "adv", "blind", "blind2"):
        m = e[split]["micro"]
        print(f"{split:6s} P={m['precision']:.3f} R={m['recall']:.3f} F1={m['f1']:.3f} "
              f"CI95=[{m['f1_ci95'][0]:.3f},{m['f1_ci95'][1]:.3f}] review={e[split]['review_rate']:.1%}")
    t = M["throughput"]
    print(f"throughput {t['calls_per_sec']:,.0f} calls/s ({t['capacity_vs_100k_per_day']:,.0f}x the 100k/day need), "
          f"p99 batch {t['batch_ms_p99']:.0f} ms, conservation={t['conservation_ok']}, "
          f"deterministic={M['determinism']['identical']}")
    print(f"total runtime {M['total_runtime_s']:.0f}s -> {a.out}/report.html , {a.out}/metrics.json")


def cmd_audit(a):
    model = Perceiver.load(a.model)
    model.mode = "ensemble"
    calls, bad = [], 0
    for line in open(a.input, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            calls.append(call_from_json(json.loads(line)))
        except Exception:
            bad += 1
            calls.append(Call("", "", 0, 0, True, (), "en"))     # routed to dead-letter
    pl = Pipeline(model).process(calls)
    vs = pl.finalize()
    with open(a.output, "w") as f:
        for cid in sorted(vs):
            f.write(json.dumps(verdict_json(vs[cid], pl.calls)) + "\n")
    print(f"audited={pl.stats.audited} quarantined={pl.stats.quarantined} "
          f"duplicates={pl.stats.duplicates_dropped} alerts={len(pl.alerts)} review={len(pl.review_queue())} "
          f"-> {a.output}")


def cmd_generate(a):
    data = generate_dataset(a.n, a.split, a.seed)
    with open(a.output, "w") as f:
        for lc in data:
            f.write(json.dumps(call_to_json(lc.call)) + "\n")
    print(f"wrote {len(data)} calls -> {a.output}")


def cmd_serve(a):
    from .server import serve
    serve(a.host, a.port)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="voiceaudit")
    sp = ap.add_subparsers(dest="cmd")
    r = sp.add_parser("run", help="train, evaluate, benchmark, write report")
    r.add_argument("--out", default="out")
    r.add_argument("--n-train", type=int, default=6000)
    r.add_argument("--n-eval", type=int, default=4000)
    r.add_argument("--n-throughput", type=int, default=100_000)
    r.set_defaults(fn=cmd_run)
    u = sp.add_parser("audit", help="audit a JSONL file of calls")
    u.add_argument("--input", required=True)
    u.add_argument("--output", default="out/verdicts.jsonl")
    u.add_argument("--model", default="out/model.joblib")
    u.set_defaults(fn=cmd_audit)
    g = sp.add_parser("generate", help="generate synthetic calls as JSONL")
    g.add_argument("--n", type=int, default=100)
    g.add_argument("--split", default="held")
    g.add_argument("--seed", type=int, default=1)
    g.add_argument("--output", default="out/sample_calls.jsonl")
    g.set_defaults(fn=cmd_generate)
    s = sp.add_parser("serve", help="interactive web demo")
    s.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    s.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    s.set_defaults(fn=cmd_serve)
    a = ap.parse_args(argv)
    if not getattr(a, "fn", None):
        a = ap.parse_args(["run"])
    a.fn(a)


if __name__ == "__main__":
    main()
