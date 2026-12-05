"""Guards against the generator/evaluation being circular or leaking."""
import random
import re

from voiceaudit import phrasebank as pb
from voiceaudit.blindbank import BLIND
from voiceaudit.blindbank2 import BLIND2
from voiceaudit.generator import generate_dataset
from voiceaudit.policy import TAGS, evaluate_policy


def _norm(s):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\{\w+\}", "", s.lower())).strip()


def test_phrase_banks_are_disjoint_across_splits():
    banks = {"train": pb.TRAIN, "held": pb.HELD, "blind": BLIND, "blind2": BLIND2}
    seen = {}
    for name, bank in banks.items():
        for tag, phrases in bank.items():
            for p in phrases:
                k = _norm(p)
                assert k not in seen, f"{p!r} appears in {name} and {seen[k]}"
                seen[k] = name


def test_composed_train_text_never_equals_a_heldout_phrase():
    held = {_norm(p) for b in (pb.HELD, BLIND, BLIND2) for ps in b.values() for p in ps}
    rng = random.Random(0)
    for tag in pb.COMPOSABLE:
        for _ in range(400):
            assert _norm(pb.compose(rng, tag)) not in held


def test_all_banks_cover_the_same_tag_inventory():
    for b in (pb.HELD, BLIND, BLIND2):
        assert set(b) == set(pb.TRAIN)


def test_generation_is_seed_deterministic():
    a = generate_dataset(300, "held", 5)
    b = generate_dataset(300, "held", 5)
    assert [lc.call.turns for lc in a] == [lc.call.turns for lc in b]
    assert generate_dataset(300, "held", 6)[0].call.turns != a[0].call.turns


def test_oracle_truth_matches_policy_on_true_tags():
    for lc in generate_dataset(500, "blind2", 3):
        v = evaluate_policy(lc.call, lc.tags)
        base = {x for x in lc.truth.violations if x != "CALL_FREQUENCY_CAP"}
        assert set(v.violations) == base
        assert all(t in TAGS for t in lc.tags)


def test_dataset_contains_every_violation_type():
    seen = {v for lc in generate_dataset(4000, "held", 2) for v in lc.truth.violations}
    assert len(seen) == 10
