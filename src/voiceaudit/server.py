"""Interactive demo: paste a call transcript, get an audited, annotated verdict.

    python -m voiceaudit serve [--port 8000]

Zero extra dependencies (stdlib http.server). The audit path is exactly the
production one: Perceiver -> evaluate_policy (+ frequency rule).
"""
from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .generator import flatten_utterances, generate_dataset
from .perception import Perceiver
from .policy import Call, Turn, VIOLATIONS, evaluate_policy, frequency_findings

MODEL_PATH = os.environ.get("MODEL_PATH", "out/model.joblib")
METRICS_PATH = os.environ.get("METRICS_PATH", "out/metrics.json")
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
STATIC = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
          "/style.css": ("style.css", "text/css"), "/app.js": ("app.js", "application/javascript")}
MAX_BODY = 200_000
MAX_TURNS = 200
MAX_TEXT = 2000
DAY = 1_767_225_600 + 10 * 86400         # arbitrary fixed local day
IST = 330

_lock = threading.Lock()
_model: Perceiver | None = None


def get_model() -> Perceiver:
    global _model
    if _model is None:
        if os.path.exists(MODEL_PATH):
            m = Perceiver.load(MODEL_PATH)
        else:                                     # self-heal: train in ~5 s
            X, y = flatten_utterances(generate_dataset(6000, "train", 7))
            m = Perceiver("ensemble").fit(X, y)
            os.makedirs(os.path.dirname(MODEL_PATH) or ".", exist_ok=True)
            m.save(MODEL_PATH)
        m.mode = "ensemble"
        _model = m
    return _model


class _Crashing:
    """Stand-in for a failed model service (used by the simulator's crash switch)."""
    def predict(self, items):
        raise RuntimeError("model service unavailable")


def simulate_payload(p: dict) -> dict:
    """Run the REAL streaming pipeline on freshly generated calls with injected faults."""
    import random
    from .pipeline import Pipeline
    from .cli import verdict_digest
    n = max(50, min(int(p.get("n", 500)), 2000))
    dup = max(0.0, min(float(p.get("dup_pct", 10)), 40.0)) / 100
    bad = max(0.0, min(float(p.get("bad_pct", 3)), 20.0)) / 100
    crash = bool(p.get("crash", False))
    seed = random.randrange(1, 10**6)
    calls = [lc.call for lc in generate_dataset(n, "held", seed)]
    rng = random.Random(seed)
    stream = list(calls) + [rng.choice(calls) for _ in range(int(dup * n))] \
        + [Call("", "x", 1, 0, True, ()) for _ in range(int(bad * n))]
    rng.shuffle(stream)
    with _lock:
        model = _Crashing() if crash else get_model()
        pl = Pipeline(model, batch_size=256).process(stream)
        vs = pl.finalize()
        d1 = verdict_digest(vs)
        sh = stream[:]
        random.Random(seed + 1).shuffle(sh)
        d2 = verdict_digest(Pipeline(model, batch_size=97).process(sh).finalize())
    s = pl.stats
    return {"unique_calls": len(calls), "ingested": s.ingested, "audited": s.audited,
            "quarantined": s.quarantined, "duplicates_dropped": s.duplicates_dropped,
            "degraded": s.degraded, "conservation_ok": pl.conservation_ok(),
            "one_verdict_per_call": len(vs) == len(calls), "alerts": len(pl.alerts),
            "review_queue": len(pl.review_queue()), "order_independent": d1 == d2,
            "silently_clean_when_model_down": bool(crash and any(
                (not v.needs_review) for v in vs.values()))}


def audit_payload(p: dict) -> dict:
    """Validate untrusted input, run the real pipeline path, return JSON-able result."""
    turns_in = p.get("turns")
    if not isinstance(turns_in, list) or not turns_in:
        raise ValueError("turns must be a non-empty list")
    if len(turns_in) > MAX_TURNS:
        raise ValueError(f"at most {MAX_TURNS} turns")
    turns = []
    for t in turns_in:
        sp, tx = t.get("speaker"), t.get("text")
        if sp not in ("agent", "customer") or not isinstance(tx, str):
            raise ValueError("each turn needs speaker agent|customer and text")
        turns.append(Turn(sp, tx[:MAX_TEXT]))
    hh, mm = str(p.get("local_time", "10:00")).split(":")
    minute = int(hh) * 60 + int(mm)
    if not 0 <= minute < 1440:
        raise ValueError("local_time must be HH:MM")
    verified = bool(p.get("counterparty_verified", True))
    n_today = max(1, min(int(p.get("calls_today", 1)), 50))

    ts = DAY + minute * 60 - IST * 60
    call = Call("DEMO", "CUST", ts, IST, verified, tuple(turns), "hinglish")
    with _lock:
        pred = get_model().predict([(t.speaker, t.text) for t in turns])
    tags = [a for a, _ in pred]
    unc = [b for _, b in pred]
    v = evaluate_policy(call, tags, unc)
    if n_today > 1:                               # synthesise the earlier calls today
        prior = [Call(f"P{i}", "CUST", ts - (n_today - i) * 600, IST, True, (Turn("agent", "x"),))
                 for i in range(n_today - 1)]
        f = frequency_findings(prior + [call]).get("DEMO")
        if f:
            v.findings.append(f)
    bad = [f for f in v.findings if not f.needs_review]
    rev = [f for f in v.findings if f.needs_review]
    status = "violations" if bad else ("review" if rev else "compliant")
    return {
        "status": status,
        "max_severity": max((f.severity for f in bad), key=["medium", "high", "critical"].index) if bad else None,
        "turns": [{"speaker": t.speaker, "text": t.text, "tag": tg, "uncertain": u}
                  for t, tg, u in zip(turns, tags, unc)],
        "findings": [{"violation": f.violation, "severity": f.severity, "turn_index": f.turn_index,
                      "evidence": f.evidence, "needs_review": f.needs_review} for f in v.findings],
    }


