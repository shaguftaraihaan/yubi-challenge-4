"""System invariants I1-I5 of the streaming pipeline."""
import random

import pytest

from voiceaudit.generator import generate_dataset
from voiceaudit.policy import CRITICAL, Call, Turn
from voiceaudit.pipeline import Pipeline, call_fingerprint
from voiceaudit.cli import verdict_digest


@pytest.fixture(scope="module")
def calls():
    return [lc.call for lc in generate_dataset(1500, "held", 21)]


def test_I1_conservation_with_dupes_and_garbage(model, calls):
    rng = random.Random(0)
    stream = list(calls) + [rng.choice(calls) for _ in range(100)] \
        + [Call("", "x", 1, 0, True, ()) for _ in range(20)] + ["not-a-call", None, 42]
    rng.shuffle(stream)
    pl = Pipeline(model, batch_size=200).process(stream)
    pl.finalize()
    s = pl.stats
    assert pl.conservation_ok()
    assert s.ingested == len(stream)
    assert s.duplicates_dropped == 100
    assert s.quarantined == 23
    assert s.audited == len(calls)


def test_I2_exactly_one_verdict_per_distinct_call(model, calls):
    stream = list(calls) + list(calls[:300])
    vs = Pipeline(model, batch_size=128).process(stream).finalize()
    assert len(vs) == len(calls) and set(vs) == {c.call_id for c in calls}


def test_conflicting_duplicate_id_is_quarantined_not_overwritten(model, calls):
    a = calls[0]
    b = Call(a.call_id, a.customer_id, a.start_ts, a.tz_offset_min, a.counterparty_verified,
             tuple(Turn(t.speaker, t.text + " changed") for t in a.turns))
    assert call_fingerprint(a) != call_fingerprint(b)
    pl = Pipeline(model).process([a, b])
    assert pl.stats.audited == 1 and pl.stats.quarantined == 1
    assert pl.dead_letter[0][1] == "conflicting duplicate call_id"
    assert pl.calls[a.call_id] is a


@pytest.mark.parametrize("bad,reason", [
    (Call("", "u", 1, 0, True, (Turn("agent", "x"),)), "missing id"),
    (Call("a", "u", 1, 0, True, ()), "empty transcript"),
    (Call("a", "u", 1, 0, True, (Turn("robot", "x"),)), "unknown speaker"),
    (Call("a", "u", 1, 9999, True, (Turn("agent", "x"),)), "invalid tz offset"),
    (Call("a", "u", -5, 0, True, (Turn("agent", "x"),)), "invalid timestamp"),
])
def test_malformed_events_go_to_dead_letter_with_reason(model, bad, reason):
    pl = Pipeline(model).process([bad])
    assert pl.stats.quarantined == 1 and pl.dead_letter[0][1] == reason and pl.conservation_ok()


def test_I3_fail_closed_when_perception_breaks(calls):
    class Boom:
        def predict(self, items):
            raise RuntimeError("model server down")

    pl = Pipeline(Boom(), batch_size=50).process(calls[:120])
    vs = pl.finalize()
    assert len(vs) == 120 and pl.stats.degraded == 120
    assert all(v.degraded and v.needs_review for v in vs.values())      # never silently "clean"
    assert pl.review_queue() == sorted(vs)


def test_I4_one_alert_per_critical_finding(model, calls):
    pl = Pipeline(model, batch_size=300).process(calls)
    expected = sum(1 for v in pl.verdicts.values() for f in v.findings
                   if f.severity == CRITICAL and not f.needs_review)
    assert len(pl.alerts) == expected and expected > 0
    assert len(set(pl.alerts)) == len(pl.alerts)           # no alert fired twice


def test_alert_callback_receives_each_alert(model, calls):
    seen = []
    Pipeline(model, on_alert=lambda cid, f: seen.append((cid, f.violation))).process(calls[:400])
    assert all(isinstance(x[0], str) for x in seen)


def test_I5_determinism_across_order_and_batching(model, calls):
    d0 = verdict_digest(Pipeline(model, batch_size=64).process(calls).finalize())
    for seed, bs in [(1, 1), (2, 333), (3, 4096)]:
        sh = calls[:]
        random.Random(seed).shuffle(sh)
        assert verdict_digest(Pipeline(model, batch_size=bs).process(sh).finalize()) == d0


def test_threaded_equals_sequential_and_queue_is_bounded(model, calls):
    seq = verdict_digest(Pipeline(model, batch_size=256).process(calls).finalize())
    pl = Pipeline(model, batch_size=256, queue_size=32)
    pl.process_threaded(calls)
    assert verdict_digest(pl.finalize()) == seq
    assert pl.stats.max_queue_depth <= 32                    # back-pressure, not unbounded buffering


def test_empty_stream_is_a_noop(model):
    pl = Pipeline(model).process([])
    assert pl.finalize() == {} and pl.conservation_ok() and pl.stats.batches == 0


def test_frequency_amendment_applies_even_when_calls_arrive_in_different_batches(model):
    base = 1_770_000_000 // 86400 * 86400 + 40000
    cs = [Call(f"Q{i}", "same", base + i * 30, 330, True,
               (Turn("agent", "Hello, I am an AI assistant from Finserve Capital."),
                Turn("agent", "This call is recorded for quality."))) for i in range(5)]
    vs = Pipeline(model, batch_size=1).process(cs[::-1]).finalize()
    flagged = sorted(c for c, v in vs.items() if "CALL_FREQUENCY_CAP" in v.violations)
    assert flagged == ["Q3", "Q4"]
