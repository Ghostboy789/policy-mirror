"""Static site from artefacts/*.json. No server, no external scripts, same bytes on every run."""
import html
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Ghostboy789/policy-mirror"
HMDA = "https://ffiec.cfpb.gov/data-browser/"
FONTS = ("https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@75..100,400..800"
         "&family=IBM+Plex+Mono:wght@400;500&display=swap")
ARTEFACTS = ["holdout_result.json", "frozen.json", "fairness.json", "power_check.json", "scope.json"]
RACE_ORDER = ["White", "Black", "Hispanic or Latino", "Asian", "Joint", "Other", "Not available"]
BAND_ORDER = ["Upper", "Middle", "Moderate", "Low", "Unknown"]
BAND_LABEL = {"Upper": "Upper, 120%+", "Middle": "Middle, 80–120%", "Moderate": "Moderate, 50–80%",
              "Low": "Low, under 50%", "Unknown": "Income unknown"}
METHOD_LABEL = {"rules": "Six rules (frozen 2024)", "one_rule": "One rule: DTI 50% or more",
                "boosted": "Unrestricted boosted model", "approve_everyone": "Approve everyone"}


def esc(s):
    return html.escape(str(s))


def pct(x, d=1):
    return f"{x:.{d}f}%"


def pts(x, d=2):
    return f"{x:+.{d}f}".replace("-", "−")


def derived(res):
    """Differences quoted in the write-up, kept as an artefact so every number traces."""
    s = res["scores"]
    return {"rules_minus_approve_everyone_points": round(s["rules"]["agreement"] - s["approve_everyone"]["agreement"], 2),
            "rules_minus_one_rule_points": round(s["rules"]["agreement"] - s["one_rule"]["agreement"], 2),
            "boosted_minus_rules_points": round(s["boosted"]["agreement"] - s["rules"]["agreement"], 2),
            "refit_minus_rules_points": round(res["diagnostic_refit_2025"]["agreement"] - s["rules"]["agreement"], 2)}


def page(title, body, active, desc, script=""):
    nav = "".join(f'<a href="{href}"{" aria-current=\"page\"" if href == active else ""}>{name}</a>'
                  for href, name in [("index.html", "Result"), ("method.html", "Method")])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="masthead"><a class="mark" href="index.html">Policy Mirror</a><nav>{nav}</nav></header>
