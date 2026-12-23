#!/usr/bin/env python3
"""Builds one grade-boundary page per unit (e.g. wma13-grade-boundaries.html) from the
numbers already on the series pages, links them from the hub and the series pages,
and adds them to sitemap.xml.

Run from the repo root:   python3 tools/build_unit_pages.py
Add a unit code to UNITS to give it a page. Safe to re-run: it rewrites its own output.
"""
import re, json, glob, html, datetime, os, sys

UNITS = []   # filled below: every unit that appears on a series page
SITE = "https://www.ialpapertracker.com/"
TODAY = datetime.date.today().isoformat()
MONTHS = {"january": ("01", "January", "Jan"), "june": ("06", "June", "Jun"), "october": ("10", "October", "Oct")}
e = html.escape

def full_ums_mark(u):
    """Lowest raw mark that gets the unit's full UMS (same rule as the calculator on every page)."""
    b = u["b"]; star = u["l"] == "A2" and len(b) >= 6
    iA = 1 if star else 0; A, B = b[iA], b[iA + 1]; cap = u["m"]
    if A > B:
        if not star: cap = A + 2 * (A - B)
        elif u["m"] - A > 2 * (A - B): cap = b[0] + (b[0] - A)
    return min(u["m"], cap)

# ---- read every series page
series = []   # {file, sid, long, short, units:{code: unit}}
for f in sorted(glob.glob("ial-grade-boundaries-*-20*.html")):
    t = open(f, encoding="utf8").read()
    m = re.search(r"var D=(\[.*?\]);\n", t)
    if not m: continue
    mon, yr = re.match(r"ial-grade-boundaries-(\w+)-(\d{4})\.html", f).groups()
    num, long, short = MONTHS[mon]
    series.append({"file": f, "sid": f"{yr}-{num}", "long": f"{long} {yr}", "short": f"{short} {yr}",
                   "units": {u["c"]: u for u in json.loads(m.group(1))}})
series.sort(key=lambda s: s["sid"])
for s_ in reversed(series):          # newest series first, so units keep the order students know
    for c in s_["units"]:
        if "/" not in c and c not in UNITS: UNITS.append(c)
base_css = re.search(r"<style>(.*?)/\* gen:css \*/", open(series[-1]["file"], encoding="utf8").read(), re.S).group(1)

SUBJ_OF = {}
for s_ in series:
    for c, u in s_["units"].items():
        if "/" not in c: SUBJ_OF[c] = u["s"]

def rows_for(code):
    out = []
    for s in series:
        for c, u in s["units"].items():
            if c == code or c.startswith(code + "/"):
                v = c[len(code) + 1:] if "/" in c else ""
                out.append({"s": s, "v": v, "u": u, "full": full_ums_mark(u)})
    return out

SUBJ_SHORT = {"Mathematics": "Maths", "Further Mathematics": "Further Maths", "Information Technology": "IT"}
META = {}   # code -> {subj, unit ("P3" / "Unit 4"), long ("Pure Mathematics 3"), label ("Maths P3")}
for s_ in series:
    for c, u in s_["units"].items():
        if "/" in c: continue
        tok, _, rest = u["n"].partition(" ")
        unit = "Unit " + tok[1:] if re.fullmatch(r"U\d+", tok) else tok
        subj = SUBJ_SHORT.get(u["s"], u["s"])
        META[c] = {"subj": subj, "unit": unit, "long": rest, "label": f"{subj} {unit}"}
def page_name(code):
    m = META[code]; return "ial-" + re.sub(r"[^a-z0-9]+", "-", m["label"].lower()).strip("-") + "-grade-boundaries.html"

