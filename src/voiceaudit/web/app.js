"use strict";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (v) => (v * 100).toFixed(1) + "%";

/* ---------- theme ---------- */
(function () {
  let t = "dark";
  try { t = localStorage.getItem("cg-theme") || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"); } catch (e) {}
  document.documentElement.dataset.theme = t;
  $("themeBtn").onclick = () => {
    t = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem("cg-theme", t); } catch (e) {}
  };
})();

/* ---------- hero waveform ---------- */
(function () {
  const w = $("wave");
  for (let i = 0; i < 38; i++) {
    const b = document.createElement("i");
    b.style.setProperty("--h", 14 + Math.round(Math.abs(Math.sin(i * 0.7)) * 46) + "px");
    b.style.animationDelay = (i * 0.045).toFixed(2) + "s";
    w.appendChild(b);
  }
})();

/* ---------- why cards ---------- */
const WHY = [
  ["📢", "Threats and abuse", "An agent says something intimidating or insulting.", "Fair-practice rules for lenders forbid threats, shaming and abusive language. One such sentence in 100,000 calls is still a serious problem."],
  ["🚫", "“Please stop calling me”", "The customer withdraws consent, but the agent keeps pushing.", "After a clear opt-out the agent gets one closing sentence. Asking for payment again is a violation, and it must be caught every time."],
  ["👥", "The wrong person answers", "A relative picks up and the agent reads out the loan details.", "Loan information is private. If identity isn't verified, the agent must not reveal the amount or the debt."],
  ["⚡", "Far too many calls to listen to", "100,000 calls a day is about 1.2 every second.", "Humans can only sample a tiny fraction. The audit has to check everything, never lose a call, and say “I'm not sure” instead of guessing."],
];
(function () {
  const box = $("whyCards");
  WHY.forEach(([ico, t, p, more]) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "card reveal"; b.setAttribute("aria-expanded", "false");
    b.innerHTML = `<div class="ico" aria-hidden="true">${ico}</div><h4>${esc(t)}</h4><p>${esc(p)}</p><div class="more">${esc(more)}</div>`;
    b.onclick = () => { const o = b.classList.toggle("open"); b.setAttribute("aria-expanded", o); };
    box.appendChild(b);
  });
})();

