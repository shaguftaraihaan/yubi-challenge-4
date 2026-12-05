"""Evaluation utilities: per-violation P/R/F1, review-aware recall, bootstrap CIs."""
from __future__ import annotations

from typing import Dict, List, Sequence

import numpy as np

from .generator import LabelledCall
from .policy import VIOLATIONS, Verdict

NAMES = sorted(VIOLATIONS)


def _sets(v: Verdict):
    auto = set(v.violations)
    review = {f.violation for f in v.findings if f.needs_review}
    return auto, review


def to_matrices(data: Sequence[LabelledCall], verdicts: Dict[str, Verdict]):
    n = len(data)
    T = np.zeros((n, len(NAMES)), bool)
    A = np.zeros_like(T)
    R = np.zeros_like(T)
    idx = {k: i for i, k in enumerate(NAMES)}
    for i, lc in enumerate(data):
        for v in lc.truth.violations:
            T[i, idx[v]] = True
        auto, rev = _sets(verdicts[lc.call.call_id])
        for v in auto:
            A[i, idx[v]] = True
        for v in rev:
            if v in idx:
                R[i, idx[v]] = True
    return T, A, R


def prf(T, A):
    tp = (T & A).sum(0)
    fp = (~T & A).sum(0)
    fn = (T & ~A).sum(0)
    p = tp / np.maximum(1, tp + fp)
    r = tp / np.maximum(1, tp + fn)
    f = 2 * p * r / np.maximum(1e-9, p + r)
    return p, r, f, tp, fp, fn


def evaluate(data: Sequence[LabelledCall], verdicts: Dict[str, Verdict],
             n_boot: int = 300, seed: int = 0) -> dict:
    T, A, R = to_matrices(data, verdicts)
    p, r, f, tp, fp, fn = prf(T, A)
    # review-aware recall: a miss that landed in the human queue is not a silent miss
    caught = T & (A | R)
    rr = caught.sum(0) / np.maximum(1, T.sum(0))
    # micro metrics + bootstrap CI over calls
    def micro(Tm, Am):
        tp_ = (Tm & Am).sum(); fp_ = (~Tm & Am).sum(); fn_ = (Tm & ~Am).sum()
        P = tp_ / max(1, tp_ + fp_); Rr = tp_ / max(1, tp_ + fn_)
        return P, Rr, 2 * P * Rr / max(1e-9, P + Rr)
    mP, mR, mF = micro(T, A)
    rng = np.random.default_rng(seed)
    boots = []
    n = len(data)
    for _ in range(n_boot):
        ix = rng.integers(0, n, n)
        boots.append(micro(T[ix], A[ix])[2])
    lo, hi = np.percentile(boots, [2.5, 97.5])
    clean_truth = ~T.any(1)
    false_alarm_rate = float((A.any(1) & clean_truth).sum() / max(1, clean_truth.sum()))
    crit = [i for i, k in enumerate(NAMES) if VIOLATIONS[k] == "critical"]
    crit_silent_miss = int((T[:, crit] & ~A[:, crit] & ~R[:, crit]).any(1).sum())
    return {
        "n_calls": n,
        "per_violation": {
            k: dict(precision=float(p[i]), recall=float(r[i]), f1=float(f[i]),
                    recall_incl_review=float(rr[i]), support=int(T[:, i].sum()),
                    tp=int(tp[i]), fp=int(fp[i]), fn=int(fn[i]))
            for i, k in enumerate(NAMES)},
        "micro": dict(precision=float(mP), recall=float(mR), f1=float(mF),
                      f1_ci95=[float(lo), float(hi)]),
        "false_alarm_rate_on_clean_calls": false_alarm_rate,
        "review_rate": float(np.mean([verdicts[lc.call.call_id].needs_review for lc in data])),
        "critical_calls_silently_missed": crit_silent_miss,
        "critical_calls_total": int(T[:, crit].any(1).sum()),
    }