def chart(code, main, gi, grade):
    """Static line chart of one grade's boundary on the main paper, oldest to newest."""
    W, H, L, R, T, B = 880, 260, 44, 20, 16, 36
    vals = [r["u"]["b"][gi] for r in main]; mx = main[0]["u"]["m"]
    lo, hi = min(vals), max(vals); pad = max(2, round((hi - lo) * 0.25))
    y0, y1 = max(0, lo - pad), min(mx, hi + pad)
    step = max(1, round((y1 - y0) / 4)); n = len(main)
    X = lambda i: L + (W - L - R) * (i / (n - 1) if n > 1 else .5)
    Y = lambda v: T + (H - T - B) * (1 - (v - y0) / (y1 - y0 or 1))
    g = []
    t = y0 - y0 % step + (step if y0 % step else 0)
    while t <= y1:
        g.append(f'<line x1="{L}" x2="{W-R}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" class="grid"/><text x="{L-8}" y="{Y(t)+4:.1f}" text-anchor="end" class="ax">{t}</text>')
        t += step
    for i, r in enumerate(main):
        if r["s"]["sid"].endswith("-01"):
            g.append(f'<text x="{X(i):.1f}" y="{H-12}" text-anchor="middle" class="ax">{r["s"]["sid"][:4]}</text>')
        g.append(f'<line x1="{X(i):.1f}" x2="{X(i):.1f}" y1="{H-B}" y2="{H-B+4}" class="grid"/>')
    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals))
    dots = "".join(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="4" class="dot"><title>{e(r["s"]["long"])}: {v}/{mx} for grade {grade}</title></circle>'
                   for i, (r, v) in enumerate(zip(main, vals)))
    last = f'<text x="{X(n-1)-8:.1f}" y="{Y(vals[-1])-10:.1f}" text-anchor="end" class="lab">{vals[-1]}</text>'
    return (f'<div class="tw chartw"><svg viewBox="0 0 {W} {H}" role="img" aria-label="{e(code)} grade {grade} boundary on the main paper from {e(main[0]["s"]["long"])} to {e(main[-1]["s"]["long"])}">'
            f'{"".join(g)}<polyline points="{pts}" class="line"/>{dots}{last}</svg></div>')

