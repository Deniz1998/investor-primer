import html
import json
from pathlib import Path
from urllib.parse import urlsplit

from .models import relevant, trust
from .store import digest, now, write_json


def esc(value):
    return html.escape(str(value), quote=True)


def refs(ids):
    return " ".join('<a class="ref" href="#claim-' + str(i) + '">[' + str(i) + ']</a>' for i in ids)


def items(values):
    return "<ul>" + "".join("<li>" + esc(v) + "</li>" for v in values) + "</ul>"


def link(url, label):
    if urlsplit(url).scheme not in ("https", "http"):
        return esc(label)
    return '<a target="_blank" rel="noopener noreferrer" href="' + esc(url) + '">' + esc(label) + " ↗</a>"


CSS = """
:root{--ink:#182d40;--muted:#627181;--paper:#faf8f3;--line:#dfded6;--accent:#285c50}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.65 system-ui,sans-serif}
header,main,footer{max-width:1100px;margin:auto;padding:24px 30px}header{border-bottom:1px solid var(--line);display:flex;justify-content:space-between;gap:24px}
.brand{font-weight:750;letter-spacing:.12em;font-size:13px}.muted,small{color:var(--muted)}nav{display:flex;gap:18px;flex-wrap:wrap;font-size:14px}
a{color:var(--accent);text-underline-offset:4px}h1,h2,h3{font-family:Georgia,serif;line-height:1.2}h1{font-size:clamp(38px,6vw,66px);font-weight:400;margin:12px 0 20px}h2{font-size:30px;margin-top:42px}h3{font-size:23px}
.eyebrow{text-transform:uppercase;font-size:12px;letter-spacing:.12em;color:var(--accent);font-weight:700}.lead{font-size:20px;max-width:860px}
.banner{padding:14px 18px;border-left:4px solid #b77c28;background:#fff1d5;margin-bottom:24px}.stats{display:grid;grid-template-columns:repeat(4,1fr);border:1px solid var(--line);margin:28px 0}.stat{padding:18px;border-right:1px solid var(--line)}.stat strong{display:block;font-size:27px;font-family:Georgia,serif}.stat small{font-size:12px}
.card{background:#fffefb;border:1px solid var(--line);padding:25px;margin:20px 0;border-radius:4px}.card h3{margin-top:8px}.columns{display:grid;grid-template-columns:1fr 1fr;gap:25px}.ref{font-size:13px;font-family:system-ui,sans-serif}.tag{display:inline-block;border:1px solid var(--line);padding:2px 8px;font-size:11px;border-radius:20px;margin:0 5px 5px 0}
blockquote{border-left:3px solid var(--line);padding-left:18px;margin:18px 0;font-size:15px;color:#445666}summary{cursor:pointer;font-weight:600}details{margin:14px 0}table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:12px 8px;border-bottom:1px solid var(--line);vertical-align:top;overflow-wrap:anywhere}.scroll{overflow:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}footer{border-top:1px solid var(--line);font-size:13px}section{scroll-margin-top:20px}.empty{padding:40px;border:1px dashed var(--line)}
@media(max-width:700px){header{display:block}nav{margin-top:12px}.columns{grid-template-columns:1fr}.stats{grid-template-columns:1fr 1fr}.stat{border-bottom:1px solid var(--line)}header,main,footer{padding:20px}h2{font-size:26px}.card{padding:18px}}
@media print{nav{display:none}body{background:white}.card{break-inside:avoid}details{display:block}}
"""


