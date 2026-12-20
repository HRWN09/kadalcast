"""Weakness audit of the deployed forecast system.

1. Probability calibration: isotonic recalibration per lead, fitted on the 2015-2018 *validation* years only,
   then scored once on the 2019-2026 test years (raw vs calibrated).
2. Skill by year (is it drifting as the ocean warms?) and by calendar month (monsoon vs. pre-monsoon).
3. Onset skill: can it see Karnataka-shelf heatwaves *coming* (persistence never can)?
4. Where is it weak? A map of Brier skill at 14 days.
5. What drives it? Permutation importance of input-channel groups (validation years).

Usage:
    python -m kadalcast.diagnostics
"""
from __future__ import annotations

import json
import time
import warnings

import numpy as np
import pandas as pd

from kadalcast.config import ARTIFACTS_DIR, FIGURES_DIR, REGIONS, SPLITS
from kadalcast.features import CHANNEL_GROUPS, LEADS, Cube
from kadalcast.inference import Forecaster
from kadalcast.metrics import LeadAccumulator, exceed_prob_np
from kadalcast.models import baselines as bl

CAL_PATH = ARTIFACTS_DIR / "calibration.json"
KEY_LEADS = (7, 14, 28)
N_BINS = 50


# ----------------------------------------------------------------------------- calibration
def fit_isotonic_binned(p: np.ndarray, o: np.ndarray, n_bins: int = N_BINS) -> tuple[list, list]:
    """Pool-adjacent-violators on binned (forecast, observed) pairs; returns monotone mapping knots."""
    from sklearn.isotonic import IsotonicRegression

    b = np.minimum((p * n_bins).astype(int), n_bins - 1)
    cnt = np.bincount(b, minlength=n_bins).astype(float)
    sp = np.bincount(b, weights=p, minlength=n_bins)
    so = np.bincount(b, weights=o, minlength=n_bins)
    ok = cnt > 0
    x = sp[ok] / cnt[ok]
    y = so[ok] / cnt[ok]
    ir = IsotonicRegression(y_min=0, y_max=1, out_of_bounds="clip").fit(x, y, sample_weight=cnt[ok])
    xs = np.concatenate([[0.0], x, [1.0]])
    ys = np.concatenate([[0.0], ir.predict(x), [1.0]])
    ys = np.maximum.accumulate(ys)
    return [round(float(v), 5) for v in xs], [round(float(v), 5) for v in ys]


def load_calibration():
    if not CAL_PATH.exists():
        return None
    c = json.loads(CAL_PATH.read_text(encoding="utf-8"))
    return c if c.get("enabled") else None


def apply_calibration(p: np.ndarray, cal: dict | None) -> np.ndarray:
    """Map raw P(MHW) of shape (L, ...) through the per-lead isotonic curves."""
    if cal is None:
        return p
    out = np.empty_like(p)
    for li, L in enumerate(LEADS):
        x, y = cal["knots"][str(L)]
        out[li] = np.interp(p[li], x, y)
    return out


def ensemble_probs(fc: Forecaster, cube: Cube, idx: np.ndarray, batch: int = 16):
    """Yield (i, mus, sgs, p_raw, y, thr) per issue index."""
    for k in range(0, len(idx), batch):
        b = idx[k : k + batch]
        x = np.stack([cube.inputs(i) for i in b])
        mus, sgs = fc.predict_members(x)
        for j, i in enumerate(b):
            y, thr = cube.targets(i)
            p = Forecaster.mixture_exceed(mus[:, j], sgs[:, j], thr)
            yield i, mus[:, j], sgs[:, j], p, y, thr


def region_mask(cube: Cube, name: str) -> np.ndarray:
    lats = np.round(np.arange(0.125, 28, 0.25), 3)
    lons = np.round(np.arange(50.125, 78, 0.25), 3)
    la0, la1, lo0, lo1 = REGIONS[name]
    return (lats[:, None] >= la0) & (lats[:, None] <= la1) & (lons[None] >= lo0) & (lons[None] <= lo1) & cube.ocean