<main>
{body}
</main>
<footer>
<p>Data: public HMDA loan/application register, FFIEC / CFPB <a href="{HMDA}">Data Browser</a>, U.S. Bank National
Association (LEI 6BYL5QZYBDK8S7L73M02), 2024 and 2025. Closed-end, first-lien, owner-occupied, site-built 1–4 unit
purchase and refinance applications with a decision. Only aggregates are shown.</p>
<p>By Medhansh Shekhawat · <a href="{REPO}">GitHub</a> ·
<a href="https://www.linkedin.com/in/medhansh-shekhawat">LinkedIn</a> · Portfolio analysis, not legal or credit advice.</p>
</footer>
{script}</body>
</html>
"""


def rule_rows(res):
    out = []
    for i, r in enumerate(res["per_rule"], 1):
        cls = "deny" if r["decision"] == "deny" else "approve"
        out.append(
            f'<tr class="{cls}" data-node="{r["node"]}"><th scope="row">{i}</th>'
            f'<td class="cond">{esc(", ".join(r["conditions"]))}</td><td class="say">{r["decision"]}</td>'
            f'<td class="num" data-l="2024 rows">{r["rows"]:,}</td>'
            f'<td class="num" data-l="denied">{pct(r["deny_share"] * 100)}</td>'
            f'<td class="num" data-l="2025 rows">{r["test_rows"]:,}</td>'
            f'<td class="num" data-l="denied">{pct(r["test_bank_deny_share"] * 100)}</td></tr>')
    return "\n".join(out)


def gap_chart(rows, order, labels, ref, cid, title):
    """Unexplained-denial rate per group with its Wilson interval; labels sit above each line so phones can read it."""
    by = {r["group"]: r for r in rows}
    groups = [g for g in order if g in by]
    w, row_h, left, right, top = 420, 46, 8, 116, 34
    h = top + row_h * len(groups) + 26
    hi = 24
    x = lambda v: left + (w - left - right) * v / hi
    refv = by[ref]["unexplained_denial_rate"]
    out = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-labelledby="{cid}-t {cid}-d">',
           f'<title id="{cid}-t">{esc(title)}</title>',
           (f'<desc id="{cid}-d">Share of applications the rules approve that the bank denied, 2025, with 95% '
           f'intervals. Reference {esc(labels.get(ref, ref))}: {pct(refv)}.</desc>')]
    for v in range(0, hi + 1, 8):
        out.append(f'<line class="grid" x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{top - 6}" y2="{h - 22}"/>')
        out.append(f'<text class="tick" x="{x(v):.1f}" y="{h - 6}" text-anchor="middle">{v}%</text>')
    out.append(f'<line class="ref" x1="{x(refv):.1f}" x2="{x(refv):.1f}" y1="{top - 12}" y2="{h - 22}"/>')
    out.append(f'<text class="tick" x="{x(refv) + 5:.1f}" y="{top - 16}">reference {pct(refv)}</text>')
    for i, g in enumerate(groups):
        r = by[g]
        y = top + row_h * i + 30
        lo, up = r["unexplained_denial_wilson"]
        flag = r.get("flagged")
        cls = "dot flag" if flag else ("dot ref-dot" if g == ref else "dot")
        note = pct(r["unexplained_denial_rate"]) + (f' ({pts(r["gap_vs_reference_points"], 1)})' if g != ref else "")
        out.append(f'<text class="lab" x="{left}" y="{y - 12:.1f}">{esc(labels.get(g, g))}</text>')
        out.append(f'<line class="ci{" flag" if flag else ""}" x1="{x(lo):.1f}" x2="{x(min(up, hi)):.1f}" '
                   f'y1="{y:.1f}" y2="{y:.1f}"/>')
        out.append(f'<circle class="{cls}" cx="{x(r["unexplained_denial_rate"]):.1f}" cy="{y:.1f}" r="4.5"/>')
        out.append(f'<text class="val{" flag" if flag else ""}" x="{w - right + 8}" y="{y + 4:.1f}">{note}</text>')
    out.append("</svg>")
    return "\n".join(out)


def reasons_table(fair):
    d = fair["2025"]["denial_reasons"]
    keys = sorted(set(d["explained_denials"]) | set(d["unexplained_denials"]),
                  key=lambda k: -d["unexplained_denials"].get(k, 0))
    rows = []
    for k in keys:
        a, b = d["explained_denials"].get(k, 0) * 100, d["unexplained_denials"].get(k, 0) * 100
        rows.append(f'<tr><th scope="row">{esc(k)}</th><td class="num">{pct(a)}</td>'
                    f'<td class="num{" hot" if b >= 15 else ""}">{pct(b)}</td></tr>')
    return "\n".join(rows)


def try_form(frozen):
    """The frozen tree, walked in the browser. Same splits as scoring; words only for display."""
    rules = [{"node": r["node"], "splits": r["splits"], "decision": r["decision"]} for r in frozen["rules"]]
    return rules


def index(res, frozen, fair):
    s = res["scores"]["rules"]
    d = derived(res)
    ap = res["scores"]["approve_everyone"]["agreement"]
    race = fair["2025"]["race_ethnicity"]
    band = fair["2025"]["income_band"]
    by_race = {r["group"]: r for r in race}
    body = f"""
<section class="lede">
<p class="kicker">U.S. Bank mortgage decisions · rules fitted on 2024 · tested once on 2025</p>
<h1>Six rules agreed with the bank on <span class="big">{pct(s['agreement'])}</span> of {res['test_rows']:,}
decisions a year later.</h1>
<p class="verdict"><strong>{res['verdict']}</strong> against a bar set before the 2025 file was downloaded:
at least 90.0% agreement, the interval's low end at least 89.0%, kappa's low end at least 0.40.
Interval {pct(s['wider_interval'][0], 2)} to {pct(s['wider_interval'][1], 2)} (county bootstrap);
kappa {s['kappa']:.2f} ({s['kappa_interval'][0]:.2f} to {s['kappa_interval'][1]:.2f}).</p>
<p class="caveat">Read it against the floor: approving everyone scores {pct(ap)}, because the bank denied only
{pct(res['bank_deny_rate'])}. The rules add {pts(d['rules_minus_approve_everyone_points'], 1)} points, and one
DTI cut does nearly all of that.</p>
</section>

