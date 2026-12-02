"""Self-contained HTML dashboard (dark default, light toggle) for necessity results."""

import html

from .checker import FAIL_NO_RULE_DX, FREQ_EXCEEDED, MISSING_DX, NO_RULE, PASS


def esc(s):
    return html.escape(str(s))


def money(v):
    return f"${v:,.2f}"


CSS = """
:root{--bg:#0d1117;--card:#161b22;--fg:#e6edf3;--mut:#8b949e;--acc:#58a6ff;--bad:#f85149;--warn:#d29922;--ok:#3fb950;--bd:#30363d}
body.light{--bg:#f6f8fa;--card:#fff;--fg:#1f2328;--mut:#59636e;--acc:#0969da;--bad:#cf222e;--warn:#9a6700;--ok:#1a7f37;--bd:#d0d7de}
*{box-sizing:border-box}body{margin:0;font:14px system-ui,sans-serif;background:var(--bg);color:var(--fg)}
header{display:flex;justify-content:space-between;align-items:center;padding:18px 28px;border-bottom:1px solid var(--bd)}
h1{font-size:18px;margin:0}h2{font-size:13px;margin:0 0 12px;color:var(--mut);text-transform:uppercase;letter-spacing:.05em}
button{background:var(--card);color:var(--fg);border:1px solid var(--bd);border-radius:6px;padding:6px 12px;cursor:pointer}
main{padding:24px 28px;display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(380px,1fr))}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:18px}.wide{grid-column:1/-1}
.kpis{grid-column:1/-1;display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}
.kpi b{display:block;font-size:24px;margin-top:4px}.muted{color:var(--mut)}
.col{display:flex;align-items:flex-end;gap:14px;height:190px;padding-top:10px}
.col div{flex:1;text-align:center;display:flex;flex-direction:column;justify-content:flex-end;height:100%}
.col i{display:block;border-radius:4px 4px 0 0;background:var(--ok)}.col .f i{background:var(--bad)}.col .m i{background:var(--warn)}.col .x i{background:var(--acc)}
.col small{color:var(--mut)}
.pill{display:inline-block;border-radius:10px;padding:1px 8px;font-size:12px}
.pill.pass{background:rgba(63,185,80,.15);color:var(--ok)}.pill.fail{background:rgba(248,81,73,.15);color:var(--bad)}
.pill.miss{background:rgba(210,153,34,.15);color:var(--warn)}.pill.info{background:rgba(88,166,255,.15);color:var(--acc)}
table{width:100%;border-collapse:collapse}td,th{padding:6px 6px;border-bottom:1px solid var(--bd);text-align:left;white-space:nowrap}
td.n,th.n{text-align:right}.bad{color:var(--bad)}.warn{color:var(--warn)}
.scroll{overflow-x:auto}footer{padding:18px 28px;color:var(--mut)}
"""

JS = """
const b=document.body,t=document.getElementById('theme-toggle');
function get(){try{return localStorage.getItem('codifyre-theme')}catch(e){return null}}
function put(v){try{localStorage.setItem('codifyre-theme',v)}catch(e){}}
function lbl(){t.textContent=b.classList.contains('light')?'\\u263E Dark':'\\u2600 Light'}
if(get()==='light')b.classList.add('light');
lbl();
t.addEventListener('click',function(){b.classList.toggle('light');put(b.classList.contains('light')?'light':'dark');lbl()});
"""

PILL = {
    PASS: ("pass", "PASS"),
    FAIL_NO_RULE_DX: ("fail", "NECESSITY FAIL"),
    MISSING_DX: ("miss", "MISSING DX"),
    FREQ_EXCEEDED: ("fail", "FREQ LIMIT"),
    NO_RULE: ("info", "NO RULE"),
}