def build(code):
    rows = rows_for(code)
    if not rows: sys.exit(f"No data for {code}")
    main = [r for r in rows if not r["v"]] or rows
    u = main[-1]["u"]; name = u["n"]; subj = u["s"]; mx = u["m"]; ums = u["u"]
    star = len(u["b"]) >= 6; letters = ["A*", "A", "B", "C", "D", "E"] if star else ["A", "B", "C", "D", "E"]
    iA = 1 if star else 0
    first, last = main[0], main[-1]; prev = main[-2] if len(main) > 1 else None
    A = [r["u"]["b"][iA] for r in main]
    lo_r = min(main, key=lambda r: r["u"]["b"][iA]); hi_r = max(main, key=lambda r: r["u"]["b"][iA])
    avg = sum(A) / len(A)
    url = SITE + page_name(code)
    M = META[code]; lab = M["label"]; isU = M["unit"].startswith("Unit")
    short_alt = "" if isU else M["long"].replace("Mathematics ", "")     # what people type: "Pure 2", "Mechanics 1"
    aka = f" (also called Paper {M['unit'][5:]})" if isU else (f" ({short_alt}, {M['long']})" if short_alt != M["long"] else f" ({M['long']})")
    tlab = lab if isU else f"{lab} ({short_alt})"
    title = f"IAL {tlab} Grade Boundaries ({code}) – Every Series {first['s']['sid'][:4]}–{last['s']['sid'][:4]}"
    desc = (f"Edexcel IAL {lab} ({code}) grade boundaries for every series, {first['s']['long']} to {last['s']['long']}: "
            f"raw marks for {letters[0]} to E, the full-UMS mark, a trend chart and a UMS calculator.")
    lb = last["u"]["b"]
    # --- quick answers, written as sentences
    qa = []
    top = f"<b>{lb[0]}</b> out of {mx} for an {letters[0]}" + (f", <b>{lb[1]}</b> for an A" if star else "")
    qa.append(f"In <b>{e(last['s']['long'])}</b>, the most recent series, {e(lab)} ({code}) needed {top} and <b>{lb[-1]}</b> for an E.")
    if prev:
        d = lb[iA] - prev["u"]["b"][iA]
        mv = "stayed the same" if d == 0 else f"went {'up' if d > 0 else 'down'} by {abs(d)} mark{'s' if abs(d) != 1 else ''}"
        qa.append(f"Compared with {e(prev['s']['long'])}, the A boundary {mv} ({prev['u']['b'][iA]} to {lb[iA]}).")
    qa.append(f"Across {len(main)} series since {e(first['s']['long'])}, the A boundary on the main paper has been as low as <b>{lo_r['u']['b'][iA]}</b> ({e(lo_r['s']['long'])}) "
              f"and as high as <b>{hi_r['u']['b'][iA]}</b> ({e(hi_r['s']['long'])}). The average is <b>{avg:.1f}</b> out of {mx}.")
    if star:
        S = [r["u"]["b"][0] for r in main if len(r["u"]["b"]) >= 6]
        qa.append(f"The A* boundary has ranged from <b>{min(S)}</b> to <b>{max(S)}</b>, averaging <b>{sum(S)/len(S):.1f}</b>.")
    else:
        qa.append(f"{code} is an AS unit, so the top grade on this paper is A. There is no A* on a single AS unit.")
    fl = last["full"]
    qa.append(f"Full UMS ({ums} out of {ums}) in {e(last['s']['long'])} needed <b>{fl}</b> raw marks" + (", so you did not need full marks." if fl < mx else ", which is full marks."))
    # --- table, newest first
    head = "<th>Series</th><th>Max</th>" + "".join(f"<th>{l}</th>" for l in letters) + "<th>Full UMS</th>"
    trs = []
    for r in sorted(rows, key=lambda r: (r["s"]["sid"], r["v"] == ""), reverse=True):
        b = r["u"]["b"]; cells = b if len(b) == len(letters) else (["–"] * (len(letters) - len(b)) + b)
        tag = f"<small>variant paper {e(r['v'])}</small>" if r["v"] else ""
        trs.append(f'<tr><td class="u"><b><a href="{r["s"]["file"]}">{e(r["s"]["long"])}</a></b>{tag}</td><td>{r["u"]["m"]}</td>'
                   + "".join(f"<td>{c}</td>" for c in cells) + f'<td class="full">{r["full"]}</td></tr>')
    def words(b):
        L = letters if len(b) == len(letters) else letters[len(letters) - len(b):]
        parts = [f"{v} for {'an' if g[0] in 'AE' else 'a'} {g}" for g, v in zip(L, b)]
        return ", ".join(parts[:-1]) + " and " + parts[-1]
    bys = []
    for r in sorted(main, key=lambda r: r["s"]["sid"], reverse=True):
        sid = r["s"]["long"].lower().replace(" ", "-")
        line = f'In <b>{e(r["s"]["long"])}</b>, IAL {e(lab)} ({code}) needed {words(r["u"]["b"])}, out of {r["u"]["m"]}. Full UMS needed {r["full"]}.'
        for v in [x for x in rows if x["v"] and x["s"] is r["s"]]:
            line += f' The variant paper {e(v["v"])} needed {words(v["u"]["b"])}.'
        bys.append(f'<li id="{sid}">{line}</li>')
    # --- calculator data, newest first
    D = [{"t": r["s"]["long"] + (f" · variant paper {r['v']}" if r["v"] else ""), "sid": r["s"]["sid"], "v": r["v"], "m": r["u"]["m"], "l": r["u"]["l"], "u": r["u"]["u"], "b": r["u"]["b"]}
         for r in sorted(rows, key=lambda r: (r["s"]["sid"], r["v"] == ""), reverse=True)]
    sibs = [c for c in UNITS if c != code and SUBJ_OF[c] == subj]
    link = lambda c: f'<a href="{page_name(c)}">{e(META[c]["label"])} ({c})</a>'
    related = ""
    if sibs: related += f'<p class="related"><b>Other {e(subj)} units:</b> ' + " · ".join(link(c) for c in sibs) + "</p>"
    related += '<p class="related"><b>Other subjects:</b> <a href="ial-grade-boundaries.html#units">grade boundaries for every unit</a></p>'
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "name": title, "description": desc, "url": url, "dateModified": TODAY},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "IAL Paper Tracker", "item": SITE},
            {"@type": "ListItem", "position": 2, "name": "IAL grade boundaries", "item": SITE + "ial-grade-boundaries.html"},
            {"@type": "ListItem", "position": 3, "name": f"{lab} ({code})", "item": url}]}]}
    nice = datetime.date.today().strftime("%-d %B %Y")
    page = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="IAL Paper Tracker">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}og-image.png">
