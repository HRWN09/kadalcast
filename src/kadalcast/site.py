"""Build the static GitHub Pages site from the latest forecast.

Usage:
    python -m kadalcast.site --forecast forecast_out --out site
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from kadalcast.config import ARTIFACTS_DIR, FIGURES_DIR, ROOT

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KadalCast: detailed Arabian Sea marine-heatwave outlook</title>
<meta name="description" content="Daily 4-week marine-heatwave forecasts for the Arabian Sea and the Karnataka coast from NOAA satellite SST and a probabilistic U-Net.">
<style>
.viz-root{color-scheme:light;--surface-1:#ffffff;--surface-2:#f7f7f5;--text-primary:#191919;--text-secondary:#666666;
--grid:#e6e6e6;--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--bar:#ec6f6b;--bar2:#7a1414;--border:#e6e6e6}
@media (prefers-color-scheme: dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--surface-1:#191919;
--surface-2:#222222;--text-primary:#efefef;--text-secondary:#9c9c9c;--grid:#333333;--s1:#338ced;--s2:#e76624;--s3:#00a888;
--s4:#d28e05;--bar:#eb6263;--bar2:#f5a3a3;--border:#333333}}
*{box-sizing:border-box}body{margin:0}
.viz-root{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--surface-1);color:var(--text-primary);line-height:1.5}
main{max-width:1100px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:19px;margin:36px 0 10px}
.sub{color:var(--text-secondary);margin:0 0 20px;font-size:15px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:18px 0}
.tile{background:var(--surface-2);border:1px solid var(--border);border-radius:10px;padding:14px 16px}
.tile .k{font-size:13px;color:var(--text-secondary)}.tile .v{font-size:26px;font-weight:650;margin-top:2px}
.card{background:var(--surface-2);border:1px solid var(--border);border-radius:10px;padding:16px;margin:12px 0}
img{max-width:100%;height:auto;border-radius:8px;background:#fff}
select{font:inherit;padding:4px 8px;border-radius:6px;border:1px solid var(--border);background:var(--surface-1);color:var(--text-primary)}
svg text{fill:var(--text-secondary);font-size:11px}.axis line,.axis path{stroke:var(--grid)}
.tt{position:fixed;pointer-events:none;background:var(--surface-1);color:var(--text-primary);border:1px solid var(--border);
border-radius:6px;padding:6px 9px;font-size:12px;box-shadow:0 2px 8px rgba(0,0,0,.12);display:none;z-index:9}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--border)}
th{color:var(--text-secondary);font-weight:600}.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--text-secondary);margin-bottom:6px}
.sw{display:inline-block;width:12px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle}
footer{color:var(--text-secondary);font-size:13px;margin-top:40px}a{color:var(--s1)}
</style>
</head>
<body class="viz-root">
<main>
<p style="margin:0 0 8px"><a href="./">← Main site</a> · <a href="lite/">Low-data phone version (works offline)</a></p>
<h1>🌊 KadalCast</h1>
<p class="sub">Marine-heatwave early warning for the Arabian Sea and the Karnataka coast. Forecast issued <b id="issued"></b>
from NOAA OISST v2.1 satellite sea-surface temperature; updated automatically every day.</p>
<div class="tiles" id="tiles"></div>

<h2>4-week outlook</h2>
<div class="card"><img src="outlook.png" alt="Maps of the probability of marine-heatwave conditions at 7, 14, 21 and 28 days ahead"></div>

<h2>Regional outlook: chance of marine-heatwave conditions</h2>
<div class="card"><div class="legend" id="reg-legend"></div><svg id="reg-chart" width="100%" height="300" role="img" aria-label="Regional mean probability of marine-heatwave conditions by lead time"></svg></div>

<h2>Site forecast</h2>
<div class="card"><label>Site <select id="site"></select></label>
<div class="legend" style="margin-top:10px"><span><span class="sw" style="background:var(--bar)"></span>P(MHW conditions)</span><span><span class="sw" style="background:var(--bar2)"></span>P(Strong or worse)</span></div>
<svg id="site-chart" width="100%" height="260" role="img" aria-label="Daily probability of marine-heatwave conditions at the selected site"></svg>
<table id="site-table"></table></div>

<h2>Today</h2>
<div class="card"><img src="now.png" alt="Observed SST anomaly and marine-heatwave category today"></div>

<h2>Context: 45 years of satellite data</h2>
<div class="card"><img src="mhw_days_per_year.png" alt="Marine-heatwave days per year, 1982 to present"></div>
<div class="card"><img src="skill_vs_lead.png" alt="Forecast skill versus lead time on the 2019 to 2026 test period"></div>

<footer>Data: NOAA OISST v2.1 (AWS Open Data). Marine-heatwave definition: Hobday et al. (2016, 2018), fixed 1983–2012 baseline.
Model: probabilistic U-Net trained 1982–2014, validated 2015–2018, tested 2019–2026. Research and educational use; not an official warning service.</footer>
</main>
<div class="tt" id="tt"></div>
<script>
const META = __META__;
const $ = s => document.querySelector(s);
const tt = $('#tt');
function tip(e, html){tt.innerHTML=html;tt.style.display='block';tt.style.left=(e.clientX+14)+'px';tt.style.top=(e.clientY+14)+'px'}
function hide(){tt.style.display='none'}
const pct = v => Math.round(v*100)+'%';
$('#issued').textContent = META.issued;
const k = META.regions.karnataka_coast, a = META.regions.arabian_sea;
const tiles = [["Karnataka shelf in a marine heatwave today", pct(k.now_fraction_in_mhw)],
 ["Karnataka shelf: P(MHW) in 14 days", pct(k.mean_prob_mhw[13])],
 ["Arabian Sea area likely in MHW at day 28", pct(a.area_frac_prob_gt_50[27])],
 ["Niño-3.4 / IOD anomaly (vs 1983–2012)", (META.climate_indices_now.nino34_anom>=0?'+':'')+META.climate_indices_now.nino34_anom.toFixed(2)+' / '+(META.climate_indices_now.dmi>=0?'+':'')+META.climate_indices_now.dmi.toFixed(2)+' °C']];
$('#tiles').innerHTML = tiles.map(t=>`<div class="tile"><div class="k">${t[0]}</div><div class="v">${t[1]}</div></div>`).join('');

const NS='http://www.w3.org/2000/svg';
function el(tag, attrs, parent){const e=document.createElementNS(NS,tag);for(const k in attrs)e.setAttribute(k,attrs[k]);parent&&parent.appendChild(e);return e}
function frame(svg, ymax){
  svg.innerHTML=''; const W=svg.clientWidth||800, H=+svg.getAttribute('height'), m={l:44,r:150,t:10,b:30};
  const x=i=>m.l+(i-1)/(27)*(W-m.l-m.r), y=v=>H-m.b-(v/ymax)*(H-m.t-m.b);
  for(let v=0; v<=ymax+1e-9; v+=ymax/4){el('line',{x1:m.l,x2:W-m.r,y1:y(v),y2:y(v),stroke:'var(--grid)'},svg);
    el('text',{x:m.l-6,y:y(v)+4,'text-anchor':'end'},svg).textContent=pct(v)}
  [1,7,14,21,28].forEach(L=>{el('text',{x:x(L),y:H-m.b+16,'text-anchor':'middle'},svg).textContent='day '+L});
  return {W,H,m,x,y};
}
const REG = [["karnataka_coast","Karnataka shelf","var(--s1)"],["kerala_coast","Kerala coast","var(--s2)"],
             ["lakshadweep","Lakshadweep","var(--s3)"],["north_arabian_sea","North Arabian Sea","var(--s4)"]];
function regChart(){
  const svg=$('#reg-chart'); const f=frame(svg,1);
  $('#reg-legend').innerHTML=REG.map(r=>`<span><span class="sw" style="background:${r[2]}"></span>${r[1]}</span>`).join('');
  const ends=[];
  REG.forEach(([key,label,col])=>{const v=META.regions[key].mean_prob_mhw;
    el('path',{d:v.map((p,i)=>(i?'L':'M')+f.x(i+1)+','+f.y(p)).join(''),fill:'none',stroke:col,'stroke-width':2},svg);
    el('circle',{cx:f.x(28),cy:f.y(v[27]),r:4,fill:col,stroke:'var(--surface-2)','stroke-width':2},svg);
    ends.push({label,y:f.y(v[27])})});
  ends.sort((a,b)=>a.y-b.y); for(let i=1;i<ends.length;i++) if(ends[i].y-ends[i-1].y<14) ends[i].y=ends[i-1].y+14;
  ends.forEach(e=>{el('text',{x:f.x(28)+10,y:e.y+4,style:'fill:var(--text-primary)'},svg).textContent=e.label});
  const cross=el('line',{y1:f.m.t,y2:f.H-f.m.b,stroke:'var(--text-secondary)','stroke-dasharray':'3 3',visibility:'hidden'},svg);
  const hit=el('rect',{x:f.m.l,y:f.m.t,width:f.W-f.m.l-f.m.r,height:f.H-f.m.t-f.m.b,fill:'transparent'},svg);
  hit.addEventListener('mousemove',e=>{const r=svg.getBoundingClientRect();const L=Math.min(28,Math.max(1,Math.round(1+(e.clientX-r.left-f.m.l)/(f.W-f.m.l-f.m.r)*27)));
    cross.setAttribute('x1',f.x(L));cross.setAttribute('x2',f.x(L));cross.setAttribute('visibility','visible');
    tip(e,`<b>Day ${L}</b> (${META.target_dates[L-1]})<br>`+REG.map(r=>`<span class="sw" style="background:${r[2]}"></span>${r[1]}: ${pct(META.regions[r[0]].mean_prob_mhw[L-1])}`).join('<br>'))});
  hit.addEventListener('mouseleave',()=>{hide();cross.setAttribute('visibility','hidden')});
}
function siteChart(name){
  const s=META.sites[name], svg=$('#site-chart'); const f=frame(svg,1); const bw=Math.max(3,(f.W-f.m.l-f.m.r)/28-3);
  s.prob_mhw.forEach((p,i)=>{const L=i+1, x0=f.x(L)-bw/2;
    el('rect',{x:x0,y:f.y(p),width:bw,height:Math.max(0,f.y(0)-f.y(p)),rx:2,fill:'var(--bar)'},svg);
    el('rect',{x:x0,y:f.y(s.prob_strong[i]),width:bw,height:Math.max(0,f.y(0)-f.y(s.prob_strong[i])),rx:2,fill:'var(--bar2)'},svg);
    const h=el('rect',{x:x0-2,y:f.m.t,width:bw+4,height:f.H-f.m.t-f.m.b,fill:'transparent'},svg);
    h.addEventListener('mousemove',e=>tip(e,`<b>Day ${L}</b> (${META.target_dates[i]})<br>P(MHW) ${pct(p)} · P(Strong+) ${pct(s.prob_strong[i])}<br>Forecast SST ${s.expected_sst[i].toFixed(2)} °C (80%: ${s.sst_p10[i].toFixed(1)}–${s.sst_p90[i].toFixed(1)})<br>Threshold ${s.threshold_sst[i].toFixed(2)} °C`));
    h.addEventListener('mouseleave',hide)});
  $('#site-table').innerHTML=`<tr><th>Now</th><th>SST today</th><th>Threshold today</th>${[7,14,21,28].map(L=>`<th>P(MHW) day ${L}</th>`).join('')}</tr>
   <tr><td>${s.now_category}</td><td>${s.now_sst.toFixed(2)} °C</td><td>${s.now_threshold_sst.toFixed(2)} °C</td>${[7,14,21,28].map(L=>`<td>${pct(s.prob_mhw[L-1])}</td>`).join('')}</tr>`;
}
const sel=$('#site'); Object.keys(META.sites).forEach(id=>{const o=document.createElement('option');o.value=id;o.textContent=META.sites[id].name+' ('+META.sites[id].state+')';if(id==='malpe')o.selected=true;sel.appendChild(o)});
sel.addEventListener('change',()=>siteChart(sel.value));
function draw(){regChart();siteChart(sel.value)} draw(); window.addEventListener('resize',draw);
</script>
</body>
</html>
"""


