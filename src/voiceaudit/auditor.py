"""Auditor: glue between perception (per-turn tags) and the deterministic policy."""
from __future__ import annotations

from typing import List, Sequence

from .perception import Perceiver
from .policy import Call, Finding, Verdict, evaluate_policy


def audit_calls(perceiver: Perceiver, calls: Sequence[Call]) -> List[Verdict]:
    """Audit a batch. All turns of all calls go through ONE vectorised predict."""
    items, spans = [], []
    for c in calls:
        spans.append((len(items), len(items) + len(c.turns)))
        items.extend((t.speaker, t.text) for t in c.turns)
    preds = perceiver.predict(items)
    out = []
    for c, (a, b) in zip(calls, spans):
        tags = [p[0] for p in preds[a:b]]
        unc = [p[1] for p in preds[a:b]]
        out.append(evaluate_policy(c, tags, unc))
    return out


def degraded_verdict(call: Call, reason: str) -> Verdict:
    """Fail-closed: if the model path breaks, the call is NOT passed as clean.
    It is routed to human review with a degraded marker (metadata rules still run)."""
    v = evaluate_policy(call, ["neutral"] * len(call.turns))
    # disclosures cannot be judged without perception -> drop those two (would be false alarms)
    v.findings = [f for f in v.findings if not f.violation.startswith("MISSING_")]
    v.findings.append(Finding("PERCEPTION_UNAVAILABLE", "critical",
                              None, f"perception unavailable: {reason}", needs_review=True))
    v.needs_review = True
    v.degraded = True
    return v
