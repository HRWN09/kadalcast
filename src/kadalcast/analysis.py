"""Climate analysis of Arabian Sea marine heatwaves, 1982-2026 (figures + tables + summary JSON).

Usage:
    python -m kadalcast.analysis
"""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
import xarray as xr

from kadalcast.config import ARTIFACTS_DIR, FIGURES_DIR, REGIONS, SITES, SPLITS
from kadalcast.data.build import CUBE_PATH, load_climatology
from kadalcast.mhw.climatology import compute_climatology, doy366
from kadalcast.mhw.detect import detect_events
from kadalcast.viz import CATEGORY_CMAP, DIVERGING, TEXT, TEXT2, C, end_label, map_axes, plt, style

EVENTS_DIR = ARTIFACTS_DIR / "events"


def region_mask(lats, lons, ocean, name):
    la0, la1, lo0, lo1 = REGIONS[name]
    m = (lats[:, None] >= la0) & (lats[:, None] <= la1) & (lons[None] >= lo0) & (lons[None] <= lo1)
    return m & ocean


def regional_series(name, ds, ocean):
    m = region_mask(ds.lat.values, ds.lon.values, ocean, name)
    return ds.sst.values[:, m].mean(axis=1)


def regional_curves(series, dates):
    clim, thr = compute_climatology(series[:, None], dates, SPLITS.clim_start, SPLITS.clim_end)
    return clim[:, 0], thr[:, 0]


def linear_trend_per_decade(years, values):
    a, b = np.polyfit(years, values, 1)
    return a * 10, b


