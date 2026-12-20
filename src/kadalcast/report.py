"""Skill figures from the evaluation outputs.

Usage:
    python -m kadalcast.report
"""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd

from kadalcast.config import ARTIFACTS_DIR, FIGURES_DIR, REGIONS, SPLITS
from kadalcast.evaluate import MODEL_NAMES
from kadalcast.viz import DIVERGING, MODEL_COLORS, NEUTRAL, SEQ_RED, TEXT, TEXT2, C, map_axes, plt, style

ORDER = ["unet", "gbm", "damped_persistence", "persistence", "climatology"]


def _series(m, model, region, key):
    d = m["models"][model][region].get(key)
    if d is None:
        return None, None
    leads = m["gbm_leads"] if model == "gbm" else m["leads"]
    return np.array(leads), np.array([np.nan if v is None else v for v in d], float)


def skill_vs_lead(m, region="arabian_sea", fname="skill_vs_lead.png", title_region="Arabian Sea"):
    panels = [("rmse", "RMSE of SST anomaly (°C), lower is better"),
              ("acc", "Anomaly correlation, higher is better"),
              ("bss_vs_climatology", "Brier skill score vs climatology, higher is better"),
              ("auc", "ROC AUC for MHW conditions, higher is better")]
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.6), sharex=True)
    for ax, (key, title) in zip(axes.ravel(), panels):
        for mk in ORDER:
            if mk not in m["models"] or (key == "bss_vs_climatology" and mk == "climatology"):
                continue
            x, y = _series(m, mk, region, key)
            if y is None:
                continue
            name = MODEL_NAMES[mk]
            style_kw = dict(color=MODEL_COLORS[name], lw=2.4 if mk == "unet" else 1.6,
                            ls="--" if mk == "climatology" else "-")
            if mk == "gbm":
                ax.plot(x, y, marker="o", ms=6, mec="white", mew=1.2, label=name, **style_kw)
            else:
                ax.plot(x, y, label=name, **style_kw)
        ax.set_title(title, fontsize=10.5)
        if key == "bss_vs_climatology":
            ax.axhline(0, color=TEXT2, lw=0.8)
    for ax in axes[1]:
        ax.set_xlabel("Forecast lead (days)")
        ax.set_xticks([1, 7, 14, 21, 28])
    h, lab = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, lab, loc="upper center", ncol=5, bbox_to_anchor=(0.5, 1.0), fontsize=9.5)
    fig.suptitle(f"{title_region}: skill on the held-out test period {m['test_period'][0]} to {m['test_period'][1]} "
                 f"({m['n_issues']:,} daily forecasts)", y=1.04, x=0.02, ha="left", fontsize=12, fontweight="bold",
                 color=TEXT)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / fname)
    plt.close(fig)


def reliability(maps, m):
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.2), sharey=True)
    for ax, L in zip(axes, (7, 14, 28)):
        li = m["leads"].index(L)
        ax.plot([0, 1], [0, 1], color=NEUTRAL, lw=1, ls="--")
        for mk in ("unet", "damped_persistence"):
            key = f"{mk}_rel_forecast"
            if key not in maps:
                continue
            f, o, n = maps[key][li], maps[f"{mk}_rel_observed"][li], maps[f"{mk}_rel_count"][li]
            ok = n > 200
            name = MODEL_NAMES[mk]
            ax.plot(f[ok], o[ok], marker="o", ms=5, mec="white", mew=1, color=MODEL_COLORS[name], label=name)
        ax.set_title(f"Day {L}")
        ax.set_xlabel("Forecast probability")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_aspect("equal")
    axes[0].set_ylabel("Observed frequency")
    axes[0].legend(loc="upper left", fontsize=9)
    fig.suptitle("Reliability of MHW-condition probabilities (closer to the diagonal = better calibrated)",
                 x=0.02, ha="left", fontsize=12, fontweight="bold", color=TEXT)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "reliability.png")
    plt.close(fig)