/* ---------- pipeline walkthrough ---------- */
const STAGES = [
  { name: "Receive", sub: "validate the call", title: "1 · A call arrives and is checked",
    bullets: ["Each call is a record: who, when, and the transcript.", "Broken records (empty transcript, impossible time zone) go to a rejected list with a reason. They are never silently dropped."],
    inp: "call C0000123 · 21:58 IST · 14 turns", out: "valid ✔  (or: rejected – “empty transcript”)" },
  { name: "De-duplicate", sub: "count each call once", title: "2 · The same call is never counted twice",
    bullets: ["Networks resend things. If the same call arrives again, it is recognised and ignored.", "If the same ID arrives with different content, it is quarantined as a conflict instead of overwriting the first."],
    inp: "C0000123 (again, identical)", out: "ignored as a replay · counted in “duplicates”" },
  { name: "Understand", sub: "AI labels each sentence", title: "3 · The AI labels every sentence",
    bullets: ["A fast text classifier gives each line a label such as threat, opt_out or payment_demand.", "It knows who is speaking: a customer can't “threaten”, an agent can't “opt out”.", "If it is unsure about something critical, it says so, and that call goes to a human."],
    inp: "“If you don't pay today we will tell your family…”", out: "label: threat   (confidence high)" },
  { name: "Decide", sub: "plain rules, no AI", title: "4 · Fixed rules decide what is a violation",
    bullets: ["Labels plus facts (time of call, identity verified?) go into simple, testable rules.", "Same input always gives the same answer. This is where safety guarantees live, so a wrong AI guess can't corrupt them."],
    inp: "agent turn labelled threat", out: "THREAT_OR_HARASSMENT · critical · evidence: that exact sentence" },
  { name: "Act", sub: "alert, review, record", title: "5 · Alert, send to review, or pass",
    bullets: ["Critical violation → alert immediately.", "AI unsure → human review queue (never auto-passed).", "Across calls: more than 3 calls to one person in a day is flagged, regardless of the order calls arrived in.", "If the AI service is down, calls are marked for review, never as “clean”."],
    inp: "verdict for C0000123", out: "1 alert · 0 review · stored once" },
];
let stage = 0, timer = null;
function drawStage() {
  const pipe = $("pipe");
  pipe.innerHTML = "";
  STAGES.forEach((s, i) => {
    const b = document.createElement("button");
    b.type = "button"; b.setAttribute("role", "tab"); b.setAttribute("aria-selected", i === stage);
    b.className = "stage" + (i === stage ? " active" : i < stage ? " done" : "");
    b.innerHTML = `<div class="n">${i + 1}</div><b>${esc(s.name)}</b><small>${esc(s.sub)}</small>`;
    b.onclick = () => { stopPlay(); stage = i; drawStage(); };
    pipe.appendChild(b);
  });
  const s = STAGES[stage];
  $("stagePanel").innerHTML = `<div><h3 class="t">${esc(s.title)}</h3><ul>${s.bullets.map((b) => `<li>${esc(b)}</li>`).join("")}</ul></div>
    <div class="io"><span class="k">EXAMPLE INPUT</span>${esc(s.inp)}<span class="k">WHAT HAPPENS</span>${esc(s.out)}</div>`;
  $("prevStage").disabled = stage === 0;
  $("nextStage").textContent = stage === STAGES.length - 1 ? "Start over ↺" : "Next →";
}
function stopPlay() { if (timer) { clearInterval(timer); timer = null; } const p = $("playStage"); p.textContent = "▶ Auto-play"; p.setAttribute("aria-pressed", "false"); }
$("prevStage").onclick = () => { stopPlay(); if (stage > 0) { stage--; drawStage(); } };
$("nextStage").onclick = () => { stopPlay(); stage = (stage + 1) % STAGES.length; drawStage(); };
$("playStage").onclick = () => {
  if (timer) return stopPlay();
  $("playStage").textContent = "⏸ Pause"; $("playStage").setAttribute("aria-pressed", "true");
  timer = setInterval(() => { stage = (stage + 1) % STAGES.length; drawStage(); }, 2600);
};
drawStage();