WEB_DIR = Path(__file__).resolve().parent / "web"
KARNATAKA_ORDER = ("Karnataka",)


def data_json(meta: dict) -> dict:
    """Compact payload for the Lite app (~10 KB): integers for percentages, short keys."""
    pct = lambda a: [int(round(100 * v)) for v in a]  # noqa: E731
    sites = []
    for sid, x in meta["sites"].items():
        sites.append({"id": sid, "n": x["name"], "k": x["name_kn"], "st": x["state"], "sst": x["now_sst"],
                      "a": x["now_ssta"], "thr": x["now_threshold_sst"], "lvl": x.get("now_level", "none"),
                      "p": pct(x["prob_mhw"]), "pa": pct(x.get("prob_alert", [0] * 28))})
    return {"v": 1, "issued": meta["issued"], "gen": meta.get("generated_utc"), "status": meta.get("status"),
            "sites": sites, "b": meta.get("bulletins", {}),
            "r": {k: {"now": v["now_fraction_in_mhw"], "p": pct(v["mean_prob_mhw"])} for k, v in meta["regions"].items()}}


def prerender(meta: dict) -> str:
    """Server-rendered table so the page is useful before (or without) JavaScript, e.g. on proxy browsers."""
    from kadalcast.bulletin import week_probs

    levels = {"none": "Normal / ಸಾಮಾನ್ಯ", "watch": "Watch / ನಿಗಾ", "alert": "Alert / ಎಚ್ಚರ", "warning": "Warning / ಎಚ್ಚರಿಕೆ"}
    rows = []
    for x in meta["sites"].values():
        if x["state"] not in KARNATAKA_ORDER:
            continue
        w = week_probs(x["prob_mhw"])
        rows.append(f"<tr><td>{x['name']}<br><small>{x['name_kn']}</small></td><td>{levels[x.get('now_level', 'none')]}</td>"
                    + "".join(f"<td>{round(100 * v)}%</td>" for v in w) + "</tr>")
    return (f'<section class="card"><h2>Karnataka coast · ಕರ್ನಾಟಕ ಕರಾವಳಿ</h2>'
            f'<p class="k">Satellite data up to {meta["issued"]} · chance of heatwave conditions by week</p>'
            '<table class="pre"><tr><th>Harbour</th><th>Now</th><th>W1</th><th>W2</th><th>W3</th><th>W4</th></tr>'
            + "".join(rows) + '</table></section>'
            '<p class="foot">Loading the full app… <a href="details.html">Detailed maps</a></p>')