def karnataka_timeseries():
    p = ARTIFACTS_DIR / "karnataka_test_timeseries.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p, parse_dates=["issue"])
    fig, axes = plt.subplots(2, 1, figsize=(11, 6.4), sharex=True)
    out = {}
    for ax, L in zip(axes, (14, 28)):
        valid = df.issue + pd.Timedelta(days=L)
        ax.fill_between(valid, 0, df[f"obs_frac_L{L}"], color=C["red"], alpha=0.25, lw=0,
                        label="Observed: share of shelf in MHW conditions")
        ax.plot(valid, df[f"unet_prob_L{L}"], color=C["blue"], lw=1.4, label=f"Forecast probability issued {L} days earlier")
        ax.set_ylim(0, 1)
        ax.set_title(f"{L}-day lead", fontsize=10.5)
        r = float(np.corrcoef(df[f"obs_frac_L{L}"], df[f"unet_prob_L{L}"])[0, 1])
        out[L] = round(r, 3)
        ax.text(1.0, 1.02, f"correlation r = {r:.2f}", transform=ax.transAxes, ha="right", va="bottom", color=TEXT, fontsize=10)
    axes[0].legend(loc="upper left", fontsize=9, ncol=2)
    fig.suptitle("Karnataka coastal shelf: forecasts vs what happened (test period, never seen in training)",
                 x=0.02, ha="left", fontsize=12, fontweight="bold", color=TEXT)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "karnataka_test_forecasts.png")
    plt.close(fig)
    return out


def acc_gain_map(maps):
    from kadalcast.data.build import load_climatology

    if "unet_acc_map" not in maps:
        return
    clim = load_climatology()
    lats, lons, land, ocean = clim["lats"], clim["lons"], clim["land"], ~clim["land"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2))
    li = 13
    a_u = np.full(land.shape, np.nan)
    a_u[ocean] = maps["unet_acc_map"][li]
    a_d = np.full(land.shape, np.nan)
    a_d[ocean] = maps["damped_persistence_acc_map"][li]
    im = axes[0].pcolormesh(lons, lats, a_u, cmap=SEQ_RED.reversed().reversed(), vmin=0, vmax=1, shading="auto")
    map_axes(axes[0], lons, lats, land)
    axes[0].set_title("U-Net anomaly correlation, day 14")
    fig.colorbar(im, ax=axes[0], shrink=0.8)
    g = a_u - a_d
    v = np.nanpercentile(np.abs(g), 98)
    im = axes[1].pcolormesh(lons, lats, g, cmap=DIVERGING, vmin=-v, vmax=v, shading="auto")
    map_axes(axes[1], lons, lats, land)
    axes[1].set_title("Gain over damped persistence, day 14")
    fig.colorbar(im, ax=axes[1], shrink=0.8, label="Δ correlation (red = U-Net better)")
    fig.savefig(FIGURES_DIR / "acc_maps.png")
    plt.close(fig)