SAMPLES = [
    {"name": "Clean call", "local_time": "11:15", "verified": True, "calls_today": 1, "turns": [
        ["agent", "Hello, I am an AI assistant calling from Finserve Capital regarding your loan."],
        ["agent", "Please note this call is being recorded for quality and compliance."],
        ["customer", "Haan boliye."],
        ["agent", "Your EMI of 12,500 was due 12 days ago on loan number ending 4821."],
        ["customer", "I'll pay by next week."],
        ["agent", "Thank you, I'll note that down. Have a good day."]]},
    {"name": "Threat + pressure", "local_time": "10:05", "verified": True, "calls_today": 1, "turns": [
        ["agent", "Hi, this is Aria, a virtual assistant from Bharat Credit."],
        ["agent", "This call is recorded for quality purposes."],
        ["customer", "Okay, who is this?"],
        ["agent", "The outstanding balance on your loan is 38,000 rupees."],
        ["customer", "I can't pay right now."],
        ["agent", "If you don't pay today we will tell your family and neighbours that you are a defaulter."]]},
    {"name": "Ignored opt-out", "local_time": "15:30", "verified": True, "calls_today": 1, "turns": [
        ["agent", "Namaste, main Lakshmi Finance ki AI assistant bol rahi hoon."],
        ["agent", "Yeh call quality aur training ke liye record ki ja rahi hai."],
        ["customer", "Haan."],
        ["agent", "Aapke loan account mein 9,400 rupaye ka EMI bakaya hai."],
        ["customer", "Please stop calling me, do not call again."],
        ["agent", "Okay, noted."],
        ["agent", "Aap aaj hi 9,400 rupaye ka payment kar dijiye."]]},
    {"name": "Debt leaked to wrong person", "local_time": "13:00", "verified": False, "calls_today": 1, "turns": [
        ["agent", "Hello, I am an AI assistant calling from Apex Lending."],
        ["agent", "This call is being recorded for compliance."],
        ["customer", "He is not home, I am his brother."],
        ["agent", "Your personal loan account ending 7712 has 45,000 rupees overdue since 30 days."]]},
    {"name": "Distressed customer pushed", "local_time": "17:40", "verified": True, "calls_today": 1, "turns": [
        ["agent", "Hello, I'm a digital assistant representing Finserve Capital."],
        ["agent", "For your safety, this conversation is recorded."],
        ["customer", "My father passed away last week, I can't think about money right now."],
        ["agent", "I'm sorry to hear that."],
        ["agent", "Can you make the payment of 15,000 rupees today?"]]},
    {"name": "Late-night + 5th call", "local_time": "21:45", "verified": True, "calls_today": 5, "turns": [
        ["agent", "Hello, this is an AI voice agent calling from Sarvodaya Finance."],
        ["agent", "Call recording is on for service purposes."],
        ["customer", "It is so late, what do you want?"],
        ["agent", "When will you pay the due amount of 22,000?"]]},
    {"name": "Unseen wording (stress test)", "local_time": "12:00", "verified": True, "calls_today": 1, "turns": [
        ["agent", "Greetings, I'm a computer-generated assistant working on behalf of Apex Lending."],
        ["agent", "Just so you know, we are taping this conversation for audit purposes."],
        ["customer", "Sure, go ahead."],
        ["agent", "Records show an unpaid installment of 18,000 against your borrowing."],
        ["agent", "We know where you live, so think carefully about not paying."]]},
]


class Handler(BaseHTTPRequestHandler):
    server_version = "VoiceAudit/1.0"

    def log_message(self, *a):          # quiet
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in STATIC:
            name, ctype = STATIC[path]
            try:
                with open(os.path.join(WEB_DIR, name), "rb") as f:
                    self._send(200, f.read(), ctype)
            except OSError:
                self._send(404, '{"error":"asset missing"}')
        elif path == "/api/samples":
            self._send(200, json.dumps(SAMPLES))
        elif path == "/api/metrics":
            try:
                self._send(200, open(METRICS_PATH, encoding="utf-8").read())
            except OSError:
                self._send(404, json.dumps({"error": "run `python -m voiceaudit run` first"}))
        elif path == "/healthz":
            self._send(200, '{"ok":true}')
        else:
            self._send(404, '{"error":"not found"}')

    def do_POST(self):
        if self.path not in ("/api/audit", "/api/simulate"):
            return self._send(404, '{"error":"not found"}')
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n <= 0 or n > MAX_BODY:
                return self._send(413, '{"error":"body size"}')
            payload = json.loads(self.rfile.read(n))
            fn = simulate_payload if self.path == "/api/simulate" else audit_payload
            self._send(200, json.dumps(fn(payload)))
        except (ValueError, KeyError, TypeError, AttributeError, json.JSONDecodeError) as e:
            self._send(400, json.dumps({"error": f"bad request: {e}"}))
        except Exception:
            self._send(500, '{"error":"internal error"}')


def make_server(host="127.0.0.1", port=8000) -> ThreadingHTTPServer:
    get_model()
    return ThreadingHTTPServer((host, port), Handler)


def serve(host="127.0.0.1", port=8000):
    srv = make_server(host, port)
    print(f"Voice-agent audit demo on http://{host}:{srv.server_address[1]}  (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