def run_workbox(out_dir: Path) -> str:
    """Generate the service worker with Workbox if Node is available; otherwise write a minimal fallback SW."""
    import hashlib
    import os
    import subprocess

    cfg = WEB_DIR / "workbox-config.cjs"
    npx = shutil.which("npx")  # full path; on Windows this resolves to npx.cmd
    if npx and (ROOT / "node_modules" / "workbox-cli").exists():
        env = {**os.environ, "KC_SITE_DIR": str(out_dir)}
        try:
            r = subprocess.run([npx, "--no-install", "workbox", "generateSW", str(cfg)], cwd=ROOT, env=env,
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode == 0 and (out_dir / "sw.js").exists():
                return "workbox"
        except OSError:
            pass  # fall back to the hand-written service worker below
    rev = hashlib.sha1(b"".join((out_dir / f).read_bytes() for f in ("index.html", "lite/index.html", "lite/app.js"))).hexdigest()[:10]
    (out_dir / "sw.js").write_text((WEB_DIR / "sw-fallback.js").read_text(encoding="utf-8").replace("__REV__", rev), encoding="utf-8")
    return "fallback"


SHOWCASE_DIST = ROOT / "showcase" / "dist"

FALLBACK_INDEX = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>KadalCast heatwave forecast</title>
<meta http-equiv="refresh" content="0; url=lite/"></head>
<body style="background:#05262b;color:#e9f4f1;font:16px system-ui,sans-serif;padding:24px">
<p><a style="color:#ff9a80" href="lite/">Open the KadalCast forecast</a></p></body></html>
"""


def _phone_shot(out_dir: Path) -> None:
    src = ROOT / "docs" / "screenshots" / "phone_en.png"
    if not src.exists():
        return
    from PIL import Image

    im = Image.open(src).convert("RGB")
    im = im.resize((480, int(im.height * 480 / im.width)))
    im.crop((0, 0, 480, min(im.height, 1014))).save(out_dir / "data" / "phone.webp", "WEBP", quality=78, method=6)


def build(forecast_dir: Path, out_dir: Path) -> Path:
    """Write the whole static site.

    /             WebGL showcase (React + Vite build), which routes low-end devices to /lite/ before loading
    /lite/        offline-first 10 KB phone app (Kannada/English), pre-rendered so it works without JavaScript
    /details.html classic analyst page
    /data/        showcase data (JSON + PNG texture atlases)
    /sw.js        one service worker for the whole site (precaches only the Lite shell)
    """
    from kadalcast.showcase_data import export

    out_dir.mkdir(parents=True, exist_ok=True)
    meta = json.loads((forecast_dir / "latest.json").read_text(encoding="utf-8"))
    # 1) classic analyst page + its images
    html = TEMPLATE.replace("__META__", json.dumps({k: v for k, v in meta.items() if k != "bulletins"},
                                                    ensure_ascii=False))
    (out_dir / "details.html").write_text(html, encoding="utf-8")
    for f in ("outlook.png", "now.png", "latest.json"):
        if (forecast_dir / f).exists():
            shutil.copy(forecast_dir / f, out_dir / f)
    for f in ("mhw_days_per_year.png", "skill_vs_lead.png"):
        if (FIGURES_DIR / f).exists():
            shutil.copy(FIGURES_DIR / f, out_dir / f)
    if (ARTIFACTS_DIR / "metrics.json").exists():
        shutil.copy(ARTIFACTS_DIR / "metrics.json", out_dir / "metrics.json")
    # 2) offline-first Lite app
    lite = out_dir / "lite"
    lite.mkdir(exist_ok=True)
    (lite / "index.html").write_text((WEB_DIR / "index.html").read_text(encoding="utf-8").replace("__PRERENDER__", prerender(meta)), encoding="utf-8")
    shutil.copy(WEB_DIR / "app.js", lite / "app.js")
    shutil.copy(WEB_DIR / "manifest.webmanifest", lite / "manifest.webmanifest")
    (lite / "icons").mkdir(exist_ok=True)
    for f in (WEB_DIR / "icons").glob("*.png"):
        shutil.copy(f, lite / "icons" / f.name)
    (lite / "data.json").write_text(json.dumps(data_json(meta), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (lite / "bulletin.txt").write_text("\n\n".join(f"{v['en']}\n{v['kn']}" for v in meta.get("bulletins", {}).values()), encoding="utf-8")
    # 3) showcase data + build
    export(forecast_dir, out_dir)
    _phone_shot(out_dir)
    if (SHOWCASE_DIST / "index.html").exists():
        for item in SHOWCASE_DIST.iterdir():
            dest = out_dir / item.name
            if item.is_dir():
                shutil.copytree(item, dest, dirs_exist_ok=True)
            else:
                shutil.copy(item, dest)
        print("showcase: copied from showcase/dist")
    else:
        (out_dir / "index.html").write_text(FALLBACK_INDEX, encoding="utf-8")
        print("showcase: not built (run `npm ci && npm run build` in showcase/); root redirects to lite/")
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    kind = run_workbox(out_dir)
    print(f"service worker: {kind}")
    return out_dir / "index.html"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--forecast", default=str(ROOT / "forecast_out"))
    ap.add_argument("--out", default=str(ROOT / "site"))
    a = ap.parse_args()
    print(build(Path(a.forecast), Path(a.out)))


if __name__ == "__main__":
    main()