<meta name="theme-color" content="#1c5cab">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="icon-512.png">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Condensed:wght@600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap">
<script>try{{var t=localStorage.getItem("theme");if(t==="dark"||t==="light")document.documentElement.dataset.theme=t;}}catch(e){{}}</script>
<script>window.va = window.va || function () {{ (window.vaq = window.vaq || []).push(arguments); }};</script>
<script defer src="/_vercel/insights/script.js"></script>
<style>{base_css}
.glance-card{{margin-top:24px}} .glance-card h2{{margin-top:0}}
.glance{{margin:8px 0 0;padding-left:20px}} .glance li{{margin:6px 0}} .glance b{{color:var(--ink)}}
.related{{font-size:15px;margin:14px 0 0}}
.calc{{margin-top:20px}} .calc h2{{margin-top:0}}
.calc-row{{display:flex;flex-wrap:wrap;gap:12px;margin:12px 0}}
.calc-row label{{display:flex;flex-direction:column;gap:4px;font-size:14px;font-weight:600;color:var(--ink);flex:1 1 220px;min-width:0}}
.calc-row select,.calc-row input{{font:inherit;font-weight:400;padding:9px 10px;border:1px solid var(--rule);border-radius:8px;background:var(--bg);color:var(--ink);width:100%;min-width:0}}
.calc-out{{background:var(--head);border-radius:8px;padding:12px 14px;color:var(--ink)}}
.calc-note{{font-size:14px;margin:12px 0 0}}
.calc-save{{font:inherit;font-weight:600;margin-top:12px;background:var(--accent);color:#fff;border:0;border-radius:8px;padding:9px 16px;cursor:pointer}}
td.u small{{font-weight:400}} td.u a{{text-decoration:none}}
.chartw{{padding:8px 8px 0}} .chartw svg{{display:block;width:100%;min-width:560px;height:auto}}
.chartw .grid{{stroke:var(--rule);stroke-width:1}} .chartw .ax{{fill:var(--ink-2);font:12px "IBM Plex Sans",system-ui,sans-serif}}
.chartw .line{{fill:none;stroke:var(--accent);stroke-width:2;stroke-linejoin:round}} .chartw .dot{{fill:var(--accent);stroke:var(--surface);stroke-width:2}}
.chartw .lab{{fill:var(--ink);font:600 13px "IBM Plex Sans",system-ui,sans-serif}}
.updated{{font-size:13px;margin:10px 0 0}}
.bys li{{scroll-margin-top:12px;font-size:15px}}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<main>
<p class="crumb"><a href="./">IAL Paper Tracker</a> › <a href="ial-grade-boundaries.html">IAL grade boundaries</a> › {e(lab)} ({code})</p>
<div class="card">
<h1>IAL {e(tlab)} grade boundaries ({code})</h1>
<p>Raw-mark grade boundaries for Edexcel International A Level (IAL) <b>{e(lab)}</b>{e(aka)}, {e(M["long"]) + ", " if isU else ""}paper code <b>{code}</b>, in every exam series from {e(first['s']['long'])} to {e(last['s']['long'])}. {code} is an {u['l']} unit marked out of {mx} and worth {ums} UMS. The <b>Full UMS</b> column is the raw mark that already gets all {ums} UMS.</p>
<ul class="jump"><li><a href="#answers">Quick answers</a></li><li><a href="#all-series">Every series</a></li><li><a href="#by-series">Series by series</a></li><li><a href="#trend">Chart</a></li><li><a href="#ums-calculator">UMS calculator</a></li></ul>
<p class="updated">Last updated {nice}. Numbers copied from Pearson's official IAL grade boundary documents, linked on each series page.</p>
</div>
<section class="card glance-card"><h2 id="answers">{e(lab)} grade boundaries: quick answers</h2>
<ul class="glance">{"".join(f"<li>{q}</li>" for q in qa)}</ul></section>
<h2 id="all-series">{e(lab)} ({code}) grade boundaries in every series</h2>
<p>Newest first. Click a series to see every unit from that series. Variant papers are the time-zone versions of the same paper and have their own boundaries.</p>
<div class="tw"><table><thead><tr>{head}</tr></thead><tbody>
{chr(10).join(trs)}
</tbody></table></div>
<h2 id="by-series">{e(tlab)} grade boundaries, series by series</h2>
<p>The same numbers in words, newest first, so you can find one exam series quickly.</p>
<ul class="glance bys">{"".join(bys)}</ul>
<h2 id="trend">How the {e(lab)} A boundary has moved</h2>
<p>The raw mark needed for an A on the main paper in each series, oldest on the left. A higher boundary usually means students found that paper easier. Hover or tap a point for the series and mark.</p>
{chart(code, main, iA, "A")}
<section class="card calc" id="ums-calculator">
<h2>{e(lab)} ({code}) raw mark to UMS calculator</h2>
<p>Pick the series of the {code} paper you did and type your raw mark to see your grade, your UMS and how many more marks you need for the next grade.</p>
<div class="calc-row">
<label>Series<select id="calcUnit"></select></label>
<label>Raw mark<input id="calcRaw" type="number" inputmode="numeric" min="0" placeholder="e.g. {lb[iA]}"></label>
</div>
<div class="calc-out" id="calcOut" aria-live="polite">Enter a mark to see your result.</div>
<button type="button" class="calc-save" id="calcSave" hidden>Save this mark in the tracker</button>
<p class="calc-note">Doing more {code} papers? <a href="./">Log them in the free tracker</a> to keep your grades, UMS and trends in one place.</p>
</section>
<script>
(function(){{
var CODE={json.dumps(code)},D={json.dumps(D, separators=(",", ":"), ensure_ascii=False)};
var sel=document.getElementById("calcUnit"),inp=document.getElementById("calcRaw"),out=document.getElementById("calcOut"),save=document.getElementById("calcSave");
D.forEach(function(u,i){{var o=document.createElement("option");o.value=i;o.textContent=u.t;sel.appendChild(o);}});
function ums(raw,u){{var b=u.b,star=u.l==="A2"&&b.length>=6,fr=star?[.9,.8,.7,.6,.5,.4]:[.8,.7,.6,.5,.4],pts=[[0,0]],i;
for(i=b.length-1;i>=0;i--)pts.push([b[i],fr[i]*u.u]);
var iA=star?1:0,A=b[iA],B=b[iA+1],cap=u.m;if(A>B){{if(!star)cap=A+2*(A-B);else if(u.m-A>2*(A-B))cap=b[0]+(b[0]-A);}}
pts.push([Math.min(u.m,cap),u.u]);var c=[];pts.forEach(function(p){{if(c.length&&p[0]<=c[c.length-1][0]){{c[c.length-1][1]=Math.max(c[c.length-1][1],p[1]);return;}}c.push(p.slice());}});
var r=Math.max(0,Math.min(u.m,raw));for(i=1;i<c.length;i++){{if(r<=c[i][0])return Math.round(c[i-1][1]+(r-c[i-1][0])*(c[i][1]-c[i-1][1])/(c[i][0]-c[i-1][0]));}}return u.u;}}
function run(){{var u=D[sel.value],v=inp.value;inp.max=u.m;save.hidden=true;if(v===""){{out.textContent="Enter a mark out of "+u.m+".";return;}}
var raw=Number(v);if(!isFinite(raw)||raw<0||raw>u.m){{out.textContent="Enter a mark between 0 and "+u.m+".";return;}}
var L=u.b.length===6?["A*","A","B","C","D","E"]:["A","B","C","D","E"],g="U",k=L.length,i;for(i=0;i<L.length;i++)if(raw>=u.b[i]){{g=L[i];k=i;break;}}
var next=k===0?"That's the top grade for this paper.":(u.b[k-1]-raw)+" more mark"+(u.b[k-1]-raw===1?"":"s")+" would get you "+L[k-1]+".";
out.innerHTML="<b>Grade "+g+"</b> · <b>"+ums(raw,u)+"</b> / "+u.u+" UMS · "+Math.round(raw/u.m*100)+"%<br>"+next;save.hidden=raw%1!==0;}}
save.addEventListener("click",function(){{var u=D[sel.value];try{{localStorage.setItem("ialpt.pending",JSON.stringify({{unit:CODE,variant:u.v,series:u.sid,raw:Number(inp.value),t:Date.now()}}));}}catch(e){{}}location.href="./";}});
sel.addEventListener("change",run);inp.addEventListener("input",run);run();
}})();
</script>
{related}
<div class="cta"><b>Working through {code} past papers?</b><br>Log each mark in the free tracker and get your grade and exact UMS from these boundaries, plus a grid of which papers you've done.<br><a class="btn" href="./">Track your past papers</a></div>
<p style="margin-top:24px">All numbers are raw marks. For how UMS is worked out, see the <a href="faq.html">FAQ</a>.</p>
<div class="nav"><a href="ial-grade-boundaries.html">← All series and units</a></div>
<footer>Grade boundaries from Pearson Edexcel's official IAL grade boundary documents. IAL Paper Tracker is not affiliated with Pearson. · <a href="./">Tracker</a> · <a href="ial-grade-boundaries.html">All series</a> · <a href="faq.html">FAQ</a> · <a href="privacy.html">Privacy</a></footer>
</main>
</body>
</html>
'''
    open(page_name(code), "w", encoding="utf8").write(page)
    return name, subj

built = {c: build(c) for c in UNITS}

# ---- hub: a "by unit" section
hub = open("ial-grade-boundaries.html", encoding="utf8").read()
by = {}
for c, (n, s) in built.items(): by.setdefault(s, []).append((c, n))
sec = '<!-- gen:units -->\n<h2 id="units">Grade boundaries by unit</h2>\n<p>One page per unit, with that unit\'s boundaries in every series since January 2019, a chart of how the A boundary has moved, and a UMS calculator.</p>\n'
for s, lst in by.items():
    sec += f'<p class="yr">{e(s)}</p><ul class="series">' + "".join(f'<li><a href="{page_name(c)}">{e(META[c]["unit"])} · {e(META[c]["long"])} ({c})</a></li>' for c, n in lst) + "</ul>\n"
sec += "<!-- /gen:units -->\n"
if "<!-- gen:units -->" in hub: hub = re.sub(r"<!-- gen:units -->.*?<!-- /gen:units -->\n", lambda m: sec, hub, flags=re.S)
else:
    anchor = '<div class="cta"><b>Doing past papers?</b>'
    assert hub.count(anchor) == 1; hub = hub.replace(anchor, sec + anchor)
open("ial-grade-boundaries.html", "w", encoding="utf8").write(hub)

# ---- series pages: link each of these units' codes to its page
for s in series:
    t = open(s["file"], encoding="utf8").read(); n = 0
    for c in UNITS:
        a, b = f"<td>{c}</td>", f'<td><a href="{page_name(c)}">{c}</a></td>'
        n += t.count(a); t = t.replace(a, b)
    if n: open(s["file"], "w", encoding="utf8").write(t)

# ---- sitemap
sm = open("sitemap.xml", encoding="utf8").read()
sm = re.sub(r"  <url><loc>[^<]*-grade-boundaries\.html</loc>.*?</url>\n", lambda m: "" if re.search(r"/ial-(?!grade-)[a-z0-9-]+-grade-boundaries\.html", m.group(0)) else m.group(0), sm)
new = "".join(f"  <url><loc>{SITE}{page_name(c)}</loc><lastmod>{TODAY}</lastmod><changefreq>monthly</changefreq><priority>0.8</priority></url>\n" for c in UNITS)
sm = sm.replace("</urlset>", new + "</urlset>")
open("sitemap.xml", "w", encoding="utf8").write(sm)
print("built", len(built), "unit pages:", ", ".join(page_name(c) for c in UNITS))