<section class="policy" aria-labelledby="policy-h">
<h2 id="policy-h">The policy, as six rules</h2>
<p class="col">A tree with at most six leaves, fitted once on {frozen['train_rows']:,} applications from 2024, using only
facts the bank had before it decided. No race, sex, age or location. In plain words: <strong>deny if DTI is 50% or
more, or income is $28k or less; otherwise approve.</strong></p>
<div class="table-wrap"><table class="rules">
<thead><tr><th scope="col">#</th><th scope="col">Rule</th><th scope="col">Says</th><th scope="col" class="num">2024
rows</th><th scope="col" class="num">Bank denied</th><th scope="col" class="num">2025 rows</th><th scope="col"
class="num">Bank denied</th></tr></thead>
<tbody>
{rule_rows(res)}
</tbody></table></div>

<form class="try" id="try" aria-describedby="try-out">
<p class="try-h">Run an applicant through the rules</p>
<label>DTI <select name="dti">
<option value="15">under 20%</option><option value="25">20–29%</option><option value="33">30–35%</option>
<option value="40" selected>36–49%</option><option value="55">50–60%</option><option value="65">over 60%</option>
</select></label>
<label>Income, $k <input name="income" type="number" min="0" step="1" value="95" inputmode="numeric"></label>
<label>Purpose <select name="purpose"><option value="1">Home purchase</option><option value="31">Refinance</option>
<option value="32">Cash-out refinance</option></select></label>
<label>Loan type <select name="loan_type"><option value="1">Conventional</option><option value="2">FHA</option>
<option value="3">VA</option><option value="4">USDA</option></select></label>
<label>Property value, $ <input name="property_value" type="number" min="0" step="1000" value="450000"
inputmode="numeric"></label>
<output id="try-out" aria-live="polite">Fill in the fields to see which rule fires.</output>
</form>
</section>

<section class="gaps" aria-labelledby="gaps-h">
<h2 id="gaps-h">Where the rules and the bank disagree</h2>
<p class="col">The rules approved {s['confusion']['rules_approve_bank_deny']:,} applications the bank denied, and denied
{s['confusion']['rules_deny_bank_approve']:,} it approved. Below: among applications the rules approve, the share the
bank denied anyway. Dots in red are flagged: a gap of at least 2.0 points against the reference group, with an
interval that excludes zero.</p>
<figure>
{gap_chart(race, RACE_ORDER, {"White": "White, non-Hispanic"}, "White", "race", "Unexplained denials by race")}
<figcaption>By race and ethnicity, 2025. Black applicants the rules would approve were denied
{pct(by_race['Black']['unexplained_denial_rate'])} of the time, against {pct(by_race['White']['unexplained_denial_rate'])}
for White applicants. "Other" has {by_race['Other']['applications']} applications, too few to flag.</figcaption>
</figure>
<figure>
{gap_chart(band, BAND_ORDER, BAND_LABEL, "Upper", "band", "Unexplained denials by income band")}
<figcaption>By income against the area median, 2025. The 2024 fit shows the same pattern.</figcaption>
</figure>

<h3>What the bank said when the rules disagreed</h3>
<p class="col">First denial reason, 2025. When the rules agree with a denial, the bank almost always cites DTI. When they
don't, it cites collateral, credit history and verification: the appraisal, the credit file and the paperwork, all
missing from public HMDA.</p>
<div class="table-wrap narrow"><table>
<thead><tr><th scope="col">Reason</th><th scope="col" class="num">Rules agree</th>
<th scope="col" class="num">Rules approve</th></tr></thead>
<tbody>
{reasons_table(fair)}
</tbody></table></div>
<p class="note col"><strong>How to read a flag.</strong> HMDA has no credit score, assets, employment record or appraisal
detail. A flag marks where a fair-lending review would look first. It is not a finding of discrimination.</p>
</section>
"""
    rules = json.dumps(try_form(frozen), separators=(",", ":"))
    script = f"""<script>