def render_dashboard(results, summary, source_name="claims"):
    s = summary
    passed = s["by_status"].get(PASS, {"count": 0})["count"]
    pass_rate = round(100.0 * passed / s["total_lines"], 1) if s["total_lines"] else 0.0
    kpis = [
        ("Claim lines", s["total_lines"]),
        ("Pass rate", f"{pass_rate}%"),
        ("Flagged lines", s["flagged_lines"]),
        ("Charges at risk", money(s["flagged_charge"])),
        ("Total charges", money(s["total_charge"])),
    ]
    kpi_html = "".join(f"<div class='card kpi'><span class='muted'>{esc(k)}</span><b>{esc(v)}</b></div>" for k, v in kpis)

    # Status bar chart
    order = [(PASS, ""), (NO_RULE, "x"), (MISSING_DX, "m"), (FAIL_NO_RULE_DX, "f"), (FREQ_EXCEEDED, "f")]
    top = max((s["by_status"].get(k, {"count": 0})["count"] for k, _ in order), default=0) or 1
    cols = []
    for status, cls in order:
        info = s["by_status"].get(status, {"count": 0, "charge": 0.0})
        h = max(2, int(150 * info["count"] / top))
        cols.append(
            f"<div class='{cls}'><small>{info['count']} lines<br>{money(info['charge'])}</small>"
            f"<i style='height:{h}px'></i><small>{esc(status.replace('_', ' '))}</small></div>"
        )

    # Flagged by CPT
    crow = "".join(
        f"<tr><td>{esc(c)}</td><td class='n'>{v['count']}</td><td class='n bad'>{v['flagged']}</td>"
        f"<td class='n'>{money(v['charge'])}</td></tr>"
        for c, v in s["by_cpt"].items() if v["flagged"] > 0
    )
    if not crow:
        crow = "<tr><td colspan='4' class='muted'>No flagged lines.</td></tr>"

    # Worklist: flagged lines only
    flagged_rows = [r for r in results if r["status"] not in (PASS, NO_RULE)]
    flagged_rows.sort(key=lambda r: -r["charge"])
    wrow = "".join(
        f"<tr><td>{esc(r['claim_id'])}</td><td>{esc(r['patient_id'])}</td><td>{esc(r['service_date'])}</td>"
        f"<td>{esc(r['cpt'])}</td><td class='n'>{money(r['charge'])}</td>"
        f"<td>{esc('|'.join(r['dx_codes']) or '-')}</td>"
        f"<td><span class='pill {PILL[r['status']][0]}'>{PILL[r['status']][1]}</span></td>"
        f"<td style='white-space:normal'>{esc(r['reason'])}</td></tr>"
        for r in flagged_rows
    )
    if not wrow:
        wrow = "<tr><td colspan='8' class='muted'>Everything passed.</td></tr>"

    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Codifyre AI - Medical Necessity Checker</title><meta name="viewport" content="width=device-width,initial-scale=1">
<style>{CSS}</style></head><body>
<header><h1>Codifyre AI &middot; Medical Necessity Checker <span class="muted">from {esc(source_name)}</span></h1><button id="theme-toggle" type="button">Light</button></header>
<main><section class="kpis">{kpi_html}</section>
<section class="card wide"><h2>Lines by status</h2><div class="col">{''.join(cols)}</div></section>
<section class="card wide"><h2>Flagged lines by procedure</h2><div class="scroll"><table><tr><th>CPT</th><th class="n">Lines</th><th class="n">Flagged</th><th class="n">Charges</th></tr>{crow}</table></div></section>
<section class="card wide"><h2>Denial-risk worklist (highest charge first)</h2><div class="scroll"><table><tr><th>Claim</th><th>Patient</th><th>Date</th><th>CPT</th><th class="n">Charge</th><th>Diagnoses</th><th>Status</th><th>Reason</th></tr>{wrow}</table></div></section>
</main><footer>Generated by Codifyre AI Medical Necessity Checker. Sample coverage rules only; not for live adjudication.</footer>
<script>{JS}</script></body></html>"""
