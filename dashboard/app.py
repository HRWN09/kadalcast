"""KadalCast dashboard.  Run:  streamlit run dashboard/app.py"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
FC = ROOT / "forecast_out"
FIG = ROOT / "docs" / "figures"

BLUE, ORANGE, AQUA, YELLOW, NEUTRAL, TEXT2 = "#257de0", "#f47230", "#00b894", "#f2a600", "#9c9c9c", "#666666"
MODEL_COLORS = {"unet": BLUE, "gbm": ORANGE, "damped_persistence": AQUA, "persistence": YELLOW, "climatology": NEUTRAL}
MODEL_NAMES = {"unet": "KadalCast U-Net", "gbm": "LightGBM", "damped_persistence": "Damped persistence",
               "persistence": "Persistence", "climatology": "Climatology"}
REDS = [[0, "#fdf0ef"], [0.25, "#f6b8b4"], [0.5, "#ec6f6b"], [0.75, "#c92a2a"], [1, "#7a1414"]]

st.set_page_config(page_title="KadalCast: Arabian Sea marine-heatwave outlook", page_icon="🌊", layout="wide")


@st.cache_data
def load_json(p: str):
    return json.loads(Path(p).read_text(encoding="utf-8")) if Path(p).exists() else None


@st.cache_data
def load_grids(p: str, mtime: float):
    with np.load(p) as z:
        return {k: z[k] for k in z.files}


def layout(fig, h=380, **kw):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="white", paper_bgcolor="white",
                      font=dict(size=12), hovermode="x unified", **kw)
    fig.update_xaxes(showgrid=False, linecolor="#e6e6e6")
    fig.update_yaxes(gridcolor="#e6e6e6", zeroline=False)
    return fig


st.title("🌊 KadalCast")
st.caption("Marine-heatwave early warning for the Arabian Sea and the Karnataka coast: NOAA OISST v2.1 satellite "
           "SST, Hobday et al. (2016) definition, probabilistic U-Net forecasts 1–28 days ahead.")

meta = load_json(str(FC / "latest.json"))
tab_live, tab_site, tab_hist, tab_skill, tab_about = st.tabs(
    ["Live outlook", "Site explorer", "45-year history", "Model skill", "About"])

# ---------------------------------------------------------------- live
with tab_live:
    if meta is None:
        st.warning("No forecast yet. Run `python -m kadalcast.forecast` (fetches the latest NOAA data) and reload.")
    else:
        g = load_grids(str(FC / "latest_grids.npz"), (FC / "latest_grids.npz").stat().st_mtime)
        k = meta["regions"]["karnataka_coast"]
        a = meta["regions"]["arabian_sea"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Forecast issued", meta["issued"])
        c2.metric("Karnataka shelf in MHW today", f"{k['now_fraction_in_mhw']*100:.0f}%",
                  help="Share of Karnataka shelf ocean cells currently inside a Hobday marine heatwave")
        c3.metric("Karnataka shelf: P(MHW) in 14 days", f"{k['mean_prob_mhw'][13]*100:.0f}%")
        c4.metric("Arabian Sea area likely in MHW at day 28", f"{a['area_frac_prob_gt_50'][27]*100:.0f}%",
                  help="Share of the domain with P(MHW conditions) > 50% at day 28")
        lead = st.slider("Forecast lead (days)", 1, 28, 14)
        field = st.radio("Field", ["P(MHW conditions)", "P(Strong or worse)", "Expected SST anomaly (°C)"],
                         horizontal=True)
        kk = lead - 1
        if field.startswith("P(MHW"):
            z, cs, zr = g["p_mhw"][kk].astype(float), REDS, (0, 1)
        elif field.startswith("P(Strong"):
            z, cs, zr = g["p_strong"][kk].astype(float), REDS, (0, 1)
        else:
            z, cs, zr = g["mu"][kk].astype(float), "RdBu_r", (-3, 3)
        z[g["land"].astype(bool)] = np.nan
        fig = go.Figure(go.Heatmap(z=z, x=g["lons"], y=g["lats"], colorscale=cs, zmin=zr[0], zmax=zr[1],
                                   hovertemplate="%{y:.2f}°N %{x:.2f}°E<br>%{z:.2f}<extra></extra>"))
        land = g["land"].astype(float)
        fig.add_trace(go.Contour(z=land, x=g["lons"], y=g["lats"], showscale=False, contours=dict(start=0.5, end=0.5),
                                 line=dict(color="#8c887f", width=1), hoverinfo="skip",
                                 colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(217,214,207,1)"]], contours_coloring="fill"))
        for s in meta["sites"].values():
            name = s["name"]
            fig.add_trace(go.Scatter(x=[s["lon"]], y=[s["lat"]], mode="markers", name=name, showlegend=False,
                                     marker=dict(size=9, color=ORANGE, line=dict(color="white", width=1.5)),
                                     hovertemplate=f"{name}<br>P(MHW) day {lead}: {s['prob_mhw'][kk]:.0%}<extra></extra>"))
        layout(fig, h=620, title=f"{field}, valid {meta['target_dates'][kk]}")
        fig.update_layout(hovermode="closest")
        fig.update_yaxes(scaleanchor="x", title="Latitude")
        fig.update_xaxes(title="Longitude")
        st.plotly_chart(fig, width="stretch")
        rows = [{"Site": s["name"], "State": s["state"], "Now": s["now_category"], "SST now (°C)": s["now_sst"],
                 **{f"P(MHW) d{L}": f"{s['prob_mhw'][L-1]:.0%}" for L in (7, 14, 21, 28)}}
                for s in meta["sites"].values()]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption(f"Niño-3.4 anomaly (vs fixed 1983–2012 baseline) {meta['climate_indices_now']['nino34_anom']:+.2f} °C · "
                   f"IOD (DMI) {meta['climate_indices_now']['dmi']:+.2f} °C · data window "
                   f"{meta['data_window'][0]} → {meta['data_window'][1]}")

# ---------------------------------------------------------------- site
with tab_site:
    if meta is not None:
        ids = list(meta["sites"])
        sid = st.selectbox("Site", ids, index=ids.index("malpe") if "malpe" in ids else 0,
                           format_func=lambda k: f"{meta['sites'][k]['name']} ({meta['sites'][k]['state']})")
        s = meta["sites"][sid]
        name = s["name"]
        dates = pd.to_datetime(meta["target_dates"])
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=dates, y=s["sst_p90"], line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=dates, y=s["sst_p10"], fill="tonexty", fillcolor="rgba(37,125,224,0.18)",
                                 line=dict(width=0), name="80% range"))
        fig.add_trace(go.Scatter(x=dates, y=s["expected_sst"], name="Forecast SST", line=dict(color=BLUE, width=2)))
        fig.add_trace(go.Scatter(x=dates, y=s["threshold_sst"], name="MHW threshold",
                                 line=dict(color=ORANGE, width=2, dash="dash")))
        fig.add_trace(go.Scatter(x=dates, y=s["climatology_sst"], name="Climatology", line=dict(color=NEUTRAL, width=2)))
        layout(fig, title=f"{name}: 28-day SST outlook (°C)", legend=dict(orientation="h", y=-0.15))
        st.plotly_chart(fig, width="stretch")
        fig2 = go.Figure(go.Bar(x=dates, y=s["prob_mhw"], marker_color="#ec6f6b", name="P(MHW)",
                                hovertemplate="%{x|%d %b}: %{y:.0%}<extra></extra>"))
        fig2.add_trace(go.Bar(x=dates, y=s["prob_strong"], marker_color="#7a1414", name="P(Strong+)",
                              hovertemplate="%{x|%d %b}: %{y:.0%}<extra></extra>"))
        layout(fig2, h=300, title="Probability of marine-heatwave conditions", barmode="overlay",
               legend=dict(orientation="h", y=-0.2))
        fig2.update_yaxes(range=[0, 1], tickformat=".0%")
        st.plotly_chart(fig2, width="stretch")
        st.write(f"Nearest ocean cell {s['lat']:.2f}°N {s['lon']:.2f}°E · today {s['now_sst']} °C "
                 f"(threshold {s['now_threshold_sst']} °C) · status **{s['now_category']}**")

# ---------------------------------------------------------------- history
with tab_hist:
    summ = load_json(str(ART / "analysis_summary.json"))
    if summ:
        c1, c2, c3 = st.columns(3)
        c1.metric("Karnataka shelf MHW days/yr, 1982–1991", summ["karnataka_coast_mean_days_1982_1991"])
        c2.metric("Karnataka shelf MHW days/yr, 2017–2026", summ["karnataka_coast_mean_days_2017_2026"])
        c3.metric("Trend (days/yr per decade)", f"+{summ['karnataka_coast_trend_days_per_decade']}")
        fig = go.Figure()
        for rn, col, label in [("arabian_sea", BLUE, "Arabian Sea"), ("karnataka_coast", ORANGE, "Karnataka shelf")]:
            d = summ["annual_mhw_days"][rn]
            fig.add_trace(go.Scatter(x=list(map(int, d)), y=list(d.values()), name=label, line=dict(color=col, width=2)))
        layout(fig, title="Marine-heatwave days per year", legend=dict(orientation="h", y=-0.15))
        st.plotly_chart(fig, width="stretch")
    region = st.selectbox("Event catalogue", ["karnataka_coast", "kerala_coast", "lakshadweep", "north_arabian_sea",
                                              "arabian_sea"])
    p = ART / "events" / f"{region}_events.csv"
    if p.exists():
        ev = pd.read_csv(p).sort_values("cumulative_intensity_cdays", ascending=False)
        st.dataframe(ev, hide_index=True, width="stretch", height=320)
    for f in ("karnataka_mhw_calendar.png", "mhw_trend_maps.png"):
        if (FIG / f).exists():
            st.image(str(FIG / f), width="stretch")

# ---------------------------------------------------------------- skill
with tab_skill:
    m = load_json(str(ART / "metrics.json"))
    if m is None:
        st.info("Run `python -m kadalcast.evaluate` to compute test-set skill.")
    else:
        region = st.radio("Region", ["arabian_sea", "karnataka_coast", "kerala_coast", "lakshadweep"], horizontal=True)
        st.caption(f"Held-out test period {m['test_period'][0]} → {m['test_period'][1]} · {m['n_issues']} daily forecasts")
        cols = st.columns(2)
        for col, metric, title in [(cols[0], "rmse", "RMSE of SST anomaly (°C), lower is better"),
                                   (cols[1], "bss_vs_climatology", "Brier skill score vs climatology, higher is better")]:
            fig = go.Figure()
            for mk, regs in m["models"].items():
                if mk not in MODEL_NAMES:  # ablation variants are in metrics.json but not plotted here
                    continue
                vals = regs[region].get(metric)
                if vals is None or (metric.startswith("bss") and mk == "climatology"):
                    continue
                leads = m["gbm_leads"] if mk == "gbm" else m["leads"]
                fig.add_trace(go.Scatter(x=leads, y=vals, name=MODEL_NAMES[mk], mode="lines+markers" if mk == "gbm" else "lines",
                                         line=dict(color=MODEL_COLORS[mk], width=2)))
            layout(fig, h=360, title=title, legend=dict(orientation="h", y=-0.2))
            fig.update_xaxes(title="Lead (days)")
            col.plotly_chart(fig, width="stretch")
        st.subheader("Weakness audit")
        diag = load_json(str(ART / "diagnostics.json"))
        if diag:
            o = diag["onsets_karnataka"]["unet_cal_L7"]
            c1, c2, c3 = st.columns(3)
            c1.metric("Recalibration (Karnataka Brier)", f"{diag['calibration']['karnataka_coast']['mean_brier_change_pct']:+.1f}%")
            c2.metric("Onsets caught 7 days ahead (P ≥ 0.3)", f"{o['p30']['onset_hit_rate']:.0%}")
            c3.metric("Ocean cells with positive day-14 skill", f"{diag['bss_map_lead14_summary']['share_ocean_cells_positive']:.0%}")
        for f in ("skill_vs_lead.png", "reliability.png", "diag_skill_by_year.png", "diag_skill_by_month.png",
                  "diag_onsets.png", "diag_bss_map.png", "diag_importance.png", "karnataka_test_forecasts.png",
                  "case_study.png"):
            if (FIG / f).exists():
                st.image(str(FIG / f), width="stretch")

with tab_about:
    st.markdown((ROOT / "docs" / "MODEL_CARD.md").read_text(encoding="utf-8") if (ROOT / "docs" / "MODEL_CARD.md").exists() else "")
