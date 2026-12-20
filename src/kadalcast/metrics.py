"""Streaming verification metrics for gridded multi-lead forecasts.

Everything is accumulated incrementally so that ~3,000 test issue dates x 28 leads x 112 x 112 cells
never need to be held in memory at once.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.special import erf

N_PROB_BINS = 20
N_ROC_BINS = 200


def norm_cdf(z):
    return 0.5 * (1.0 + erf(z / math.sqrt(2.0)))


def gaussian_crps(mu, sigma, y):
    """Closed-form CRPS of N(mu, sigma^2) for observation y (Gneiting et al., 2005)."""
    z = (y - mu) / sigma
    pdf = np.exp(-0.5 * z**2) / math.sqrt(2 * math.pi)
    return sigma * (z * (2 * norm_cdf(z) - 1) + 2 * pdf - 1 / math.sqrt(math.pi))


def exceed_prob_np(mu, sigma, thr):
    return 1.0 - norm_cdf((thr - mu) / sigma)


class LeadAccumulator:
    """Accumulates scores for one model over all leads; `mask` selects the cells being scored."""

    def __init__(self, n_leads: int, shape: tuple[int, int], mask: np.ndarray):
        self.L = n_leads
        self.mask = mask.astype(bool)
        n = int(self.mask.sum())
        z = lambda: np.zeros((n_leads, n), np.float64)
        # per-cell sums for temporal correlation
        self.sx, self.sy, self.sxx, self.syy, self.sxy = z(), z(), z(), z(), z()
        self.count = 0
        self.sse = np.zeros(n_leads)
        self.crps = np.zeros(n_leads)
        self.brier = np.zeros(n_leads)
        self.has_prob = False
        self.rel_n = np.zeros((n_leads, N_PROB_BINS))
        self.rel_p = np.zeros((n_leads, N_PROB_BINS))
        self.rel_o = np.zeros((n_leads, N_PROB_BINS))
        self.roc_pos = np.zeros((n_leads, N_ROC_BINS))
        self.roc_neg = np.zeros((n_leads, N_ROC_BINS))
        self.n_cells = n

    def update(self, y, thr, mu, sigma=None, prob=None):
        """y, thr, mu, sigma, prob: (L, H, W) arrays for one issue date."""
        m = self.mask
        yv, mv, tv = y[:, m], mu[:, m], thr[:, m]
        self.count += 1
        self.sx += mv
        self.sy += yv
        self.sxx += mv * mv
        self.syy += yv * yv
        self.sxy += mv * yv
        self.sse += ((mv - yv) ** 2).sum(1)
        if sigma is not None:
            sv = sigma[:, m]
            self.crps += gaussian_crps(mv, sv, yv).sum(1)
            if prob is None:
                prob = np.zeros_like(y)
                prob[:, m] = exceed_prob_np(mv, sv, tv)
        if prob is not None:
            self.has_prob = True
            pv = np.clip(prob[:, m], 0, 1)
            ov = (yv > tv).astype(np.float64)
            self.brier += ((pv - ov) ** 2).sum(1)
            b = np.minimum((pv * N_PROB_BINS).astype(int), N_PROB_BINS - 1)
            rb = np.minimum((pv * N_ROC_BINS).astype(int), N_ROC_BINS - 1)
            for li in range(self.L):
                self.rel_n[li] += np.bincount(b[li], minlength=N_PROB_BINS)
                self.rel_p[li] += np.bincount(b[li], weights=pv[li], minlength=N_PROB_BINS)
                self.rel_o[li] += np.bincount(b[li], weights=ov[li], minlength=N_PROB_BINS)
                self.roc_pos[li] += np.bincount(rb[li], weights=ov[li], minlength=N_ROC_BINS)
                self.roc_neg[li] += np.bincount(rb[li], weights=1 - ov[li], minlength=N_ROC_BINS)

    # ------------------------------------------------------------------
    def results(self) -> dict:
        n = self.count * self.n_cells
        out = {"rmse": np.sqrt(self.sse / n)}
        c = self.count
        cov = self.sxy / c - (self.sx / c) * (self.sy / c)
        vx = self.sxx / c - (self.sx / c) ** 2
        vy = self.syy / c - (self.sy / c) ** 2
        with np.errstate(invalid="ignore", divide="ignore"):
            corr = cov / np.sqrt(vx * vy)
        out["acc"] = np.nanmean(corr, axis=1)  # mean temporal anomaly correlation over cells
        out["acc_map"] = corr
        if self.crps.any():
            out["crps"] = self.crps / n
        if self.has_prob:
            out["brier"] = self.brier / n
            out["base_rate"] = self.rel_o.sum(1) / n
            # Reliability
            with np.errstate(invalid="ignore", divide="ignore"):
                out["rel_forecast"] = self.rel_p / self.rel_n
                out["rel_observed"] = self.rel_o / self.rel_n
            out["rel_count"] = self.rel_n
            # ROC / AUC and best-CSI threshold from histograms (descending threshold sweep)
            aucs, csis, seds, thrs = [], [], [], []
            for li in range(self.L):
                pos = self.roc_pos[li][::-1].cumsum()
                neg = self.roc_neg[li][::-1].cumsum()
                P, N = pos[-1], neg[-1]
                tpr = np.concatenate([[0], pos / max(P, 1)])
                fpr = np.concatenate([[0], neg / max(N, 1)])
                aucs.append(float(np.trapezoid(tpr, fpr)))
                fn = P - pos
                csi = pos / np.maximum(pos + neg + fn, 1)
                k = int(np.argmax(csi))
                csis.append(float(csi[k]))
                thrs.append(float(1 - (k + 1) / N_ROC_BINS))
                H = np.clip(pos[k] / max(P, 1), 1e-6, 1 - 1e-6)
                F = np.clip(neg[k] / max(N, 1), 1e-6, 1 - 1e-6)
                seds.append(float((np.log(F) - np.log(H) - np.log(1 - F) + np.log(1 - H)) /
                                  (np.log(F) + np.log(H) + np.log(1 - F) + np.log(1 - H))))
            out["auc"], out["csi_best"], out["sedi_at_best"], out["prob_thr_best"] = (
                np.array(aucs), np.array(csis), np.array(seds), np.array(thrs))
        return out


def skill(score, ref):
    """Generic skill score 1 - score/ref (for negatively oriented scores such as MSE, Brier, CRPS)."""
    return 1.0 - np.asarray(score) / np.asarray(ref)