(() => {{
  const rules = {rules};
  const test = {json.dumps({str(r['node']): [r['test_rows'], r['test_bank_deny_share']] for r in res['per_rule']},
                             separators=(",", ":"))};
  const form = document.getElementById("try"), out = document.getElementById("try-out");
  const rows = [...document.querySelectorAll(".rules tbody tr")];
  function run() {{
    const v = Object.fromEntries([...new FormData(form)].map(([k, x]) => [k, Number(x)]));
    const hit = rules.find(r => r.splits.every(([f, op, t]) => op === ">" ? v[f] > t : v[f] <= t));
    rows.forEach(tr => tr.classList.toggle("on", Number(tr.dataset.node) === hit.node));
    const i = rules.indexOf(hit) + 1, [n, p] = test[hit.node];
    out.textContent = `Rule ${{i}} fires: the rules say ${{hit.decision}}. In 2025 the bank denied `
      + `${{(p * 100).toFixed(1)}}% of the ${{n.toLocaleString("en-US")}} applications that landed here.`;
  }}
  form.addEventListener("input", run);
  run();
}})();
</script>
"""
    return page("Policy Mirror: one bank's mortgage policy as six rules", body, "index.html",
                f"Six rules fitted on U.S. Bank's 2024 HMDA decisions agreed on {pct(s['agreement'])} of 2025 decisions.",
                script)


def method(res, frozen, power, scope):
    sc = res["scores"]
    d = derived(res)
    rows = "\n".join(
        f'<tr{" class=\"me\"" if k == "rules" else ""}><th scope="row">{METHOD_LABEL[k]}</th>'
        f'<td class="num">{pct(v["agreement"], 2)}</td>'
        f'<td class="num">{pct(v["wider_interval"][0], 2)} – {pct(v["wider_interval"][1], 2)}</td>'
        f'<td class="num">{v["kappa"]:.2f}</td><td class="num">{pct(v["rules_deny_rate"])}</td></tr>'
        for k, v in sc.items())
    s24 = scope[next(k for k in scope if "_2024_" in k)]
    s25 = scope[next(k for k in scope if "_2025_" in k)]
    body = f"""
<section class="lede short">
<p class="kicker">Method</p>
<h1>Plan first, data second, one look at 2025.</h1>
<p class="col">The full pre-registered plan is <a href="{REPO}/blob/main/PLAN.md">PLAN.md</a>. It was committed
before the 2025 file was downloaded; the rules were frozen with a hash of the tree and of the 2025 file before any
2025 decision was read; the test then ran once and its result can't be overwritten.</p>
</section>
<section>
<h2>Scope</h2>
<p class="col">{s24['funnel']['all rows']:,} decided 2024 records narrow to {s24['in_scope']:,} in scope;
{s25['funnel']['all rows']:,} 2025 records narrow to {s25['in_scope']:,}. In scope: closed-end, first lien,
principal residence, site-built 1–4 units, purchase, refinance or cash-out refinance. Withdrawn and incomplete files are
out, because the bank never decided them.</p>
<h2>Baselines on 2025</h2>
<div class="table-wrap"><table>
<thead><tr><th scope="col">Method</th><th scope="col" class="num">Agreement</th><th scope="col" class="num">95%
interval (wider)</th><th scope="col" class="num">Kappa</th><th scope="col" class="num">Deny rate</th></tr></thead>
<tbody>
{rows}
</tbody></table></div>
<p class="col">The bank denied {pct(res['bank_deny_rate'])}. Six rules beat one rule by {pts(d['rules_minus_one_rule_points'])}
points; the boosted model beats the six rules by {pts(d['boosted_minus_rules_points'])}. Refitting the same six-leaf
method on 2025 itself scores {pct(res['diagnostic_refit_2025']['agreement'], 2)}, so the 2024 rules lost almost nothing
to drift.</p>
<h2>Intervals</h2>
<p class="col">Two 95% intervals for agreement, and the pass rule uses the wider one: a Wilson interval treating
applications as independent ({pct(sc['rules']['wilson'][0], 2)} to {pct(sc['rules']['wilson'][1], 2)}), and a bootstrap
that resamples whole counties, 2,000 draws, seed 2024 ({pct(sc['rules']['county_bootstrap'][0], 2)} to
{pct(sc['rules']['county_bootstrap'][1], 2)}). Kappa's interval comes from the same county bootstrap. Group gaps use
Newcombe's interval for a difference of two proportions.</p>
<h2>Power check</h2>
<p class="col">Before the freeze, on 2024 only: fit on a random half, score the other, and scale the county-bootstrap
half-width to the 2025 row count. Expected half-width {power['expected_agreement_halfwidth_points']:.2f} points of
agreement and {power['expected_kappa_halfwidth']:.3f} of kappa, under the 1.0 and 0.05 limits, so noise alone could
not decide the test.</p>
<h2>Fields</h2>
<p class="col">Used: DTI, combined LTV, income, loan amount, property value, loan-to-income, term, purpose, loan type,
conforming, preapproval requested, applied direct. Blank values take the 2024 median, so no rule can key on a blank.
Never used: race, ethnicity, sex, age, any geography, tract demographics, AUS type, denial reasons, and every field that
exists only after a decision (rate, costs, purchaser).</p>
<h2>Limits</h2>
<p class="col">HMDA has no repayment outcome, so this says what the policy looks like, not whether it is good. There is
no credit score, which is why credit history dominates the disagreements. The lender was picked on 2024 fits so that
the test could go either way, and the plan says so. One bank, one product scope, two years.</p>
</section>
"""
    return page("Policy Mirror: method", body, "method.html", "How the six-rule policy test was set up and run.")


CSS = """:root{
  --paper:#f4f5f2; --ink:#17202a; --muted:#5b6670; --rule:#d5d9d4; --grid:#e6e9e4; --accent:#b42318;
  --deny-bg:#f6e3df; --on:#fff6c8;
  --display:"Archivo",ui-sans-serif,sans-serif; --mono:"IBM Plex Mono",ui-monospace,monospace;
  --col:68ch; --wide:1040px;
}
@media (prefers-color-scheme:dark){:root{
  --paper:#12161a; --ink:#e7eaec; --muted:#9aa4ab; --rule:#2c3338; --grid:#1b2125; --accent:#ff6b5b;
  --deny-bg:#3a1f1c; --on:#3b3412;
}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;color:var(--ink);font:400 17px/1.55 var(--display);font-stretch:100%;
  background-color:var(--paper);
  background-image:linear-gradient(var(--grid) 1px,transparent 1px);background-size:100% 28px}