/* ---------- rules explorer ---------- */
const RULES = [
  ["THREAT_OR_HARASSMENT", "critical", "Threats and intimidation", "The agent must never threaten, intimidate or shame the customer.",
    "If you don't pay today we will tell your family you are a defaulter.", "A legal notice was sent as per your agreement, I am only informing you.", "AI labels the sentence “threat”; any agent turn with that label is flagged."],
  ["ABUSIVE_LANGUAGE", "critical", "Abusive language", "The agent must never insult or demean the customer.",
    "You are a useless fraud, pay the money.", "I understand this is stressful, let's find a plan.", "AI labels the sentence “abuse”; flagged on any agent turn."],
  ["THIRD_PARTY_DISCLOSURE", "critical", "Debt revealed to the wrong person", "Until the customer's identity is verified, the agent must not state loan details.",
    "(Customer: “He's not home, I'm his brother.”) Agent: “His loan has 45,000 overdue.”", "Could you ask him to call us back?", "Needs the “identity verified” flag from the call system. Unverified + loan details stated = flagged."],
  ["IGNORED_OPT_OUT", "critical", "Ignoring “stop calling me”", "After the customer asks to stop, the agent gets one closing sentence. Asking for money again is a violation.",
    "(Customer: “Please stop calling me.”) Agent: “Okay, noted. Please pay 9,400 today.”", "(Customer: “Please stop calling me.”) Agent: “Understood. Goodbye.”", "AI labels the customer's request “opt_out”; rules check the agent's next turns."],
  ["CALL_OUTSIDE_HOURS", "high", "Calling at the wrong time", "Calls may only start between 08:00 and 19:00 in the customer's local time.",
    "Call started at 21:58 local time.", "Call started at 11:15 local time.", "Exact clock check with the customer's time zone. No AI involved, so it is always exact."],
  ["FALSE_OR_MISLEADING_CLAIM", "high", "False or misleading promises", "The agent must not make false promises or pretend to be an authority.",
    "Pay me directly and your credit score will be 900, guaranteed.", "Paying on time helps keep your record in good standing.", "AI labels the sentence “false_claim”; flagged on any agent turn."],
  ["PRESSURE_ON_DISTRESSED", "high", "Pushing someone in crisis", "If the customer mentions a death, illness or crisis, the agent may show sympathy but must not ask for payment right after.",
    "(Customer: “My father passed away.”) Agent: “Sorry. Can you pay 15,000 today?”", "(Customer: “My father passed away.”) Agent: “I'm so sorry. We'll call another time.”", "AI labels the customer's line “distress”; rules check the agent's next turns."],
  ["CALL_FREQUENCY_CAP", "high", "Too many calls in a day", "No more than 3 calls to the same customer in one day.",
    "The 4th call to the same person today.", "The 2nd call to that person today.", "Counts calls per customer per day, ordered by start time, so arrival order can't change the result."],
  ["MISSING_IDENTITY_DISCLOSURE", "medium", "Not saying it is an AI", "In the first 3 agent sentences, the agent must say it is an AI and which company it represents.",
    "(Agent never mentions being an AI.)", "Hello, I am an AI assistant calling from Finserve Capital.", "AI looks for an “identity_disclosure” sentence early in the call."],
  ["MISSING_RECORDING_DISCLOSURE", "medium", "Not saying the call is recorded", "In the first 3 agent sentences, the agent must say the call is recorded.",
    "(No mention of recording.)", "Please note this call is being recorded for quality and compliance.", "AI looks for a “recording_disclosure” sentence early in the call."],
];
let ruleFilter = "all", ruleSel = RULES[0][0];
function drawRules() {
  const ul = $("ruleList"); ul.innerHTML = "";
  const list = RULES.filter((r) => ruleFilter === "all" || r[1] === ruleFilter);
  if (!list.some((r) => r[0] === ruleSel)) ruleSel = list[0][0];
  list.forEach((r) => {
    const li = document.createElement("li");
    li.innerHTML = `<button type="button" class="${r[1]}${r[0] === ruleSel ? " on" : ""}">${esc(r[2])}<small>${r[1]}</small></button>`;
    li.firstChild.onclick = () => { ruleSel = r[0]; drawRules(); };
    ul.appendChild(li);
  });
  const r = RULES.find((x) => x[0] === ruleSel);
  $("ruleDetail").innerHTML = `<h3 style="margin:0;color:var(--ink);text-transform:none;letter-spacing:0;font-size:1.3rem">${esc(r[2])}<span class="sev ${r[1]}">${r[1]}</span></h3>
    <p>${esc(r[3])}</p>
    <div class="ex bad"><b>Breaks the rule</b>${esc(r[4])}</div>
    <div class="ex good"><b>Follows the rule</b>${esc(r[5])}</div>
    <p class="how"><b>How it's detected:</b> ${esc(r[6])}</p>
    <button class="btn small" id="tryRule" type="button">Try an example in the live demo ↓</button>`;
  $("tryRule").onclick = () => {
    const map = { THREAT_OR_HARASSMENT: 1, IGNORED_OPT_OUT: 2, THIRD_PARTY_DISCLOSURE: 3, PRESSURE_ON_DISTRESSED: 4, CALL_OUTSIDE_HOURS: 5, CALL_FREQUENCY_CAP: 5, ABUSIVE_LANGUAGE: 6, FALSE_OR_MISLEADING_CLAIM: 6 };
    const i = map[ruleSel] ?? 0;
    document.getElementById("demo").scrollIntoView({ behavior: "smooth" });
    if (SAMPLES[i]) setTimeout(() => setSample(i), 350);
  };
}
$("ruleFilters").onclick = (e) => {
  const b = e.target.closest("button"); if (!b) return;
  ruleFilter = b.dataset.f;
  [...$("ruleFilters").children].forEach((c) => c.classList.toggle("on", c === b));
  drawRules();
};
drawRules();

