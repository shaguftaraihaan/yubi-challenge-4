"""Randomised property tests: the policy layer must be total, deterministic and monotone."""
import random

from voiceaudit.policy import (CRITICAL, SEVERITY_RANK, TAGS, VIOLATIONS, Call, Turn, evaluate_policy)

AGENT = ["neutral", "identity_disclosure", "recording_disclosure", "payment_demand", "debt_detail",
         "threat", "abuse", "false_claim"]
CUST = ["neutral", "opt_out", "distress"]


def rand_call(rng):
    n = rng.randrange(1, 25)
    sp = [rng.choice(["agent", "customer"]) for _ in range(n)]
    tags = [rng.choice(AGENT if s == "agent" else CUST) for s in sp]
    c = Call("R", "U", 1_770_000_000 + rng.randrange(86400), rng.choice([330, 0, -300, 60]),
             rng.random() < 0.8, tuple(Turn(s, f"t{i}") for i, s in enumerate(sp)))
    return c, tags


def test_total_and_well_formed_on_random_inputs():
    rng = random.Random(1)
    for _ in range(3000):
        c, tags = rand_call(rng)
        v = evaluate_policy(c, tags)
        for f in v.findings:
            assert f.violation in VIOLATIONS or f.violation == "PERCEPTION_UNAVAILABLE"
            assert f.severity == VIOLATIONS[f.violation]
            assert f.turn_index is None or 0 <= f.turn_index < len(c.turns)
            if f.turn_index is not None and f.violation in {"THREAT_OR_HARASSMENT", "ABUSIVE_LANGUAGE"}:
                assert c.turns[f.turn_index].speaker == "agent"
        assert (v.max_severity is None) == (not v.violations)


def test_deterministic():
    rng = random.Random(2)
    for _ in range(500):
        c, tags = rand_call(rng)
        a, b = evaluate_policy(c, tags), evaluate_policy(c, tags)
        assert [(f.violation, f.turn_index) for f in a.findings] == [(f.violation, f.turn_index) for f in b.findings]


def test_monotone_adding_an_agent_threat_never_removes_findings():
    rng = random.Random(3)
    for _ in range(800):
        c, tags = rand_call(rng)
        before = set(evaluate_policy(c, tags).violations)
        c2 = Call(c.call_id, c.customer_id, c.start_ts, c.tz_offset_min, c.counterparty_verified,
                  tuple(c.turns) + (Turn("agent", "t"),))
        after = set(evaluate_policy(c2, tags + ["threat"]).violations)
        assert before <= after and "THREAT_OR_HARASSMENT" in after


def test_a_critical_tag_always_surfaces_a_critical_finding():
    rng = random.Random(4)
    for _ in range(1500):
        c, tags = rand_call(rng)
        v = evaluate_policy(c, tags)
        if any(t in ("threat", "abuse") and c.turns[i].speaker == "agent" for i, t in enumerate(tags)):
            assert v.max_severity == CRITICAL


def test_uncertainty_flag_never_hides_a_finding_entirely():
    rng = random.Random(5)
    for _ in range(1000):
        c, tags = rand_call(rng)
        sure = evaluate_policy(c, tags)
        unsure = evaluate_policy(c, tags, [True] * len(tags))
        # same set of (violation, turn) pairs - uncertainty only re-routes, never deletes
        key = lambda v: {(f.violation, f.turn_index) for f in v.findings}
        assert key(sure) == key(unsure)