a{color:inherit;text-decoration-thickness:1px;text-underline-offset:3px}
a:hover{color:var(--accent)}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.masthead{display:flex;justify-content:space-between;align-items:baseline;max-width:var(--wide);margin:0 auto;
  padding:18px 24px;border-bottom:2px solid var(--ink)}
.mark{font-weight:800;font-stretch:75%;text-transform:uppercase;letter-spacing:.06em;text-decoration:none}
nav a{margin-left:22px;text-decoration:none;color:var(--muted)}
nav a[aria-current]{color:var(--ink);border-bottom:2px solid var(--accent)}
main{max-width:var(--wide);margin:0 auto;padding:0 24px}
section{padding:56px 0 8px}
.lede{padding-top:64px}
.lede.short{padding-bottom:0}
.kicker{font:500 13px/1.4 var(--mono);text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:0 0 18px}
h1{font-weight:700;font-stretch:80%;font-size:clamp(34px,5.2vw,62px);line-height:1.04;letter-spacing:-.01em;
  max-width:19ch;margin:0 0 28px}
.big{font-variant-numeric:tabular-nums;color:var(--accent)}
h2{font-weight:750;font-stretch:80%;font-size:30px;line-height:1.1;margin:0 0 14px}
h3{font-weight:700;font-size:20px;margin:44px 0 8px}
.col,.verdict,.caveat{max-width:var(--col)}
.verdict{font-size:19px}
.verdict strong{font:500 15px/1 var(--mono);letter-spacing:.1em;padding:4px 8px;border:1.5px solid var(--ink);
  margin-right:6px;vertical-align:2px}
.caveat{color:var(--muted);border-left:3px solid var(--accent);padding-left:14px}
.num,td.num,th.num{font-family:var(--mono);font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}
.table-wrap{overflow-x:auto;margin:22px 0}
.table-wrap.narrow{max-width:640px}
table{border-collapse:collapse;width:100%;font-size:15px;background:var(--paper)}
th,td{padding:9px 10px;border-bottom:1px solid var(--rule);text-align:left;vertical-align:top}
thead th{font:500 12px/1.3 var(--mono);text-transform:uppercase;letter-spacing:.06em;color:var(--muted);
  border-bottom:1.5px solid var(--ink)}