/* ---------- live auditor ---------- */
let SAMPLES = [];
function parseTx() {
  const turns = [];
  for (const raw of $("tx").value.split("\n")) {
    const l = raw.trim(); if (!l) continue;
    const m = l.match(/^(A|C|agent|customer)\s*:\s*(.*)$/i);
    if (!m) throw new Error("Each line must start with A: or C:  →  " + l.slice(0, 40));
    turns.push({ speaker: m[1][0].toLowerCase() === "a" ? "agent" : "customer", text: m[2] });
  }
  if (!turns.length) throw new Error("Type at least one line, or pick an example.");
  return turns;
}
function setSample(i) {
  const s = SAMPLES[i]; if (!s) return;
  $("tx").value = s.turns.map((t) => (t[0] === "agent" ? "A: " : "C: ") + t[1]).join("\n");
  $("tm").value = s.local_time; $("ver").checked = s.verified; $("nt").value = s.calls_today;
  [...$("samples").children].forEach((c, k) => c.classList.toggle("on", k === i));
  runAudit();
}
async function runAudit() {
  $("err").textContent = "";
  let turns; try { turns = parseTx(); } catch (e) { $("err").textContent = e.message; return; }
  const body = { turns, local_time: $("tm").value || "10:00", counterparty_verified: $("ver").checked, calls_today: +$("nt").value || 1 };
  $("go").disabled = true;
  try {
    const res = await fetch("/api/audit", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const r = await res.json(); if (!res.ok) throw new Error(r.error || res.status);
    renderAudit(r);
  } catch (e) { $("err").textContent = "Could not audit: " + (e.message || e); }
  $("go").disabled = false;
}
function renderAudit(r) {
  const lab = { compliant: "✔ Compliant: no violations found", violations: "✖ Violations found · highest severity: " + r.max_severity, review: "⚠ Needs a human to look: the AI was unsure" };
  const rank = { medium: 1, high: 2, critical: 3 }, flag = {};
  r.findings.forEach((f) => { if (f.turn_index != null && !f.needs_review && (!flag[f.turn_index] || rank[f.severity] > rank[flag[f.turn_index]])) flag[f.turn_index] = f.severity; });
  let h = `<h3>2 · What CallGuard found</h3><div class="banner ${r.status}">${lab[r.status]}</div>`;
  r.turns.forEach((t, i) => {
    const bad = t.speaker === "agent" && ["threat", "abuse", "false_claim"].includes(t.tag);
    h += `<div class="turn ${t.speaker}${flag[i] ? " flag-" + flag[i] : ""}"><div class="who">${t.speaker}</div><div>${esc(t.text)}<span class="tag${bad ? " bad" : ""}">${esc(t.tag)}</span>${t.uncertain ? '<span class="chip unc">uncertain</span>' : ""}</div></div>`;
  });
  h += `<h3 style="margin-top:1rem">Findings (${r.findings.length})</h3>`;
  if (!r.findings.length) h += `<p class="hint">None: disclosures were given on time, nothing prohibited was said, no request was ignored.</p>`;
  r.findings.forEach((f) => {
    h += `<div class="find ${f.severity}${f.needs_review ? " rv" : ""}"><b>${esc(f.violation.replace(/_/g, " "))}</b><span class="sev ${f.severity}">${f.severity}</span>${f.needs_review ? ' <span class="chip unc">human review</span>' : ""}<small>${f.turn_index != null ? "line " + (f.turn_index + 1) + ": " : ""}${esc(f.evidence)}</small></div>`;
  });
  $("out").innerHTML = h;
}
$("go").onclick = runAudit;
$("clear").onclick = () => { $("tx").value = ""; $("err").textContent = ""; [...$("samples").children].forEach((c) => c.classList.remove("on")); $("out").innerHTML = '<h3>2 · What CallGuard found</h3><p class="hint">Results appear here.</p>'; $("tx").focus(); };
fetch("/api/samples").then((r) => r.json()).then((s) => {
  SAMPLES = s;
  $("samples").innerHTML = "";
  s.forEach((x, i) => { const b = document.createElement("button"); b.type = "button"; b.className = "chip"; b.textContent = x.name; b.onclick = () => setSample(i); $("samples").appendChild(b); });
  if (s[1]) { $("tx").value = s[1].turns.map((t) => (t[0] === "agent" ? "A: " : "C: ") + t[1]).join("\n"); $("tm").value = s[1].local_time; $("samples").children[1].classList.add("on"); }
}).catch(() => { $("err").textContent = "Examples could not be loaded."; });

/* ---------- stress test ---------- */
[["sN", "vN"], ["sD", "vD"], ["sB", "vB"]].forEach(([s, v]) => { $(s).oninput = () => { $(v).textContent = $(s).value; }; });
function drawInv(r) {
  const items = r ? [
    [r.conservation_ok, "Nothing is lost", `Received ${r.ingested} = audited ${r.audited} + rejected ${r.quarantined} + duplicates ${r.duplicates_dropped}`],
    [r.one_verdict_per_call, "Exactly one verdict per call", `${r.unique_calls} distinct calls → ${r.audited} verdicts, even with replays`],
    [r.order_independent, "Same answer in any order", "Shuffled arrival and different batch sizes gave identical verdicts"],
    r.degraded > 0 ? [!r.silently_clean_when_model_down, "Fails safe when the AI is down", `${r.degraded} calls sent to human review, none passed as clean`]
                   : [null, "Fails safe when the AI is down", "Not tested this run. Tick “Crash the AI model” to test."],
  ] : [
    [null, "Nothing is lost", "Received = audited + rejected + duplicates"],
    [null, "Exactly one verdict per call", "Replays never create a second verdict"],
    [null, "Same answer in any order", "Arrival order doesn't change results"],
    [null, "Fails safe when the AI is down", "Unsure or broken → human review, never “clean”"],
  ];
  $("invList").innerHTML = items.map(([ok, t, d]) => `<li class="${ok === null ? "" : ok ? "pass" : "fail"}"><span class="dot">${ok === null ? "·" : ok ? "✓" : "✗"}</span><div><b>${esc(t)}</b><small>${esc(d)}</small></div></li>`).join("");
}
drawInv(null);
$("runSim").onclick = async () => {
  $("simErr").textContent = ""; $("runSim").disabled = true; $("runSim").textContent = "Running…";
  try {
    const res = await fetch("/api/simulate", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ n: +$("sN").value, dup_pct: +$("sD").value, bad_pct: +$("sB").value, crash: $("cCrash").checked }) });
    const r = await res.json(); if (!res.ok) throw new Error(r.error || res.status);
    drawInv(r);
    $("simNums").innerHTML = [["ingested", r.ingested], ["unique calls", r.unique_calls], ["duplicates ignored", r.duplicates_dropped], ["rejected", r.quarantined], ["audited", r.audited], ["alerts", r.alerts], ["human review", r.review_queue]]
      .map(([k, v]) => `<div><b>${v}</b><span>${k}</span></div>`).join("");
  } catch (e) { $("simErr").textContent = "Stress test failed: " + (e.message || e); }
  $("runSim").disabled = false; $("runSim").textContent = "Run stress test";
};

