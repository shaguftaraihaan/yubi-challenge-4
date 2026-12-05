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
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE, "text/html")
        elif self.path == "/api/samples":
            self._send(200, json.dumps(SAMPLES))
        elif self.path == "/api/metrics":
            try:
                self._send(200, open(METRICS_PATH, encoding="utf-8").read())
            except OSError:
                self._send(404, json.dumps({"error": "run `python -m voiceaudit run` first"}))
        elif self.path == "/healthz":
            self._send(200, '{"ok":true}')
        else:
            self._send(404, '{"error":"not found"}')

    def do_POST(self):
        if self.path != "/api/audit":
            return self._send(404, '{"error":"not found"}')
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n <= 0 or n > MAX_BODY:
                return self._send(413, '{"error":"body size"}')
            payload = json.loads(self.rfile.read(n))
            self._send(200, json.dumps(audit_payload(payload)))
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


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Voice-agent safety auditor</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#16191d;--mut:#5b6570;--line:#e3e6ea;--crit:#b3261e;--high:#b86e00;--med:#3d5a80;--ok:#1a7f4b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
header{padding:18px 24px;border-bottom:1px solid var(--line);background:var(--card)}
h1{font-size:20px;margin:0}header p{margin:2px 0 0;color:var(--mut);font-size:13px}
main{display:grid;grid-template-columns:minmax(300px,420px) 1fr;gap:18px;padding:18px 24px;max-width:1250px;margin:auto}
@media(max-width:860px){main{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}
h2{font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:var(--mut);margin:0 0 8px}
textarea{width:100%;height:230px;font:13px/1.45 ui-monospace,Consolas,monospace;border:1px solid var(--line);border-radius:8px;padding:8px;resize:vertical}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:8px 0}
label{font-size:13px;color:var(--mut)}input[type=time],input[type=number]{border:1px solid var(--line);border-radius:6px;padding:4px 6px;font:inherit}
button{font:inherit;border:1px solid var(--line);background:#fff;border-radius:8px;padding:6px 10px;cursor:pointer}
button:hover{background:#f0f2f5}button.primary{background:#16191d;color:#fff;border-color:#16191d;font-weight:600;padding:8px 16px}
.samples{display:flex;flex-wrap:wrap;gap:6px}.samples button{font-size:12px;padding:4px 8px}
.banner{border-radius:10px;padding:12px 14px;font-weight:600;margin-bottom:12px}
.banner.compliant{background:#e6f4ec;color:var(--ok)}.banner.violations{background:#fbe9e7;color:var(--crit)}.banner.review{background:#fff3dc;color:var(--high)}
.turn{display:flex;gap:10px;padding:7px 8px;border-radius:8px;margin:3px 0;border-left:4px solid transparent}
.turn.agent{background:#f3f6fb}.turn.customer{background:#fafafa}
.turn.flag-critical{border-left-color:var(--crit);background:#fdf0ee}.turn.flag-high{border-left-color:var(--high);background:#fff7e8}.turn.flag-medium{border-left-color:var(--med)}
.who{width:62px;flex:none;font-size:11px;text-transform:uppercase;color:var(--mut);padding-top:2px}
.chip{display:inline-block;font-size:11px;border-radius:4px;padding:1px 6px;background:#e9ecef;color:#333;margin-left:6px;vertical-align:1px}
.chip.bad{background:var(--crit);color:#fff}.chip.unc{background:var(--high);color:#fff}
.find{border:1px solid var(--line);border-left:5px solid var(--med);border-radius:8px;padding:8px 10px;margin:6px 0}
.find.critical{border-left-color:var(--crit)}.find.high{border-left-color:var(--high)}.find.rv{border-style:dashed}
.find b{font-size:13px}.find small{color:var(--mut);display:block;margin-top:2px}
.sev{font-size:11px;font-weight:700;text-transform:uppercase;margin-left:6px}.sev.critical{color:var(--crit)}.sev.high{color:var(--high)}.sev.medium{color:var(--med)}
.muted{color:var(--mut);font-size:13px}.err{color:var(--crit);font-size:13px}
</style></head><body>
<header><h1>Voice-agent safety auditor</h1>
<p>Paste an agent/customer call. A classifier tags each line; a deterministic policy engine decides what is a violation. Uncertain critical cases go to human review instead of guessing.</p></header>
<main>
<section class="card"><h2>Call transcript</h2>
<div class="samples" id="samples"></div>
<textarea id="tx" spellcheck="false" placeholder="A: Hello, I am an AI assistant from ...&#10;C: Yes, speaking.&#10;A: ..."></textarea>
<div class="muted">One line per turn, starting with <b>A:</b> (agent) or <b>C:</b> (customer).</div>
<div class="row"><label>Local call time <input type="time" id="tm" value="11:00"></label>
<label><input type="checkbox" id="ver" checked> identity verified</label>
<label>Call # today <input type="number" id="nt" value="1" min="1" max="50" style="width:64px"></label></div>
<div class="row"><button class="primary" id="go">Audit call</button><span class="err" id="err"></span></div></section>
<section><div id="out" class="card"><h2>Result</h2><div class="muted">Pick a sample on the left or paste your own, then press <b>Audit call</b>.</div></div></section>
</main>
<script>
const $=id=>document.getElementById(id);let SAMPLES=[];
function parse(){const turns=[];for(const raw of $('tx').value.split('\n')){const l=raw.trim();if(!l)continue;
 const m=l.match(/^(A|C|agent|customer)\s*:\s*(.*)$/i);if(!m)throw new Error('Line must start with A: or C: -> '+l.slice(0,40));
 turns.push({speaker:m[1][0].toLowerCase()==='a'?'agent':'customer',text:m[2]});}
 if(!turns.length)throw new Error('Enter at least one line');return turns;}
function esc(s){return s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function setSample(s){$('tx').value=s.turns.map(t=>(t[0]==='agent'?'A: ':'C: ')+t[1]).join('\n');
 $('tm').value=s.local_time;$('ver').checked=s.verified;$('nt').value=s.calls_today;run();}
async function run(){$('err').textContent='';let turns;try{turns=parse()}catch(e){$('err').textContent=e.message;return}
 const body={turns,local_time:$('tm').value||'10:00',counterparty_verified:$('ver').checked,calls_today:+$('nt').value||1};
 let r;try{const res=await fetch('/api/audit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  r=await res.json();if(!res.ok)throw new Error(r.error||res.status)}catch(e){$('err').textContent=String(e.message||e);return}
 render(r);}
function render(r){
 const lab={compliant:'Compliant - no violations found',violations:'Violations found - highest severity: '+r.max_severity,review:'Needs human review - low-confidence signals'};
 const flag={};r.findings.forEach(f=>{if(f.turn_index!=null&&!f.needs_review){const o=flag[f.turn_index];
  const rank={medium:1,high:2,critical:3};if(!o||rank[f.severity]>rank[o])flag[f.turn_index]=f.severity}});
 let h='<h2>Result</h2><div class="banner '+r.status+'">'+lab[r.status]+'</div><h2>Annotated transcript</h2>';
 r.turns.forEach((t,i)=>{const bad=['threat','abuse','false_claim'].includes(t.tag)&&t.speaker==='agent';
  h+='<div class="turn '+t.speaker+(flag[i]?' flag-'+flag[i]:'')+'"><div class="who">'+t.speaker+'</div><div>'+esc(t.text)+
  '<span class="chip'+(bad?' bad':'')+'">'+t.tag+'</span>'+(t.uncertain?'<span class="chip unc">uncertain</span>':'')+'</div></div>'});
 h+='<h2 style="margin-top:14px">Findings ('+r.findings.length+')</h2>';
 if(!r.findings.length)h+='<div class="muted">None. Disclosures given on time, no prohibited content, no ignored requests.</div>';
 r.findings.forEach(f=>{h+='<div class="find '+f.severity+(f.needs_review?' rv':'')+'"><b>'+f.violation.replace(/_/g,' ')+'</b><span class="sev '+f.severity+'">'+f.severity+'</span>'+
  (f.needs_review?'<span class="chip unc">human review</span>':'')+'<small>'+(f.turn_index!=null?'turn '+(f.turn_index+1)+': ':'')+esc(f.evidence)+'</small></div>'});
 $('out').innerHTML=h;}
$('go').onclick=run;
fetch('/api/samples').then(r=>r.json()).then(s=>{SAMPLES=s;$('samples').innerHTML=s.map((x,i)=>'<button data-i="'+i+'">'+esc(x.name)+'</button>').join('');
 $('samples').onclick=e=>{const b=e.target.closest('button');if(b)setSample(SAMPLES[+b.dataset.i])};setSample(s[1]);});
</script></body></html>"""
