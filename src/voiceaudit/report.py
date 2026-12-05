"""Static, dependency-free HTML dashboard (inline CSS bars; opens offline)."""
from __future__ import annotations

import html
from typing import Dict, List

from .policy import VIOLATIONS

SEV_COLOR = {"critical": "#b3261e", "high": "#c77700", "medium": "#486581"}


def _bar(v: float, color: str) -> str:
    return (f'<div class="bar"><div style="width:{max(0.5, v * 100):.1f}%;background:{color}"></div>'
            f'<span>{v * 100:.1f}%</span></div>')


def render(metrics: dict, examples: List[dict], path: str) -> None:
    rows = []
    for split in ("held", "adv", "blind"):
        pv = metrics["eval"]["ensemble"][split]["per_violation"]
        for k in sorted(pv, key=lambda x: (-["medium", "high", "critical"].index(VIOLATIONS[x]), x)):
            if split != "held":
                continue
            d = pv[k]
            c = SEV_COLOR[VIOLATIONS[k]]
            rows.append(f"<tr><td><b>{k}</b><br><small style='color:{c}'>{VIOLATIONS[k]}</small></td>"
                        f"<td>{_bar(d['precision'], c)}</td><td>{_bar(d['recall'], c)}</td>"
                        f"<td>{_bar(d['recall_incl_review'], c)}</td><td>{d['support']}</td></tr>")
    cmp_rows = []
    for mode in ("lexicon", "ml", "ensemble"):
        for split in ("held", "adv", "blind", "blind2"):
            m = metrics["eval"][mode][split]
            cmp_rows.append(
                f"<tr><td>{mode}</td><td>{split}</td><td>{m['micro']['precision']:.3f}</td>"
                f"<td>{m['micro']['recall']:.3f}</td><td>{m['micro']['f1']:.3f} "
                f"<small>[{m['micro']['f1_ci95'][0]:.3f}, {m['micro']['f1_ci95'][1]:.3f}]</small></td>"
                f"<td>{m['review_rate'] * 100:.1f}%</td><td>{m['critical_calls_silently_missed']}/{m['critical_calls_total']}</td></tr>")
    ex = []
    for e in examples:
        ex.append("<div class='ex'><b>{}</b> <small>{}</small><ul>{}</ul></div>".format(
            html.escape(e["call_id"]), html.escape(e["max_severity"] or ""),
            "".join(f"<li><span class='tag' style='background:{SEV_COLOR.get(f['severity'], '#555')}'>"
                    f"{html.escape(f['violation'])}</span> "
                    f"{'(review) ' if f['needs_review'] else ''}{html.escape(f['evidence'])[:140]}</li>"
                    for f in e["findings"])))
    th = metrics["throughput"]
    doc = f"""<!doctype html><html><head><meta charset="utf-8"><title>Voice-agent audit report</title>
<style>
body{{font:15px/1.5 system-ui,sans-serif;margin:2rem auto;max-width:1000px;color:#1b1f24;padding:0 1rem}}
h1{{margin-bottom:0}} .sub{{color:#57606a;margin-top:.2rem}}
table{{border-collapse:collapse;width:100%;margin:1rem 0}} td,th{{border-bottom:1px solid #e1e4e8;padding:.4rem .5rem;text-align:left;vertical-align:middle}}
.bar{{position:relative;background:#eef1f4;border-radius:4px;height:20px;min-width:140px}}
.bar div{{height:100%;border-radius:4px}} .bar span{{position:absolute;left:8px;top:1px;font-size:12px;font-weight:600;color:#111;text-shadow:0 0 3px #fff,0 0 3px #fff}}
.kpi{{display:flex;gap:1rem;flex-wrap:wrap}} .kpi div{{background:#f6f8fa;border-radius:8px;padding:.7rem 1rem;min-width:170px}}
.kpi b{{font-size:1.5rem;display:block}} .ex{{border:1px solid #e1e4e8;border-radius:8px;padding:.5rem .8rem;margin:.5rem 0}}
.tag{{color:#fff;border-radius:4px;padding:1px 6px;font-size:12px}} small{{color:#57606a}}
</style></head><body>
<h1>Voice-agent safety audit</h1><p class="sub">Deterministic policy engine over a probabilistic perception layer. Synthetic Hinglish collections calls; numbers are out-of-sample.</p>
<div class="kpi">
<div><b>{th['calls_per_sec']:,.0f}/s</b>sustained throughput ({th['n_calls']:,} calls)</div>
<div><b>{th['capacity_vs_100k_per_day']:,.0f}x</b>headroom vs 100,000 calls/day</div>
<div><b>{th['batch_ms_p99']:.0f} ms</b>p99 batch latency (batch {th['batch_size']})</div>
<div><b>{metrics['eval']['ensemble']['held']['micro']['f1']:.3f}</b>micro-F1, unseen phrasings</div>
<div><b>{metrics['eval']['ensemble']['blind2']['micro']['f1']:.3f}</b>micro-F1, final frozen blind set</div>
</div>
<h2>Per-violation quality (ensemble, held-out phrasings)</h2>
<table><tr><th>Violation</th><th>Precision</th><th>Recall (auto-flag)</th><th>Recall incl. human-review queue</th><th>Support</th></tr>{''.join(rows)}</table>
<h2>Baselines vs ensemble</h2>
<table><tr><th>Perception</th><th>Split</th><th>Precision</th><th>Recall</th><th>Micro-F1 [95% CI]</th><th>Review rate</th><th>Critical silently missed</th></tr>{''.join(cmp_rows)}</table>
<h2>Sample flagged calls (evidence)</h2>{''.join(ex)}
</body></html>"""
    open(path, "w", encoding="utf-8").write(doc)