def render(store, company):
    primer = store.latest(company)
    claims = store.evidence(company)
    by_id = {c["id"]: c for c in claims}
    sources = store.sources(company)
    runs = store.rows("SELECT * FROM runs WHERE company=? ORDER BY id DESC LIMIT 10", (company,))
    content = []
    if primer:
        cited = set(primer['overview_claims']) | {i for section in primer['sections'] for i in section['supporting']+section['opposing']}
        if any(c['id'] in cited and c['state'] == 'quarantined' for c in claims):
            content.append('<div class="banner"><strong>Review required:</strong> a later audit quarantined evidence used in this publication. Do not rely on it until the report is rebuilt.</div>')
    if primer and primer.get("demo"):
        content.append('<div class="banner"><strong>SYNTHETIC DEMO — NOT INVESTMENT RESEARCH.</strong> '
                       'All evidence and assessments below are fictional test fixtures. No live sources or models were used.</div>')
    if runs and runs[0]["status"] != "succeeded":
        content.append('<div class="banner">Latest run: <strong>' + esc(runs[0]["status"]) +
                       '</strong>. This page may show the last accepted primer. Inspect run history below.</div>')
    content.append('<div class="eyebrow">Long-horizon research / company primer</div><h1>' + esc(company) + '</h1>')
    if primer:
        content.append('<p class="muted">' + esc(primer["identity"]) + '<br>Published ' +
                       esc(primer["created_at"]) + ' · Evidence checked independently by source</p>')
        content.append('<section id="overview"><p class="lead">' + esc(primer["overview"]) + ' ' + refs(primer["overview_claims"]) + '</p></section>')
    else:
        content.append('<p class="empty">No accepted primer yet. Run research from the command line; insufficient evidence never produces a fabricated report.</p>')
    active = [c for c in claims if not c["superseded"]]
    stats = [(len(sources), "discovered sources"), (len(active), "current claims"),
             (len(primer.get("conflicts", [])) if primer else 0, "numeric disagreements"),
             (sum(bool(s["failures"] or s["disabled"]) for s in sources), "unavailable sources")]
    content.append('<div class="stats">' + "".join('<div class="stat"><strong>' + str(n) + '</strong><small>' + label + '</small></div>' for n, label in stats) + '</div>')
    if primer:
        content.append('<section id="changes"><h2>What changed</h2>')
        changes = primer.get("changes", {})
        new = changes.get("new_claims", [])
        if new:
            for change in new[:12]:
                content.append('<p>' + esc(change["statement"]) + ' ' + refs([change["id"]]) +
                               '<br><small>Why it matters: ' + esc(change["why_it_matters"]) + '</small></p>')
            if len(new) > 12:
                content.append('<p class="muted">Showing the first 12 new claims. All changes are included in the JSON export.</p>')
        else:
            content.append('<p>No new claims in this publication.</p>')
        if changes.get("removed_or_superseded_ids"):
            content.append('<p>Removed from current synthesis or superseded: ' + refs(changes["removed_or_superseded_ids"]) + '</p>')
        content.append('</section><section id="questions"><h2>The open questions</h2>')
        for index, section in enumerate(primer["sections"], 1):
            content.append('<article class="card"><div class="eyebrow">Question ' + str(index) + ' · assessment, not established fact</div><h3>' +
                           esc(section["heading"]) + '</h3><p>' + esc(section["assessment"]) + '</p><div class="columns">')
            for heading, key in (("Evidence for", "supporting"), ("Evidence against", "opposing")):
                content.append('<div><strong>' + heading + '</strong>')
                if not section[key]:
                    content.append('<p class="muted">No validated evidence included. This is a coverage gap, not proof of absence.</p>')
                for claim_id in section[key]:
                    claim = by_id.get(claim_id)
                    if claim:
                        content.append('<p>' + esc(claim["statement"]) + ' ' + refs([claim_id]) + '</p>')
                content.append('</div>')
            content.append('</div><details open><summary>Unknowns &amp; what to watch</summary><div class="columns"><div>' +
                           items(section["unknowns"]) + '</div><div>' + items(section["watch"]) + '</div></div></details></article>')
        content.append('</section><section><h2>Disagreements &amp; coverage</h2>')
        for conflict in primer.get("conflicts", []):
            content.append('<p><strong>' + esc(" / ".join(conflict["key"])) + '</strong> ' + refs(conflict["claim_ids"]) +
                           '<br>' + esc(conflict["reason"]) + ((' Preferred reference: ' + refs([conflict["preferred"]])) if conflict["preferred"] else '') + '</p>')
        content.append(items(primer["coverage_gaps"]) + '</section>')
    content.append('<section id="evidence"><h2>Evidence ledger</h2><p class="muted">Trust tiers are rule-based labels, not probabilities. All versions remain available.</p>')
    for claim in reversed(claims):
        content.append('<details class="card" id="claim-' + str(claim["id"]) + '"><summary>[' + str(claim["id"]) + '] ' + esc(claim["statement"]) + '</summary>')
        for label in (claim["kind"], trust(claim), claim["state"], "included by relevance rule" if relevant(claim) else "low relevance"):
            content.append('<span class="tag">' + esc(label) + '</span>')
        content.append('<blockquote>' + esc(claim["quote"]) + '</blockquote><p>' + link(claim["url"], claim["title"]) +
                       '<br><small>Published: ' + esc(claim["published_at"] or "unknown") + ' · First retrieved: ' + esc(claim["fetched_at"]) +
                       ' · Source checked: ' + esc(claim["checked_at"] or "unknown") + '</small></p>')
        content.append('<p><strong>Trust:</strong> ' + esc(claim["trust_reason"]) + '<br><strong>Incentives:</strong> ' + esc(claim["incentives"]) +
                       '<br><strong>Relevance:</strong> ' + esc(claim["relevance_reason"]) + '</p>')
        content.append('<small>Metric: ' + esc(claim["metric"]) + ' · Value: ' + esc(claim["value"] or "not numerical") + ' · Unit: ' +
                       esc(claim["unit"] or "unknown") + ' · Period: ' + esc(claim["period"] or "unknown") + ' · Scope: ' + esc(claim["scope"] or "unknown") + '</small></details>')
    content.append('</section><section id="sources"><h2>Source health</h2><div class="scroll"><table><thead><tr><th>Source</th><th>Health</th><th>Last check</th><th>Discovery</th></tr></thead><tbody>')
    for source in sources:
        health = "disabled" if source["disabled"] else ("failed (" + str(source["failures"]) + ")" if source["failures"] else ("checked" if source["checked_at"] else "not fetched"))
        content.append('<tr><td>' + link(source["url"], source["title"]) + '<br><small>ID ' + str(source["id"]) + '</small></td><td>' + esc(health) +
                       '</td><td>' + esc(source["checked_at"] or "—") + '</td><td>' + esc(source["discovery"]) + '</td></tr>')
    content.append('</tbody></table></div></section><section id="runs"><h2>Run history</h2>')
    for run in runs:
        content.append('<details><summary>' + esc(run["started_at"]) + ' · ' + esc(run["status"]) + '</summary><pre>' +
                       esc(json.dumps(json.loads(run["details"]), indent=2)) + '</pre></details>')
    content.append('</section>')
    output = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + esc(company) +
              ' — Investor Primer</title><style>' + CSS + '</style></head><body><header><div class="brand">FIELDNOTES / INVESTOR PRIMER</div><nav><a href="#questions">Questions</a><a href="#evidence">Evidence</a><a href="#sources">Sources</a><a href="#runs">Runs</a></nav></header><main>' + "".join(content) + '</main><footer>Research aid, not a buy/sell recommendation. Rendered ' + esc(now()) + ' · Inspect original evidence before relying on an assessment.</footer></body></html>')
    public = store.root / "public"
    public.mkdir(exist_ok=True)
    slug = digest(company.casefold())[:12]
    filename = "primer-" + slug + ".html"
    (public / filename).write_text(output, encoding="utf-8")
    (public / "index.html").write_text(output, encoding="utf-8")
    if primer:
        write_json(public / ("primer-" + slug + ".json"), primer)
    return public / filename