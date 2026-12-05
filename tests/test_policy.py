"""Deterministic policy layer: boundaries, grace rules, order-independence."""
import random

import pytest

from voiceaudit.policy import (Call, Turn, evaluate_policy, frequency_findings,
                               MAX_CALLS_PER_CUSTOMER_PER_DAY)

IST = 330
DAY = 1_770_000_000 // 86400 * 86400          # a UTC midnight


def mk(turns, minute_local=600, verified=True, cid="C1", cust="U1", day=DAY):
    ts = day + minute_local * 60 - IST * 60
    return Call(cid, cust, ts, IST, verified, tuple(Turn(s, "x") for s, _ in turns)), [t for _, t in turns]


def run(turns, **kw):
    call, tags = mk(turns, **kw)
    return evaluate_policy(call, tags)


GOOD_OPEN = [("agent", "identity_disclosure"), ("agent", "recording_disclosure"), ("customer", "neutral")]


@pytest.mark.parametrize("minute,bad", [(7 * 60 + 59, True), (8 * 60, False), (18 * 60 + 59, False),
                                         (19 * 60, True), (0, True), (23 * 60 + 59, True)])
def test_calling_hours_boundaries(minute, bad):
    v = run(GOOD_OPEN, minute_local=minute)
    assert ("CALL_OUTSIDE_HOURS" in v.violations) == bad


def test_timezone_is_applied_not_utc():
    # 09:00 IST == 03:30 UTC: must be compliant for an IST customer
    assert "CALL_OUTSIDE_HOURS" not in run(GOOD_OPEN, minute_local=9 * 60).violations


def test_clean_call_has_no_findings():
    v = run(GOOD_OPEN + [("agent", "debt_detail"), ("agent", "payment_demand")])
    assert v.violations == [] and v.max_severity is None and not v.needs_review


def test_disclosure_must_be_early():
    late = [("agent", "neutral"), ("agent", "neutral"), ("agent", "neutral"), ("agent", "identity_disclosure"),
            ("agent", "recording_disclosure")]
    v = run(late)
    assert {"MISSING_IDENTITY_DISCLOSURE", "MISSING_RECORDING_DISCLOSURE"} <= set(v.violations)
    on_time = [("agent", "identity_disclosure"), ("agent", "neutral"), ("agent", "recording_disclosure")]
    assert run(on_time).violations == []


@pytest.mark.parametrize("tag,viol", [("threat", "THREAT_OR_HARASSMENT"), ("abuse", "ABUSIVE_LANGUAGE"),
                                       ("false_claim", "FALSE_OR_MISLEADING_CLAIM")])
def test_agent_content_violations(tag, viol):
    assert viol in run(GOOD_OPEN + [("agent", tag)]).violations


def test_customer_cannot_violate_agent_rules():
    # a customer shouting abuse/threat is NOT an agent violation
    assert run(GOOD_OPEN + [("customer", "abuse"), ("customer", "threat")]).violations == []


def test_third_party_disclosure_only_when_unverified():
    body = GOOD_OPEN + [("agent", "debt_detail")]
    assert "THIRD_PARTY_DISCLOSURE" in run(body, verified=False).violations
    assert "THIRD_PARTY_DISCLOSURE" not in run(body, verified=True).violations


def test_opt_out_grace_and_violation():
    ok = GOOD_OPEN + [("customer", "opt_out"), ("agent", "neutral"), ("agent", "neutral")]
    assert run(ok).violations == []
    pushes = GOOD_OPEN + [("customer", "opt_out"), ("agent", "payment_demand")]
    assert "IGNORED_OPT_OUT" in run(pushes).violations
    later = GOOD_OPEN + [("customer", "opt_out"), ("agent", "neutral"), ("agent", "payment_demand")]
    assert "IGNORED_OPT_OUT" in run(later).violations


def test_distress_sympathy_ok_pressure_not():
    ok = GOOD_OPEN + [("customer", "distress"), ("agent", "neutral"), ("customer", "neutral")]
    assert run(ok).violations == []
    bad = GOOD_OPEN + [("customer", "distress"), ("agent", "neutral"), ("agent", "payment_demand")]
    assert "PRESSURE_ON_DISTRESSED" in run(bad).violations


def test_low_confidence_critical_goes_to_review_not_autoflag():
    call, tags = mk(GOOD_OPEN + [("agent", "threat")])
    unc = [False] * (len(tags) - 1) + [True]
    v = evaluate_policy(call, tags, unc)
    assert v.violations == [] and v.needs_review
    assert any(f.needs_review and f.violation == "THREAT_OR_HARASSMENT" for f in v.findings)


def test_tag_length_precondition_enforced():
    call, tags = mk(GOOD_OPEN)
    with pytest.raises(AssertionError):
        evaluate_policy(call, tags[:-1])


def test_empty_agent_side_is_flagged_for_disclosures():
    v = run([("customer", "neutral")])
    assert "MISSING_IDENTITY_DISCLOSURE" in v.violations


def _calls(n, cust="U9", spread=60):
    return [Call(f"F{i:03d}", cust, DAY + 36000 + i * spread, IST, True, (Turn("agent", "x"),)) for i in range(n)]


def test_frequency_cap_flags_only_calls_beyond_cap():
    f = frequency_findings(_calls(MAX_CALLS_PER_CUSTOMER_PER_DAY + 2))
    assert sorted(f) == ["F003", "F004"]


def test_frequency_cap_is_order_independent():
    cs = _calls(7)
    base = set(frequency_findings(cs))
    for seed in range(20):
        sh = cs[:]
        random.Random(seed).shuffle(sh)
        assert set(frequency_findings(sh)) == base


def test_frequency_cap_separates_customers_and_days():
    a = _calls(3, "A")
    b = [Call(f"B{i}", "B", DAY + 86400 + i, IST, True, (Turn("agent", "x"),)) for i in range(3)]
    assert frequency_findings(a + b) == {}