def main() -> None:
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    style()
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    EVENTS_DIR.mkdir(parents=True, exist_ok=True)
    clim = load_climatology()
    land, lats, lons = clim["land"], clim["lats"], clim["lons"]
    ocean = ~land
    ds = xr.open_dataset(CUBE_PATH)
    dates = pd.DatetimeIndex(ds.time.values)
    mhw = ds.mhw.values
    last_day = dates[-1]
    summary: dict = {"data_end": str(last_day.date()), "data_start": str(dates[0].date()), "n_days": len(dates)}

    # ---------------- annual MHW days per cell ----------------
    years = np.arange(dates[0].year, last_day.year + 1)
    mhw_days = np.zeros((len(years),) + land.shape, np.float32)
    for k, y in enumerate(years):
        sel = dates.year == y
        frac = (mhw[sel] > 0).mean(0)
        mhw_days[k] = frac * 365.0  # partial final year scaled to a 365-day equivalent
    mhw_days[:, land] = np.nan

    # Trend map (days per decade), full record
    yy = years - years.mean()
    flat = mhw_days.reshape(len(years), -1)
    slope = (yy[:, None] * (flat - np.nanmean(flat, 0))).sum(0) / (yy**2).sum() * 10
    slope = slope.reshape(land.shape)

    region_names = {"arabian_sea": "Arabian Sea (whole domain)", "karnataka_coast": "Karnataka coastal shelf"}
    annual = {}
    for rn in region_names:
        m = region_mask(lats, lons, ocean, rn)
        annual[rn] = np.nanmean(mhw_days[:, m], axis=1)
    summary["annual_mhw_days"] = {rn: dict(zip(map(int, years), np.round(v, 1).tolist())) for rn, v in annual.items()}
    for rn, v in annual.items():
        tr, _ = linear_trend_per_decade(years, v)
        early = float(np.mean(v[(years >= 1982) & (years <= 1991)]))
        late = float(np.mean(v[(years >= 2017) & (years <= 2026)]))
        summary[f"{rn}_trend_days_per_decade"] = round(float(tr), 1)
        summary[f"{rn}_mean_days_1982_1991"] = round(early, 1)
        summary[f"{rn}_mean_days_2017_2026"] = round(late, 1)

    # Figure: annual MHW days, two regions, direct labels
    fig, ax = plt.subplots(figsize=(9, 4))
    for rn, color in [("arabian_sea", C["blue"]), ("karnataka_coast", C["orange"])]:
        v = annual[rn]
        ax.plot(years, v, color=color, lw=2)
        tr, b = linear_trend_per_decade(years, v)
        ax.plot(years, b + tr / 10 * years, color=color, lw=1, ls="--", alpha=0.8)
        end_label(ax, years[-1], v[-1], f"{region_names[rn]}  (+{tr:.0f} d/decade)", color)
    ax.set_xlim(years[0] - 0.5, years[-1] + 13)
    ax.set_xticks(np.arange(1985, years[-1] + 1, 5))
    ax.set_ylabel("Marine-heatwave days per year")
    ax.set_title("Marine heatwaves in the Arabian Sea have become far more common")
    ax.text(0, -0.16, f"NOAA OISST v2.1, Hobday et al. (2016) definition, fixed 1983–2012 baseline. "
            f"{last_day.year} through {last_day:%d %b}, scaled to a full year. Dashed: linear trend.",
            transform=ax.transAxes, color=TEXT2, fontsize=8)
    fig.savefig(FIGURES_DIR / "mhw_days_per_year.png")
    plt.close(fig)

    # Figure: trend map + recent-decade mean
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2))
    recent = np.nanmean(mhw_days[years >= 2017], axis=0)
    from kadalcast.viz import SEQ_RED

    im0 = axes[0].pcolormesh(lons, lats, recent, cmap=SEQ_RED, vmin=0, vmax=np.nanpercentile(recent, 99), shading="auto")
    map_axes(axes[0], lons, lats, land)
    axes[0].set_title("Mean MHW days per year, 2017–2026")
    fig.colorbar(im0, ax=axes[0], shrink=0.8, label="days / year")
    vmax = np.nanpercentile(np.abs(slope), 99)
    im1 = axes[1].pcolormesh(lons, lats, slope, cmap=DIVERGING, vmin=-vmax, vmax=vmax, shading="auto")
    map_axes(axes[1], lons, lats, land)
    axes[1].set_title("Trend in MHW days, 1982–2026")
    fig.colorbar(im1, ax=axes[1], shrink=0.8, label="days / year per decade")
    for ax in axes:
        la0, la1, lo0, lo1 = REGIONS["karnataka_coast"]
        ax.add_patch(plt.Rectangle((lo0, la0), lo1 - lo0, la1 - la0, fill=False, ec=TEXT, lw=1.2, zorder=6))
        ax.annotate("Karnataka shelf", (lo0, la1), xytext=(-4, 4), textcoords="offset points", ha="right",
                    fontsize=8, color=TEXT, zorder=7)
    fig.savefig(FIGURES_DIR / "mhw_trend_maps.png")
    plt.close(fig)

    # Figure: domain + sites map with mean SST
    fig, ax = plt.subplots(figsize=(6.5, 6))
    mean_sst = np.nanmean(ds.sst.values[-3650:], axis=0)
    from kadalcast.viz import LinearSegmentedColormap

    seq = LinearSegmentedColormap.from_list("b", ["#cce3fd", "#6aabf1", "#2370cd", "#0e3d7e"])
    im = ax.pcolormesh(lons, lats, np.where(ocean, mean_sst, np.nan), cmap=seq, shading="auto")
    map_axes(ax, lons, lats, land)
    fig.colorbar(im, ax=ax, shrink=0.75, label="Mean SST 2017–2026 (°C)")
    for rn, (la0, la1, lo0, lo1) in REGIONS.items():
        if rn == "arabian_sea":
            continue
        ax.add_patch(plt.Rectangle((lo0, la0), lo1 - lo0, la1 - la0, fill=False, ec=TEXT, lw=1.0, ls="--", zorder=6))
        ax.annotate(rn.replace("_", " ").title(), (lo0, la1), xytext=(2, 3), textcoords="offset points",
                    fontsize=7.5, color=TEXT, zorder=7)
    for la, lo in SITES.values():
        ax.plot(lo, la, "o", ms=6, color=C["orange"], mec="white", mew=1.2, zorder=8)
    ax.set_title("KadalCast domain: 0–28°N, 50–78°E at 0.25°")
    fig.savefig(FIGURES_DIR / "domain_map.png")
    plt.close(fig)

    # ---------------- regional event catalogues ----------------
    for rn in ["karnataka_coast", "kerala_coast", "arabian_sea", "lakshadweep", "north_arabian_sea"]:
        s = regional_series(rn, ds, ocean)
        c, t = regional_curves(s, dates)
        ev = detect_events(s, dates, c, t)
        ev.to_csv(EVENTS_DIR / f"{rn}_events.csv", index=False)
        np.savez_compressed(EVENTS_DIR / f"{rn}_series.npz", dates=dates.values.astype("datetime64[D]"),
                            sst=s.astype(np.float32), clim=c, thresh=t)
        if rn == "karnataka_coast":
            top = ev.sort_values("cumulative_intensity_cdays", ascending=False).head(10)
            summary["karnataka_top_events"] = top.to_dict(orient="records")
            summary["karnataka_n_events"] = len(ev)
            ev_years = pd.to_datetime(ev.start).dt.year
            summary["karnataka_events_1982_2003"] = int((ev_years <= 2003).sum())
            summary["karnataka_events_2004_2026"] = int((ev_years >= 2004).sum())

            # Hobday-style plot of the latest two years for the Karnataka shelf
            sel = dates >= pd.Timestamp(last_day.year - 1, 1, 1)
            dd = dates[sel]
            di = doy366(dd) - 1
            fig, ax = plt.subplots(figsize=(10, 4))
            above = s[sel] > t[di]
            ax.fill_between(dd, t[di], s[sel], where=above, color=C["red"], alpha=0.35, lw=0, label="Above threshold")
            ax.plot(dd, s[sel], color=TEXT, lw=1.5)
            ax.plot(dd, c[di], color=C["blue"], lw=1.5)
            ax.plot(dd, t[di], color=C["orange"], lw=1.5, ls="--")
            for _, e in ev[pd.to_datetime(ev.end) >= dd[0]].iterrows():
                ax.axvspan(pd.Timestamp(e.start), pd.Timestamp(e.end), color=C["red"], alpha=0.08, lw=0)
            end_label(ax, dd[-1], s[sel][-1], "Observed SST", TEXT, dy=9)
            end_label(ax, dd[-1], c[di][-1], "Climatology (1983–2012)", C["blue"], dy=-6)
            end_label(ax, dd[-1], t[di][-1], "MHW threshold (90th pct)", C["orange"], dy=-5)
            ax.set_xlim(dd[0], dd[-1] + pd.Timedelta(days=150))
            ax.set_ylabel("SST (°C)")
            ax.set_title(f"Karnataka coastal shelf, {last_day.year - 1}–{last_day.year}: "
                         "shaded bands are detected marine heatwaves")
            fig.savefig(FIGURES_DIR / "karnataka_recent_mhw.png")
            plt.close(fig)

    # Category calendar for Karnataka shelf (year x day-of-year) of the daily regional category
    s = regional_series("karnataka_coast", ds, ocean)
    c, t = regional_curves(s, dates)
    from kadalcast.mhw.detect import category, mhw_mask_1d

    di = doy366(dates) - 1
    exc = s > t[di]
    inev = mhw_mask_1d(exc)
    cat = np.where(inev, np.maximum(category(s, c[di], t[di]), 1), 0)
    cal = np.full((len(years), 366), np.nan)
    for k, y in enumerate(years):
        sel = dates.year == y
        cal[k, di[sel]] = cat[sel]
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.imshow(cal, aspect="auto", cmap=CATEGORY_CMAP, vmin=-0.5, vmax=4.5, interpolation="nearest",
              extent=[0.5, 366.5, years[-1] + 0.5, years[0] - 0.5])
    ax.grid(False)
    month_starts = [1, 32, 61, 92, 122, 153, 183, 214, 245, 275, 306, 336]
    ax.set_xticks(month_starts)
    ax.set_xticklabels(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_title("Every marine-heatwave day on the Karnataka shelf since 1982, by Hobday category")
    from matplotlib.patches import Patch

    handles = [Patch(color=CATEGORY_CMAP(i), label=n) for i, n in
               enumerate(["None", "Moderate", "Strong", "Severe", "Extreme"]) if i > 0]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1), title="Category", fontsize=8)
    fig.savefig(FIGURES_DIR / "karnataka_mhw_calendar.png")
    plt.close(fig)

    (ARTIFACTS_DIR / "analysis_summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if not isinstance(v, (dict, list))}, indent=1))


if __name__ == "__main__":
    main()