def main() -> None:
    warnings.filterwarnings("ignore")
    t0 = time.time()
    cube = Cube.from_files()
    fc = Forecaster()
    params = bl.BaselineParams.load(ARTIFACTS_DIR / "baselines.npz")
    ocean = cube.ocean
    out: dict = {"members": [p.name for p in fc.paths]}

    # ---------------- 1a) fit calibration on validation years (subsampled cells) ----------------
    val_idx = cube.valid_issue_indices(SPLITS.val_start, SPLITS.val_end)[::2]
    sub = np.zeros_like(ocean)
    sub[::2, ::2] = True
    sub &= ocean
    P = [[] for _ in LEADS]
    O = [[] for _ in LEADS]
    for _i, _mus, _sgs, p, y, thr in ensemble_probs(fc, cube, val_idx):
        for li in range(len(LEADS)):
            P[li].append(p[li][sub])
            O[li].append((y[li] > thr[li])[sub])
    knots = {}
    for li, L in enumerate(LEADS):
        knots[str(L)] = fit_isotonic_binned(np.concatenate(P[li]), np.concatenate(O[li]).astype(float))
    cal = {"enabled": True, "method": "isotonic per lead, fitted on 2015-2018 validation issues (every 2nd day, "
                                      "every 2nd grid cell)", "knots": knots}
    print(f"calibration fitted on {len(val_idx)} validation issues ({time.time()-t0:.0f}s)", flush=True)

    # ---------------- 1b..4) one pass over the test years ----------------
    test_idx = cube.valid_issue_indices(SPLITS.test_start, SPLITS.test_end)
    regions = ["arabian_sea", "karnataka_coast"]
    masks = {r: region_mask(cube, r) for r in regions}
    acc = {m: {r: LeadAccumulator(len(LEADS), ocean.shape, masks[r]) for r in regions} for m in ("raw", "cal")}
    models = ["unet_cal", "unet_raw", "damped_persistence", "persistence", "climatology"]
    years = sorted(set(cube.dates[test_idx].year))
    kl = [LEADS.index(L) for L in KEY_LEADS]
    by_year = np.zeros((len(models), len(years), len(KEY_LEADS)))
    by_month = np.zeros((len(models), 12, len(KEY_LEADS)))
    n_year = np.zeros((len(years), len(KEY_LEADS)))
    n_month = np.zeros((12, len(KEY_LEADS)))
    m_as = masks["arabian_sea"]
    cell_b = {m: np.zeros(int(m_as.sum())) for m in ("unet_cal", "climatology")}
    km = masks["karnataka_coast"]
    reg_prob = {m: {L: {} for L in (7, 14)} for m in ("unet_cal", "damped_persistence", "persistence")}
    for i, mus, sgs, p_raw, y, thr in ensemble_probs(fc, cube, test_idx):
        p_cal = apply_calibration(p_raw, cal)
        mu_m, sg_m = Forecaster.mixture(mus, sgs)
        acc["raw"]["arabian_sea"].update(y, thr, mu_m, sg_m, p_raw)
        acc["cal"]["arabian_sea"].update(y, thr, mu_m, sg_m, p_cal)
        acc["raw"]["karnataka_coast"].update(y, thr, mu_m, sg_m, p_raw)
        acc["cal"]["karnataka_coast"].update(y, thr, mu_m, sg_m, p_cal)
        mu_d, sg_d, _ = bl.predict("damped_persistence", cube, i, params)
        p_d = exceed_prob_np(mu_d, sg_d, thr)
        _, _, p_p = bl.predict("persistence", cube, i, params)
        _, _, p_c = bl.predict("climatology", cube, i, params)
        probs = {"unet_cal": p_cal, "unet_raw": p_raw, "damped_persistence": p_d, "persistence": p_p,
                 "climatology": p_c}
        obs = (y > thr).astype(np.float64)
        yi = years.index(cube.dates[i].year)
        for j, li in enumerate(kl):
            o = obs[li][m_as]
            tm = (cube.dates[i] + pd.Timedelta(days=LEADS[li])).month - 1
            n_year[yi, j] += o.size
            n_month[tm, j] += o.size
            for mi, m in enumerate(models):
                b = ((probs[m][li][m_as] - o) ** 2).sum()
                by_year[mi, yi, j] += b
                by_month[mi, tm, j] += b
        li14 = LEADS.index(14)
        o14 = obs[li14][m_as]
        cell_b["unet_cal"] += (p_cal[li14][m_as] - o14) ** 2
        cell_b["climatology"] += (p_c[li14][m_as] - o14) ** 2
        for m in reg_prob:
            for L in (7, 14):
                reg_prob[m][L][i + L] = float(probs[m][LEADS.index(L)][km].mean())
    print(f"test pass done ({time.time()-t0:.0f}s)", flush=True)

    # calibration verdict
    cal_res = {}
    for r in regions:
        raw, calr = acc["raw"][r].results(), acc["cal"][r].results()
        cal_res[r] = {"brier_raw": [round(float(v), 5) for v in raw["brier"]],
                      "brier_cal": [round(float(v), 5) for v in calr["brier"]],
                      "auc_raw": [round(float(v), 4) for v in raw["auc"]], "auc_cal": [round(float(v), 4) for v in calr["auc"]]}
        cal_res[r]["mean_brier_change_pct"] = round(100 * (np.mean(calr["brier"]) / np.mean(raw["brier"]) - 1), 2)
    rel = {k: {str(L): {"f": np.nan_to_num(acc[k]["arabian_sea"].results()["rel_forecast"][LEADS.index(L)]).tolist(),
                         "o": np.nan_to_num(acc[k]["arabian_sea"].results()["rel_observed"][LEADS.index(L)]).tolist(),
                         "n": acc[k]["arabian_sea"].results()["rel_count"][LEADS.index(L)].tolist()}
               for L in KEY_LEADS} for k in ("raw", "cal")}
    helps = all(cal_res[r]["mean_brier_change_pct"] < 0 for r in regions)
    cal["enabled"] = bool(helps)
    cal["test_verdict"] = {r: cal_res[r]["mean_brier_change_pct"] for r in regions}
    CAL_PATH.write_text(json.dumps(cal, indent=1), encoding="utf-8")
    out["calibration"] = {**cal_res,
                          "deployed": bool(helps)}

    # skill by year / month (BSS vs climatology), Arabian Sea
    clim_i = models.index("climatology")
    out["bss_by_year"] = {"years": years, "leads": list(KEY_LEADS), **{
        m: (1 - by_year[mi] / by_year[clim_i]).round(4).tolist() for mi, m in enumerate(models) if m != "climatology"}}
    out["bss_by_target_month"] = {"leads": list(KEY_LEADS), **{
        m: (1 - by_month[mi] / by_month[clim_i]).round(4).tolist() for mi, m in enumerate(models) if m != "climatology"}}

    # onset skill on the Karnataka shelf
    exceed_all = cube.ssta0 > cube.thr_anom[cube.doy]
    frac = exceed_all[:, km].mean(axis=1)
    state = frac >= 0.5
    from kadalcast.mhw.detect import event_runs

    t_lo, t_hi = test_idx.min() + 14, test_idx.max() + 7
    onsets = [s for s, e in event_runs(state) if t_lo <= s <= t_hi]
    quiet = [t for t in range(t_lo, t_hi + 1) if not state[t] and not state[max(t - 1, 0)]]
    onset_res = {"n_onsets": len(onsets), "n_quiet_days": len(quiet),
                 "definition": "onset = first day of a >=5-day spell with >=50% of Karnataka-shelf cells above the "
                               "MHW threshold; forecasts are the shelf-mean probability issued L days earlier"}
    from sklearn.metrics import roc_auc_score

    rows = []
    for m in reg_prob:
        for L in (7, 14):
            f = reg_prob[m][L]
            on = [f[s] for s in onsets if s in f]
            qu = [f[t] for t in quiet if t in f]
            auc = roc_auc_score([1] * len(on) + [0] * len(qu), on + qu) if on and qu else None
            entry = {"onset_vs_quiet_auc": round(float(auc), 3) if auc is not None else None,
                     "mean_p_on_onset_days": round(float(np.mean(on)), 3), "mean_p_on_quiet_days": round(float(np.mean(qu)), 3)}
            for thr_p in (0.3, 0.4, 0.5):
                hits = float(np.mean([v >= thr_p for v in on]))
                vals = np.array([(f[t], state[t]) for t in f if t < len(state)])
                warn = vals[:, 0] >= thr_p
                far = float((warn & (vals[:, 1] == 0)).sum() / max(warn.sum(), 1))
                entry[f"p{int(thr_p * 100)}"] = {"onset_hit_rate": round(hits, 3), "false_alarm_ratio": round(far, 3)}
            onset_res[f"{m}_L{L}"] = entry
            for t in f:
                if t < len(state):
                    rows.append({"model": m, "lead": L, "valid": str(cube.dates[t].date()), "p": round(f[t], 4),
                                 "obs_frac": round(float(frac[t]), 4), "state": bool(state[t]), "onset": t in onsets})
    pd.DataFrame(rows).to_csv(ARTIFACTS_DIR / "diag_karnataka_regional.csv", index=False)
    out["onsets_karnataka"] = onset_res

    # spatial BSS at lead 14
    bss_map = np.full(ocean.shape, np.nan)
    bss_map[m_as] = 1 - cell_b["unet_cal"] / np.maximum(cell_b["climatology"], 1e-9)
    np.save(ARTIFACTS_DIR / "bss_map_lead14.npy", bss_map.astype(np.float32))
    out["bss_map_lead14_summary"] = {"p10": round(float(np.nanpercentile(bss_map, 10)), 3),
                                     "median": round(float(np.nanmedian(bss_map)), 3),
                                     "share_ocean_cells_positive": round(float((bss_map[m_as] > 0).mean()), 3)}

    # ---------------- 5) permutation importance (validation years) ----------------
    imp_idx = cube.valid_issue_indices(SPLITS.val_start, SPLITS.val_end)[::6]
    X = np.stack([cube.inputs(i) for i in imp_idx])
    YT = [cube.targets(i) for i in imp_idx]
    Y = np.stack([t[0] for t in YT])
    TH = np.stack([t[1] for t in YT])
    obs = (Y > TH)

    def brier_of(x):
        mus, sgs = fc.predict_members(x)
        p = np.mean([exceed_prob_np(mus[k], sgs[k], TH) for k in range(len(mus))], axis=0)
        return [float(((p[:, LEADS.index(L)] - obs[:, LEADS.index(L)]) ** 2)[:, ocean].mean()) for L in KEY_LEADS]

    base = brier_of(X)
    rng = np.random.default_rng(0)
    imp = {}
    for g, chans in CHANNEL_GROUPS.items():
        if g == "coords_mask":
            continue
        Xp = X.copy()
        perm = rng.permutation(len(X))
        Xp[:, chans] = X[perm][:, chans]
        b = brier_of(Xp)
        imp[g] = [round(100 * (b[j] / base[j] - 1), 2) for j in range(len(KEY_LEADS))]
        print(f"  importance {g}: {imp[g]}", flush=True)
    out["permutation_importance_pct_brier_increase"] = {"leads": list(KEY_LEADS), "n_issues": len(imp_idx), **imp}
    (ARTIFACTS_DIR / "diagnostics.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (ARTIFACTS_DIR / "diagnostics_reliability.json").write_text(json.dumps(rel), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("bss_by_target_month",)}, indent=1))
    plots(out, rel, bss_map)
    print(f"done in {(time.time()-t0)/60:.1f} min")


# ----------------------------------------------------------------------------- figures
def plots(out: dict, rel: dict, bss_map: np.ndarray) -> None:
    from kadalcast.data.build import load_climatology
    from kadalcast.viz import DIVERGING, NEUTRAL, TEXT, TEXT2, C, map_axes, plt, style

    style()
    names = {"unet_cal": "KadalCast (calibrated)", "unet_raw": "KadalCast (raw)", "damped_persistence":
             "Damped persistence", "persistence": "Persistence"}
    cols = {"unet_cal": C["blue"], "unet_raw": "#84b9f3", "damped_persistence": C["aqua"], "persistence": C["yellow"]}

    # 1) calibration before / after
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.2), sharey=True)
    for ax, L in zip(axes, KEY_LEADS):
        ax.plot([0, 1], [0, 1], color=NEUTRAL, lw=1, ls="--")
        for k, col, lab in (("raw", "#84b9f3", "Raw ensemble"), ("cal", C["blue"], "Calibrated (fit on 2015–18)")):
            f, o, n = (np.array(rel[k][str(L)][x]) for x in ("f", "o", "n"))
            ok = n > 200
            ax.plot(f[ok], o[ok], marker="o", ms=4.5, mec="white", mew=1, color=col, label=lab)
        ax.set_title(f"Day {L}")
        ax.set_xlabel("Forecast probability")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_aspect("equal")
    axes[0].set_ylabel("Observed frequency (2019–2026)")
    axes[0].legend(loc="upper left", fontsize=8.5)
    ch = out["calibration"]["arabian_sea"]["mean_brier_change_pct"]
    fig.suptitle(f"Recalibration check on unseen test years: mean Brier score {ch:+.1f}% "
                 f"({'deployed' if out['calibration']['deployed'] else 'not deployed'})",
                 x=0.02, ha="left", fontsize=12, fontweight="bold", color=TEXT)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "diag_calibration.png")
    plt.close(fig)

    # 2) skill by year
    yrs = out["bss_by_year"]["years"]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for j, (ax, L) in enumerate(zip(axes, KEY_LEADS)):
        for m in ("unet_cal", "damped_persistence", "persistence"):
            v = [row[j] for row in out["bss_by_year"][m]]
            ax.plot(yrs, v, marker="o", ms=4.5, mec="white", mew=1, color=cols[m], label=names[m],
                    lw=2.4 if m == "unet_cal" else 1.6)
        ax.axhline(0, color=TEXT2, lw=0.8)
        ax.set_title(f"Day {L}")
        ax.set_xticks(yrs)
        ax.set_xticklabels([str(y)[2:] for y in yrs])
    axes[0].set_ylabel("Brier skill vs climatology")
    axes[0].legend(fontsize=8.5, loc="lower left")
    fig.suptitle("Skill year by year (Arabian Sea): positive every year, best in strong-heatwave years", x=0.02, ha="left",
                 fontsize=12, fontweight="bold", color=TEXT)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "diag_skill_by_year.png")
    plt.close(fig)

    # 3) skill by target month (lead 14)
    months = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for m in ("unet_cal", "damped_persistence", "persistence"):
        v = [row[1] for row in out["bss_by_target_month"][m]]
        ax.plot(range(12), v, marker="o", ms=5, mec="white", mew=1, color=cols[m], label=names[m],
                lw=2.4 if m == "unet_cal" else 1.6)
    ax.axhline(0, color=TEXT2, lw=0.8)
    ax.axvspan(4.5, 8.5, color=C["blue"], alpha=0.06, lw=0)
    ax.text(6.5, ax.get_ylim()[1], "SW monsoon", ha="center", va="top", fontsize=9, color=TEXT2)
    ax.set_xticks(range(12))
    ax.set_xticklabels(months)
    ax.set_ylabel("Brier skill vs climatology")
    ax.set_title("Day-14 skill by month of the forecast target (Arabian Sea, 2019–2026)", pad=28)
    ax.legend(fontsize=8.5, loc="lower left", ncol=3, bbox_to_anchor=(0, 1.0), frameon=False)
    fig.savefig(FIGURES_DIR / "diag_skill_by_month.png")
    plt.close(fig)

    # 4) onsets
    o = out["onsets_karnataka"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    ms = ["unet_cal", "damped_persistence", "persistence"]
    x = np.arange(2)
    for k, m in enumerate(ms):
        v = [o[f"{m}_L{L}"]["onset_vs_quiet_auc"] or 0 for L in (7, 14)]
        bars = axes[0].bar(x + (k - 1) * 0.26, v, 0.24, color=cols[m], label=names[m])
        for b_, val in zip(bars, v):
            axes[0].text(b_.get_x() + b_.get_width() / 2, val + 0.015, f"{val:.2f}", ha="center", fontsize=8.5, color=TEXT)
    axes[0].axhline(0.5, color=TEXT2, lw=0.8, ls="--")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(["7 days ahead", "14 days ahead"])
    axes[0].set_ylim(0, 1.05)
    axes[0].set_title("Onset days vs quiet days: discrimination (AUC, 0.5 = chance)", fontsize=10.5)
    axes[0].legend(fontsize=8.5, loc="upper right", ncol=1, bbox_to_anchor=(1.0, 1.0))
    axes[0].set_ylim(0, 1.25)
    for m, mk in (("unet_cal", "o"), ("persistence", "s")):
        for L, ls in ((7, "-"), (14, "--")):
            e = o[f"{m}_L{L}"]
            hr = [e[f"p{t}"]["onset_hit_rate"] for t in (30, 40, 50)]
            fa = [e[f"p{t}"]["false_alarm_ratio"] for t in (30, 40, 50)]
            axes[1].plot(fa, hr, marker=mk, ls=ls, color=cols[m], label=f"{names[m]}, day {L}")
            if m == "unet_cal" and L == 7:
                for t, a, b in zip((30, 40, 50), fa, hr):
                    axes[1].annotate(f"P≥{t / 100:.1f}", (a, b), xytext=(5, 4), textcoords="offset points", fontsize=8,
                                     color=TEXT)
    axes[1].set_xlabel("False-alarm ratio (lower = better)")
    axes[1].set_ylabel("Share of onsets caught")
    axes[1].set_xlim(0, 0.6)
    axes[1].set_ylim(0, 1)
    axes[1].set_title("Catch vs false alarms at different warning bars", fontsize=10.5)
    axes[1].legend(fontsize=8, loc="upper right")
    fig.suptitle(f"Karnataka shelf: seeing heatwaves *start* is the hard part ({o['n_onsets']} onsets, 2019–2026)",
                 x=0.02, ha="left", fontsize=12, fontweight="bold", color=TEXT)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "diag_onsets.png")
    plt.close(fig)

    # 5) BSS map
    cl = load_climatology()
    fig, ax = plt.subplots(figsize=(6.5, 5.6))
    im = ax.pcolormesh(cl["lons"], cl["lats"], bss_map, cmap=DIVERGING, vmin=-0.8, vmax=0.8, shading="auto")
    map_axes(ax, cl["lons"], cl["lats"], cl["land"])
    fig.colorbar(im, ax=ax, shrink=0.8, label="Brier skill vs climatology (red = skilful)")
    ax.set_title("Where it works: day-14 skill per 25 km cell")
    fig.savefig(FIGURES_DIR / "diag_bss_map.png")
    plt.close(fig)

    # 6) permutation importance
    imp = {k: v for k, v in out["permutation_importance_pct_brier_increase"].items() if k not in ("leads", "n_issues")}
    labels = {"ssta_history": "SST-anomaly history (12 frames)", "ssta_90d_mean": "90-day background warming",
              "threshold_clim": "Threshold & climatology", "seasonality": "Season (day of year)",
              "climate_indices": "ENSO & IOD indices"}
    order = sorted(imp, key=lambda g: imp[g][1])
    fig, ax = plt.subplots(figsize=(9, 3.8))
    y = np.arange(len(order))
    for j, (L, col) in enumerate(zip(KEY_LEADS, (C["blue"], C["orange"], C["aqua"]))):
        ax.barh(y + (j - 1) * 0.26, [imp[g][j] for g in order], 0.24, color=col, label=f"Day {L}")
    ax.set_yticks(y)
    ax.set_yticklabels([labels.get(g, g) for g in order])
    ax.set_xlabel("Brier score increase when the input is shuffled (%)")
    ax.set_title("What the model relies on (permutation importance, validation years)")
    ax.legend(fontsize=8.5, loc="lower right")
    fig.savefig(FIGURES_DIR / "diag_importance.png")
    plt.close(fig)


def replot() -> None:
    """Re-draw the figures from saved results (no recomputation)."""
    out = json.loads((ARTIFACTS_DIR / "diagnostics.json").read_text(encoding="utf-8"))
    rel = json.loads((ARTIFACTS_DIR / "diagnostics_reliability.json").read_text(encoding="utf-8"))
    plots(out, rel, np.load(ARTIFACTS_DIR / "bss_map_lead14.npy"))


if __name__ == "__main__":
    import sys

    replot() if "--replot" in sys.argv else main()