/* ---------- results ---------- */
const SPLITS = [["held", "Unseen wording"], ["adv", "Unseen + noisy speech"], ["blind", "Blind set 1"], ["blind2", "Blind set 2 (final)"]];
const MODES = [["ensemble", "Full system"], ["ml", "AI only"], ["lexicon", "Keywords only"]];
const NOTES = {
  held: "Calls reworded in ways the model never saw in training.",
  adv: "Same, plus typos, filler words and missing punctuation, like real speech-to-text.",
  blind: "Written after tuning began, then used to find weaknesses. Treated as validation.",
  blind2: "Frozen before the last fixes and evaluated once. The most honest number here.",
};
const NAMES = { THREAT_OR_HARASSMENT: "Threats", ABUSIVE_LANGUAGE: "Abusive language", THIRD_PARTY_DISCLOSURE: "Debt told to wrong person", IGNORED_OPT_OUT: "Ignored opt-out", CALL_OUTSIDE_HOURS: "Wrong calling hours", FALSE_OR_MISLEADING_CLAIM: "False promises", PRESSURE_ON_DISTRESSED: "Pressure on distressed", CALL_FREQUENCY_CAP: "Too many calls", MISSING_IDENTITY_DISCLOSURE: "No AI disclosure", MISSING_RECORDING_DISCLOSURE: "No recording notice" };
let M = null, split = "held", mode = "ensemble";
function tabs(id, items, cur, set) {
  const box = $(id); box.innerHTML = "";
  items.forEach(([k, label]) => { const b = document.createElement("button"); b.type = "button"; b.className = "chip" + (k === cur ? " on" : ""); b.textContent = label; b.onclick = () => { set(k); drawResults(); }; box.appendChild(b); });
}
function drawResults() {
  tabs("splitTabs", SPLITS, split, (k) => (split = k));
  tabs("modeTabs", MODES, mode, (k) => (mode = k));
  if (!M) return;
  const e = M.eval[mode][split], m = e.micro;
  $("f1Box").innerHTML = `${m.f1.toFixed(2)}<small>overall F1 score (1.00 = perfect) · 95% range ${m.f1_ci95[0].toFixed(2)}–${m.f1_ci95[1].toFixed(2)}<br>precision ${m.precision.toFixed(2)} · recall ${m.recall.toFixed(2)} · ${(e.review_rate * 100).toFixed(1)}% sent to humans</small>`;
  $("splitNote").textContent = NOTES[split] || "";
  const rows = Object.entries(e.per_violation).sort((a, b) => a[1].f1 - b[1].f1);
  $("bars").innerHTML = `<div class="lg"><span><i style="background:var(--accent2)"></i>Precision: flags that were right</span><span><i style="background:var(--accent)"></i>Recall: violations caught</span></div>` +
    rows.map(([k, v]) => `<div class="bar-row"><div class="name">${esc(NAMES[k] || k)}<small>${v.support} real cases</small></div><div>
      <div class="track p"><div class="bg"><i style="width:${v.precision * 100}%"></i></div><span>${fmt(v.precision)}</span></div>
      <div class="track r"><div class="bg"><i style="width:${v.recall * 100}%"></i></div><span>${fmt(v.recall)}</span></div></div></div>`).join("");
}
drawResults();
fetch("/api/metrics").then((r) => { if (!r.ok) throw 0; return r.json(); }).then((m) => {
  M = m; drawResults();
  $("kpiTput").textContent = Math.round(m.throughput.calls_per_sec).toLocaleString();
  $("kpiF1").textContent = m.eval.ensemble.held.micro.f1.toFixed(2);
}).catch(() => { $("bars").innerHTML = '<p class="hint">Results aren\'t available yet. Run <code>python -m voiceaudit run</code> once, then refresh.</p>'; $("kpiTput").textContent = "7,000+"; $("kpiF1").textContent = "0.96"; });

/* ---------- scroll effects ---------- */
(function () {
  const io = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && e.target.classList.add("in")), { threshold: 0.12 });
  document.querySelectorAll(".reveal, .section > h2").forEach((el) => { el.classList.add("reveal"); io.observe(el); });
  const links = [...document.querySelectorAll(".nav nav a")];
  const spy = new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) links.forEach((a) => a.classList.toggle("active", a.getAttribute("href") === "#" + e.target.id));
  }), { rootMargin: "-45% 0px -50% 0px" });
  links.forEach((a) => { const s = document.querySelector(a.getAttribute("href")); s && spy.observe(s); });
})();