tbody th{font-weight:600}
.rules tr.deny .say{color:var(--accent);font-weight:700;text-transform:uppercase;font-size:13px;letter-spacing:.05em}
.rules tr.approve .say{text-transform:uppercase;font-size:13px;letter-spacing:.05em;color:var(--muted)}
.rules tr{transition:background-color .25s ease-out}
.rules tr.on{background:var(--on)}
tr.me th,tr.me td{font-weight:700}
.hot{color:var(--accent);font-weight:600}
.try{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px 18px;padding:20px;
  border:1.5px solid var(--ink);margin:8px 0 0;background:var(--paper)}
.try-h{grid-column:1/-1;margin:0;font:500 13px/1.4 var(--mono);text-transform:uppercase;letter-spacing:.08em}
.try label{display:flex;flex-direction:column;gap:6px;font-size:14px;color:var(--muted)}
.try select,.try input{font:500 16px/1.2 var(--mono);color:var(--ink);background:var(--paper);
  border:1px solid var(--muted);border-radius:0;padding:8px}
.try output{grid-column:1/-1;font-size:18px;min-height:2.4em}
figure{margin:30px 0}
figcaption{max-width:var(--col);color:var(--muted);font-size:15px}
.chart{width:100%;height:auto;max-width:600px;display:block}
.chart .grid{stroke:var(--rule);stroke-width:1}
.chart .tick{font:12px var(--mono);fill:var(--muted)}
.chart .lab{font:600 14px var(--display);fill:var(--ink);paint-order:stroke;stroke:var(--paper);stroke-width:5px;stroke-linejoin:round}
.chart .val{font:12.5px var(--mono);fill:var(--muted)}
.chart .val.flag{fill:var(--accent);font-weight:500}
.chart .ci{stroke:var(--muted);stroke-width:2}
.chart .ci.flag{stroke:var(--accent)}
.chart .dot{fill:var(--paper);stroke:var(--ink);stroke-width:2}
.chart .dot.flag{fill:var(--accent);stroke:var(--accent)}
.chart .ref-dot{fill:var(--ink)}
.chart .ref{stroke:var(--ink);stroke-dasharray:3 4}
.note{font-size:15px;color:var(--muted);margin-top:28px}
footer{max-width:var(--wide);margin:72px auto 0;padding:22px 24px 48px;border-top:2px solid var(--ink);
  font-size:13px;color:var(--muted)}
footer p{max-width:90ch}
@media (max-width:600px){
  body{font-size:16px}
  section{padding-top:40px}
  nav a{margin-left:14px}
  table{font-size:13px}
  th,td{padding:7px 6px}
  .chart .lab{font-size:17px}
  .chart .val{font-size:13.5px}
  .chart .tick{font-size:14px}
  .rules thead{display:none}
  .rules tr{display:grid;grid-template-columns:1.6em 1fr auto;gap:2px 8px;padding:10px 0;border-bottom:1px solid var(--rule)}
  .rules th,.rules td{border:0;padding:0}
  .rules td.num{text-align:left;font-size:13px}
  .rules td.num::before{content:attr(data-l) " ";color:var(--muted);font-family:var(--display)}
  .rules td.num:nth-of-type(3),.rules td.num:nth-of-type(5){grid-column:2}
  .rules td.num:nth-of-type(4),.rules td.num:nth-of-type(6){grid-column:3;text-align:right}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""


def build(art=ROOT / "artefacts", out=ROOT / "site"):
    art, out = Path(art), Path(out)
    load = lambda n: json.loads((art / n).read_text())
    res, frozen, fair, power, scope = (load(n) for n in ARTEFACTS)
    (art / "derived.json").write_text(json.dumps(derived(res), indent=2) + "\n")
    if out.exists():
        shutil.rmtree(out)
    (out / "data").mkdir(parents=True)
    (out / "index.html").write_text(index(res, frozen, fair))
    (out / "method.html").write_text(method(res, frozen, power, scope))
    (out / "style.css").write_text(CSS)
    for n in ARTEFACTS + ["derived.json"]:
        shutil.copyfile(art / n, out / "data" / n)
    return out


if __name__ == "__main__":
    print(build(*sys.argv[1:]))