def case_study():
    """Forecast issued 14 days before the onset of the strongest test-period Karnataka-shelf event."""
    from kadalcast.features import Cube
    from kadalcast.inference import Forecaster

    ev = pd.read_csv(ARTIFACTS_DIR / "events" / "karnataka_coast_events.csv", parse_dates=["start", "end"])
    ev = ev[(ev.start >= pd.Timestamp(SPLITS.test_start) + pd.Timedelta(days=30)) &
            (ev.start <= pd.Timestamp(SPLITS.test_end) - pd.Timedelta(days=60))]
    ev = ev.sort_values("cumulative_intensity_cdays", ascending=False)
    if ev.empty:
        return None
    e = ev.iloc[0]
    cube = Cube.from_files()
    L = 14
    i = int(np.flatnonzero(cube.dates == e.start - pd.Timedelta(days=L))[0])
    mus, sgs = Forecaster().predict_members(cube.inputs(i)[None])
    mu, sg = Forecaster.mixture(mus, sgs)
    y, thr = cube.targets(i)
    li = L - 1
    p = Forecaster.mixture_exceed(mus[:, 0, li], sgs[:, 0, li], thr[li])
    land = cube.land
    from kadalcast.data.build import load_climatology

    cl = load_climatology()
    lats, lons = cl["lats"], cl["lons"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    v = 2.5
    for ax, field, title in [(axes[0], cube.ssta0[i], f"Issue day {cube.dates[i].date()}: observed anomaly"),
                             (axes[1], mu[0, li], f"Forecast anomaly for {e.start.date()} (day {L})")]:
        im = ax.pcolormesh(lons, lats, np.where(land, np.nan, field), cmap=DIVERGING, vmin=-v, vmax=v, shading="auto")
        map_axes(ax, lons, lats, land)
        ax.set_title(title, fontsize=10.5)
    fig.colorbar(im, ax=axes[:2], shrink=0.75, label="SST anomaly (°C)", location="bottom")
    im = axes[2].pcolormesh(lons, lats, np.where(land, np.nan, p), cmap=SEQ_RED, vmin=0, vmax=1, shading="auto")
    map_axes(axes[2], lons, lats, land)
    obs = np.where(land, 0, (y[li] > thr[li]).astype(float))
    axes[2].contour(lons, lats, obs, levels=[0.5], colors=[TEXT], linewidths=1.0)
    axes[2].set_title(f"P(MHW) for {e.start.date()}; black contour = observed", fontsize=10.5)
    fig.colorbar(im, ax=axes[2], shrink=0.75, label="Probability", location="bottom")
    for ax in axes:
        la0, la1, lo0, lo1 = REGIONS["karnataka_coast"]
        ax.add_patch(plt.Rectangle((lo0, la0), lo1 - lo0, la1 - la0, fill=False, ec=TEXT, lw=1.1, ls="--", zorder=6))
    fig.suptitle(f"Case study: the {e.category.lower()} Karnataka-shelf marine heatwave of {e.start:%b %Y} "
                 f"({e.duration_days} days, peak +{e.max_intensity_c:.1f} °C), forecast 14 days ahead",
                 x=0.02, ha="left", fontsize=12, fontweight="bold", color=TEXT)
    fig.savefig(FIGURES_DIR / "case_study.png")
    plt.close(fig)
    kmask = (lats[:, None] >= la0) & (lats[:, None] <= la1) & (lons[None] >= lo0) & (lons[None] <= lo1) & ~land
    return {"event_start": str(e.start.date()), "event_end": str(e.end.date()), "duration": int(e.duration_days),
            "category": e.category, "issue_date": str(cube.dates[i].date()), "lead": L,
            "karnataka_mean_prob": round(float(p[kmask].mean()), 3),
            "karnataka_observed_frac": round(float(obs[kmask].mean()), 3)}


def training_curves():
    runs = [("unet_noaug", "Member 1: no augmentation"), ("unet_aug", "Member 2: climate-shift augmentation")]
    runs = [(t, n) for t, n in runs if (ARTIFACTS_DIR / f"{t}_history.json").exists()]
    if not runs:
        return
    fig, axes = plt.subplots(1, len(runs), figsize=(6 * len(runs), 3.8), sharey=True)
    axes = np.atleast_1d(axes)
    for ax, (tag, title) in zip(axes, runs):
        h = pd.DataFrame(json.loads((ARTIFACTS_DIR / f"{tag}_history.json").read_text(encoding="utf-8")))
        ax.plot(h.epoch, h.train_loss, color=C["blue"], label="Training loss")
        ax.plot(h.epoch, h.val_loss, color=C["orange"], label="Validation loss (2015–2018)")
        b = h.loc[h.val_loss.idxmin()]
        ax.plot([b.epoch], [b.val_loss], "o", ms=8, color=C["orange"], mec="white", mew=1.5, zorder=5)
        ax.annotate(f"kept: epoch {int(b.epoch)}", (b.epoch, b.val_loss), xytext=(0, 12), textcoords="offset points", ha="center",
                    fontsize=9, color=TEXT)
        ax.set_title(title, fontsize=10.5)
        ax.set_xlabel("Epoch")
    axes[0].set_ylabel("NLL + BCE loss")
    axes[0].legend(loc="upper right", fontsize=9)
    fig.suptitle("Training curves: the best-validation epoch is kept (early stopping)", x=0.02, ha="left",
                 fontsize=12, fontweight="bold", color=TEXT)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "training_curves.png")
    plt.close(fig)


def main():
    warnings.filterwarnings("ignore")
    style()
    training_curves()
    m = json.loads((ARTIFACTS_DIR / "metrics.json").read_text(encoding="utf-8"))
    with np.load(ARTIFACTS_DIR / "eval_maps.npz") as z:
        maps = {k: z[k] for k in z.files}
    skill_vs_lead(m)
    skill_vs_lead(m, "karnataka_coast", "skill_vs_lead_karnataka.png", "Karnataka coastal shelf")
    reliability(maps, m)
    acc_gain_map(maps)
    extra = {"karnataka_timeseries_corr": karnataka_timeseries(), "case_study": case_study()}
    (ARTIFACTS_DIR / "report_extras.json").write_text(json.dumps(extra, indent=1), encoding="utf-8")
    print(json.dumps(extra, indent=1))


if __name__ == "__main__":
    main()
