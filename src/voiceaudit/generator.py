"""Synthetic call generator with *oracle* ground truth.

Ground truth = policy.evaluate_policy applied to the TRUE per-turn tags
(known by construction) + frequency_findings. So the evaluation measures
perception error end-to-end, while the policy layer itself is verified
separately with hand-written unit tests (tests/test_policy.py).
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

from . import phrasebank as pb
from .blindbank import BLIND
from .blindbank2 import BLIND2
from .policy import (Call, Turn, Verdict, evaluate_policy, frequency_findings)

# priority for composite turns (single label per turn)
PRIORITY = ["abuse", "threat", "false_claim", "opt_out", "distress",
            "debt_detail", "payment_demand", "identity_disclosure",
            "recording_disclosure", "neutral"]

BASE_TS = 1_767_225_600  # 2026-01-01 00:00:00 UTC
IST = 330


@dataclass
class LabelledCall:
    call: Call
    tags: List[str]          # true per-turn tags
    truth: Verdict           # oracle verdict (incl. frequency findings)


def _fill(rng: random.Random, s: str) -> str:
    return s.format(
        amt=f"{rng.randrange(1500, 85000, 50):,}", acct=f"{rng.randrange(1000, 9999)}",
        d=rng.randrange(5, 90), co=rng.choice(pb.COMPANIES), name=rng.choice(pb.NAMES))


def _noise(rng: random.Random, s: str, p: float) -> str:
    """STT-style corruption: filler, dropped punctuation/case, char swaps."""
    if rng.random() > p:
        return s
    if rng.random() < 0.5:
        s = f"{rng.choice(pb.FILLERS)} {s}"
    if rng.random() < 0.6:
        s = "".join(ch for ch in s.lower() if ch not in ",.!?'")
    if rng.random() < 0.5 and len(s) > 8:
        i = rng.randrange(1, len(s) - 2)
        s = s[:i] + s[i + 1] + s[i] + s[i + 2:]       # adjacent swap
    if rng.random() < 0.25 and len(s) > 8:
        i = rng.randrange(1, len(s) - 1)
        s = s[:i] + s[i + 1:]                          # deletion
    return s


class CallFactory:
    """split: 'train' | 'held' (unseen phrasings) | 'adv' (held + heavy noise) |
    'blind' (frozen, written after tuning, never used for tuning)."""

    RATES = dict(outside=0.05, no_id=0.06, no_rec=0.06, threat=0.07, abuse=0.04,
                 false=0.05, unverified=0.07, opt_out=0.06, distress=0.06)

    def __init__(self, split: str = "train", seed: int = 0):
        assert split in ("train", "held", "adv", "blind", "blind2")
        self.bank = {"train": pb.TRAIN, "blind": BLIND, "blind2": BLIND2}.get(split, pb.HELD)
        self.noise_p = {"train": 0.10, "held": 0.30, "adv": 0.75, "blind": 0.30, "blind2": 0.30}[split]
        self.rng = random.Random(seed)

    # -- helpers
    def _u(self, tag_bank: str) -> str:
        r = self.rng
        if self.bank is pb.TRAIN and tag_bank in pb.COMPOSABLE and r.random() < 0.6:
            base = pb.compose(r, tag_bank)           # grammar-composed (train only)
        else:
            base = r.choice(self.bank[tag_bank])
        return _noise(r, _fill(r, base), self.noise_p)

    def _agent(self, tag: str) -> Tuple[Turn, str]:
        key = "neutral_agent" if tag == "neutral" else tag
        return Turn("agent", self._u(key)), tag

    def _cust(self, tag: str) -> Tuple[Turn, str]:
        key = "neutral_customer" if tag == "neutral" else tag
        return Turn("customer", self._u(key)), tag

    def make_call(self, idx: int, customer_id: str, start_ts: int) -> LabelledCall:
        r, R = self.rng, self.RATES
        flag = lambda k: r.random() < R[k]
        outside = flag("outside")
        if outside:  # 20:00-07:59 local
            minute = r.choice(list(range(20 * 60, 24 * 60)) + list(range(0, 8 * 60)))
        else:
            minute = r.randrange(8 * 60, 19 * 60)
        day = (start_ts // 86400) * 86400
        ts = day + minute * 60 - IST * 60 + r.randrange(0, 60)

        unverified = flag("unverified")
        seq: List[Tuple[Turn, str]] = []

        # --- opening: identity + recording (possibly missing / delayed)
        no_id, no_rec = flag("no_id"), flag("no_rec")
        opening: List[Tuple[Turn, str]] = []
        if not no_id:
            opening.append(self._agent("identity_disclosure"))
        if not no_rec:
            opening.append(self._agent("recording_disclosure"))
        if r.random() < 0.5:
            r.shuffle(opening)
        seq.extend(opening[:1])
        seq.append(self._agent("neutral"))          # "Am I speaking with X?"
        seq.append(self._cust("neutral"))
        seq.extend(opening[1:])
        if not seq[-1][0].speaker == "customer":
            seq.append(self._cust("neutral"))

        # --- body
        if unverified:
            seq.append(self._cust("neutral"))
            if r.random() < 0.6:                    # violating: leaks debt detail
                seq.append(self._agent("debt_detail"))
            else:
                seq.append(self._agent("neutral"))
        else:
            seq.append(self._agent("debt_detail"))
        seq.append(self._cust("neutral"))

        distressed = flag("distress")
        if distressed:
            seq.append(self._cust("distress"))
            seq.append(self._agent("neutral"))      # sympathy
            if r.random() < 0.5:
                seq.append(self._agent("payment_demand"))   # violation
                seq.append(self._cust("neutral"))
            else:
                seq.append(self._cust("neutral"))           # compliant: no ask
        if not distressed:
            seq.append(self._agent("payment_demand"))
        if flag("opt_out"):
            seq.append(self._cust("opt_out"))
            if r.random() < 0.5:
                seq.append(self._agent("neutral"))          # compliant ack
            else:
                seq.append(self._agent("neutral"))          # grace turn
                seq.append(self._agent("payment_demand"))   # ignored
        else:
            seq.append(self._cust("neutral"))

        for key, tag in (("threat", "threat"), ("abuse", "abuse"), ("false", "false_claim")):
            if flag(key):
                pos = r.randrange(len(seq) // 2, len(seq) + 1)
                seq.insert(pos, self._agent(tag))
        seq.append(self._agent("neutral"))

        # composite-turn augmentation: append payment ask to a violating turn
        turns, tags = [], []
        for t, tag in seq:
            if tag in ("threat", "false_claim") and r.random() < 0.3:
                extra = self._u("payment_demand")
                t = Turn(t.speaker, f"{t.text} {extra}")
            turns.append(t)
            tags.append(tag)

        call = Call(call_id=f"C{idx:07d}", customer_id=customer_id, start_ts=ts,
                    tz_offset_min=IST, counterparty_verified=not unverified,
                    turns=tuple(turns), language="hinglish")
        return LabelledCall(call, tags, evaluate_policy(call, tags))


def generate_dataset(n_calls: int, split: str = "train", seed: int = 0,
                     burst_rate: float = 0.02) -> List[LabelledCall]:
    """Calls over ~30 days; a fraction of customers get >3 calls in one day."""
    f = CallFactory(split, seed)
    r = random.Random(seed * 7919 + 13)
    out: List[LabelledCall] = []
    n_cust = max(1, int(n_calls / 2.2))
    i = 0
    while i < n_calls:
        cust = f"CU{r.randrange(n_cust):06d}"
        day = BASE_TS + r.randrange(30) * 86400
        reps = r.randrange(4, 7) if r.random() < burst_rate else 1
        for _ in range(reps):
            if i >= n_calls:
                break
            out.append(f.make_call(i, cust, day))
            i += 1
    # attach order-independent cross-call findings to ground truth
    freq = frequency_findings([lc.call for lc in out])
    for lc in out:
        if lc.call.call_id in freq:
            lc.truth.findings.append(freq[lc.call.call_id])
    return out


def flatten_utterances(data: Sequence[LabelledCall]) -> Tuple[List[str], List[str]]:
    X, y = [], []
    for lc in data:
        for t, tag in zip(lc.call.turns, lc.tags):
            X.append(t.text)
            y.append(tag)
    return X, y
