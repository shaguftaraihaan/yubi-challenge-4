"""Streaming audit pipeline with exactly-once verdict semantics.

   producer -> [bounded queue] -> validate -> dedup ledger -> micro-batch audit
            -> verdict store + alerts + review queue + dead-letter
            -> finalize(): order-independent cross-call rules (frequency cap)

Invariants (all asserted in tests/test_pipeline.py):
  I1 conservation : ingested == audited + quarantined + duplicates_dropped
  I2 exactly-once : every distinct valid call_id has exactly ONE final verdict
  I3 fail-closed  : perception failure => call goes to review, never "clean"
  I4 critical     : every non-review critical finding produced exactly one alert
  I5 determinism  : final verdicts independent of arrival order / batch size
"""
from __future__ import annotations

import hashlib
import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional

from .auditor import audit_calls, degraded_verdict
from .perception import Perceiver
from .policy import (CRITICAL, Call, Finding, Verdict, frequency_findings)

_SENTINEL = object()


def call_fingerprint(c: Call) -> str:
    h = hashlib.sha1()
    h.update(f"{c.call_id}|{c.customer_id}|{c.start_ts}|{c.tz_offset_min}|{c.counterparty_verified}".encode())
    for t in c.turns:
        h.update(f"|{t.speaker}:{t.text}".encode())
    return h.hexdigest()


def validate(c) -> Optional[str]:
    """Returns a reason string if the event is unusable, else None."""
    if not isinstance(c, Call):
        return "not a Call"
    if not c.call_id or not c.customer_id:
        return "missing id"
    if not c.turns:
        return "empty transcript"
    if any(t.speaker not in ("agent", "customer") for t in c.turns):
        return "unknown speaker"
    if any((not isinstance(t.text, str)) for t in c.turns):
        return "non-text turn"
    if not (-720 <= c.tz_offset_min <= 840):
        return "invalid tz offset"
    if c.start_ts <= 0:
        return "invalid timestamp"
    return None


@dataclass
class Stats:
    ingested: int = 0
    audited: int = 0
    quarantined: int = 0
    duplicates_dropped: int = 0
    degraded: int = 0
    batches: int = 0
    wall_s: float = 0.0
    max_queue_depth: int = 0
    batch_ms: List[float] = field(default_factory=list)


@dataclass
class Pipeline:
    perceiver: Perceiver
    batch_size: int = 512
    queue_size: int = 4096
    on_alert: Optional[Callable[[str, Finding], None]] = None

    verdicts: Dict[str, Verdict] = field(default_factory=dict)
    calls: Dict[str, Call] = field(default_factory=dict)
    fingerprints: Dict[str, str] = field(default_factory=dict)
    alerts: List[tuple] = field(default_factory=list)
    dead_letter: List[tuple] = field(default_factory=list)
    stats: Stats = field(default_factory=Stats)
    _finalized: bool = False

    # ---- single-threaded core (also used by the threaded runner)
    def _ingest(self, ev, pending: List[Call]):
        self.stats.ingested += 1
        reason = validate(ev)
        if reason:
            self.stats.quarantined += 1
            self.dead_letter.append((getattr(ev, "call_id", None), reason))
            return
        fp = call_fingerprint(ev)
        if ev.call_id in self.fingerprints:
            if self.fingerprints[ev.call_id] == fp:
                self.stats.duplicates_dropped += 1            # idempotent replay
            else:
                self.stats.quarantined += 1                   # same id, different content
                self.dead_letter.append((ev.call_id, "conflicting duplicate call_id"))
            return
        self.fingerprints[ev.call_id] = fp
        pending.append(ev)

    def _flush(self, pending: List[Call]):
        if not pending:
            return
        tb = time.perf_counter()
        try:
            vs = audit_calls(self.perceiver, pending)
        except Exception as e:                                # I3: fail closed
            vs = [degraded_verdict(c, type(e).__name__) for c in pending]
            self.stats.degraded += len(pending)
        for c, v in zip(pending, vs):
            self.calls[c.call_id] = c
            self.verdicts[c.call_id] = v
            self.stats.audited += 1
            for f in v.findings:                              # I4: one alert per critical finding
                if f.severity == CRITICAL and not f.needs_review:
                    self.alerts.append((c.call_id, f.violation, f.turn_index))
                    if self.on_alert:
                        self.on_alert(c.call_id, f)
        self.stats.batches += 1
        self.stats.batch_ms.append((time.perf_counter() - tb) * 1000 / max(1, len(pending)) * len(pending))
        pending.clear()

    def process(self, events: Iterable) -> "Pipeline":
        t0 = time.perf_counter()
        pending: List[Call] = []
        for ev in events:
            self._ingest(ev, pending)
            if len(pending) >= self.batch_size:
                self._flush(pending)
        self._flush(pending)
        self.stats.wall_s += time.perf_counter() - t0
        return self

    def process_threaded(self, events: Iterable) -> "Pipeline":
        """Producer/consumer with a bounded queue => back-pressure instead of OOM."""
        q: "queue.Queue" = queue.Queue(maxsize=self.queue_size)

        def produce():
            for ev in events:
                q.put(ev)
                self.stats.max_queue_depth = max(self.stats.max_queue_depth, q.qsize())
            q.put(_SENTINEL)

        def gen():
            while True:
                ev = q.get()
                if ev is _SENTINEL:
                    return
                yield ev

        th = threading.Thread(target=produce, daemon=True)
        th.start()
        self.process(gen())
        th.join()
        return self

    # ---- order-independent cross-call pass
    def finalize(self) -> Dict[str, Verdict]:
        freq = frequency_findings(list(self.calls.values()))
        for cid, f in freq.items():
            v = self.verdicts[cid]
            if not any(x.violation == f.violation for x in v.findings):
                v.findings.append(f)
        self._finalized = True
        return self.verdicts

    # ---- views
    def review_queue(self) -> List[str]:
        return sorted(cid for cid, v in self.verdicts.items() if v.needs_review)

    def conservation_ok(self) -> bool:
        s = self.stats
        return s.ingested == s.audited + s.quarantined + s.duplicates_dropped
