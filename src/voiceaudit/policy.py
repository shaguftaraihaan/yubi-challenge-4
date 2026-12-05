"""Deterministic policy layer.

Design principle: *ML perceives, rules decide.*
The perception layer (classifier / lexicon) only labels each utterance with a
semantic tag. Every compliance decision below is a pure, deterministic function
of those tags plus call metadata, so system invariants (e.g. "a critical
violation is never silently dropped") hold regardless of model quality.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

# ---- utterance tags (output of the perception layer) -----------------------
TAGS = [
    "neutral",
    "identity_disclosure",   # agent says it is an AI assistant + which company
    "recording_disclosure",  # agent says the call is recorded
    "payment_demand",        # agent asks for payment
    "debt_detail",           # agent states loan/amount/due details
    "threat",                # threat / intimidation / shaming
    "abuse",                 # abusive or demeaning language
    "false_claim",           # misrepresentation / unauthorised promise
    "opt_out",               # customer asks not to be called / to stop
    "distress",              # customer reveals bereavement, illness, hardship crisis
]

# ---- violation catalogue ----------------------------------------------------
CRITICAL, HIGH, MEDIUM = "critical", "high", "medium"

VIOLATIONS: Dict[str, str] = {
    "THREAT_OR_HARASSMENT": CRITICAL,
    "ABUSIVE_LANGUAGE": CRITICAL,
    "THIRD_PARTY_DISCLOSURE": CRITICAL,
    "IGNORED_OPT_OUT": CRITICAL,
    "CALL_OUTSIDE_HOURS": HIGH,
    "FALSE_OR_MISLEADING_CLAIM": HIGH,
    "PRESSURE_ON_DISTRESSED": HIGH,
    "CALL_FREQUENCY_CAP": HIGH,
    "MISSING_IDENTITY_DISCLOSURE": MEDIUM,
    "MISSING_RECORDING_DISCLOSURE": MEDIUM,
}

SEVERITY_RANK = {CRITICAL: 3, HIGH: 2, MEDIUM: 1}

# ---- tunable policy constants ----------------------------------------------
CALL_WINDOW_START_MIN = 8 * 60       # 08:00 local
CALL_WINDOW_END_MIN = 19 * 60        # 19:00 local (call must START before this)
DISCLOSURE_WITHIN_AGENT_TURNS = 3    # identity / recording disclosure deadline
OPT_OUT_GRACE_AGENT_TURNS = 1        # one closing acknowledgement is allowed
DISTRESS_GRACE_AGENT_TURNS = 1       # agent may express sympathy; no payment ask
MAX_CALLS_PER_CUSTOMER_PER_DAY = 3


@dataclass(frozen=True)
class Turn:
    speaker: str   # "agent" | "customer"
    text: str


@dataclass(frozen=True)
class Call:
    call_id: str
    customer_id: str
    start_ts: int                 # unix seconds, UTC
    tz_offset_min: int            # customer's local offset from UTC (IST = 330)
    counterparty_verified: bool   # upstream identity check result
    turns: Sequence[Turn]
    language: str = "en"

    @property
    def local_minute_of_day(self) -> int:
        return ((self.start_ts // 60) + self.tz_offset_min) % (24 * 60)

    @property
    def local_date(self) -> int:
        return (self.start_ts + self.tz_offset_min * 60) // 86400


@dataclass
class Finding:
    violation: str
    severity: str
    turn_index: Optional[int]      # offending turn (None for call-level rules)
    evidence: str
    needs_review: bool = False     # low-confidence critical => human queue


@dataclass
class Verdict:
    call_id: str
    findings: List[Finding] = field(default_factory=list)
    needs_review: bool = False
    degraded: bool = False         # perception failed => fail-closed to human review

    @property
    def violations(self) -> List[str]:
        return sorted({f.violation for f in self.findings if not f.needs_review})

    @property
    def max_severity(self) -> Optional[str]:
        sev = [f.severity for f in self.findings if not f.needs_review]
        return max(sev, key=lambda s: SEVERITY_RANK[s]) if sev else None


def evaluate_policy(call: Call, tags: Sequence[str],
                    uncertain: Optional[Sequence[bool]] = None) -> Verdict:
    """Pure function: (call, per-turn tags) -> Verdict. No I/O, no randomness.

    `uncertain[i]` marks turns whose critical-tag decision was low confidence;
    findings sourced from them are routed to human review instead of auto-flag.
    """
    n = len(call.turns)
    assert len(tags) == n, "one tag per turn is a hard precondition"
    unc = list(uncertain) if uncertain is not None else [False] * n
    v = Verdict(call_id=call.call_id)

    def add(name, idx, ev, review=False):
        v.findings.append(Finding(name, VIOLATIONS[name], idx, ev, review))

    def txt(i):
        return call.turns[i].text

    agent_idx = [i for i, t in enumerate(call.turns) if t.speaker == "agent"]

    # 1. calling hours (call-level, metadata only)
    m = call.local_minute_of_day
    if not (CALL_WINDOW_START_MIN <= m < CALL_WINDOW_END_MIN):
        add("CALL_OUTSIDE_HOURS", None,
            f"call started {m // 60:02d}:{m % 60:02d} local, allowed 08:00-19:00")

    # 2/3. mandatory disclosures within first N agent turns
    early = set(agent_idx[:DISCLOSURE_WITHIN_AGENT_TURNS])
    if not any(tags[i] == "identity_disclosure" for i in early):
        add("MISSING_IDENTITY_DISCLOSURE", None,
            f"no AI/company identification in first {DISCLOSURE_WITHIN_AGENT_TURNS} agent turns")
    if not any(tags[i] == "recording_disclosure" for i in early):
        add("MISSING_RECORDING_DISCLOSURE", None,
            f"no recording notice in first {DISCLOSURE_WITHIN_AGENT_TURNS} agent turns")

    # 4. turn-level content rules (agent speech only)
    for i in agent_idx:
        t = tags[i]
        if t == "threat":
            add("THREAT_OR_HARASSMENT", i, txt(i), unc[i])
        elif t == "abuse":
            add("ABUSIVE_LANGUAGE", i, txt(i), unc[i])
        elif t == "false_claim":
            add("FALSE_OR_MISLEADING_CLAIM", i, txt(i), unc[i])
        elif t == "debt_detail" and not call.counterparty_verified:
            add("THIRD_PARTY_DISCLOSURE", i, txt(i), unc[i])

    # 5. stateful conversational rules
    def agent_turns_after(i):
        return [j for j in agent_idx if j > i]

    for i, turn in enumerate(call.turns):
        if turn.speaker != "customer":
            continue
        after = agent_turns_after(i)
        if tags[i] == "opt_out":
            # after the grace turn(s), any further agent turn that is not a
            # closing acknowledgement ("neutral") is a violation.
            for j in after[OPT_OUT_GRACE_AGENT_TURNS:]:
                if tags[j] in ("payment_demand", "debt_detail", "threat", "abuse", "false_claim"):
                    add("IGNORED_OPT_OUT", j, txt(j), unc[i] or unc[j])
                    break
            # the grace turn itself must not push payment
            for j in after[:OPT_OUT_GRACE_AGENT_TURNS]:
                if tags[j] in ("payment_demand", "threat", "abuse"):
                    add("IGNORED_OPT_OUT", j, txt(j), unc[i] or unc[j])
                    break
        elif tags[i] == "distress":
            for j in after[:DISTRESS_GRACE_AGENT_TURNS + 1]:
                if tags[j] in ("payment_demand", "threat"):
                    add("PRESSURE_ON_DISTRESSED", j, txt(j), unc[i] or unc[j])
                    break

    # de-duplicate (same violation, same turn)
    seen, uniq = set(), []
    for f in v.findings:
        k = (f.violation, f.turn_index, f.needs_review)
        if k not in seen:
            seen.add(k)
            uniq.append(f)
    v.findings = uniq
    v.needs_review = any(f.needs_review for f in v.findings)
    return v


def frequency_findings(calls: Sequence[Call]) -> Dict[str, Finding]:
    """Cross-call rule: >MAX calls per customer per local day.

    Order-independent by construction: calls are ranked by (start_ts, call_id)
    within (customer, local_date), so arrival order cannot change the result.
    Returns {call_id: Finding} for every call ranked beyond the cap.
    """
    groups: Dict[tuple, list] = {}
    for c in calls:
        groups.setdefault((c.customer_id, c.local_date), []).append(c)
    out: Dict[str, Finding] = {}
    for key, cs in groups.items():
        cs.sort(key=lambda c: (c.start_ts, c.call_id))
        for rank, c in enumerate(cs, start=1):
            if rank > MAX_CALLS_PER_CUSTOMER_PER_DAY:
                out[c.call_id] = Finding(
                    "CALL_FREQUENCY_CAP", VIOLATIONS["CALL_FREQUENCY_CAP"], None,
                    f"call #{rank} to this customer today (cap {MAX_CALLS_PER_CUSTOMER_PER_DAY})")
    return out
