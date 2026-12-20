"""Probabilistic U-Net for multi-lead SST-anomaly and MHW-probability forecasting.

The network predicts, for every grid cell and every lead 1..28 days:
  * mu    = persistence + learned correction  (residual learning on the latest anomaly frame)
  * sigma = softplus(.) predictive standard deviation
From (mu, sigma) the probability of exceeding the Hobday 90th-percentile threshold is
  p = 1 - Phi((thr - mu) / sigma)
which is differentiable, so the event probability is trained directly alongside the Gaussian likelihood.
"""
from __future__ import annotations

import math

import torch
import torch.nn.functional as F
from torch import nn


class ConvBlock(nn.Module):
    def __init__(self, cin: int, cout: int, dropout: float = 0.0):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(cin, cout, 3, padding=1, bias=False),
            nn.GroupNorm(8, cout),
            nn.GELU(),
            nn.Conv2d(cout, cout, 3, padding=1, bias=False),
            nn.GroupNorm(8, cout),
            nn.GELU(),
            nn.Dropout2d(dropout) if dropout > 0 else nn.Identity(),
        )
        self.skip = nn.Conv2d(cin, cout, 1) if cin != cout else nn.Identity()

    def forward(self, x):
        return self.net(x) + self.skip(x)


class ProbUNet(nn.Module):
    def __init__(self, in_ch: int, n_leads: int, base: int = 32, dropout: float = 0.1):
        super().__init__()
        c1, c2, c3, c4 = base, base * 2, base * 4, base * 8
        self.enc1 = ConvBlock(in_ch, c1)
        self.enc2 = ConvBlock(c1, c2)
        self.enc3 = ConvBlock(c2, c3, dropout)
        self.bott = ConvBlock(c3, c4, dropout)
        self.up3 = nn.ConvTranspose2d(c4, c3, 2, stride=2)
        self.dec3 = ConvBlock(c3 * 2, c3, dropout)
        self.up2 = nn.ConvTranspose2d(c3, c2, 2, stride=2)
        self.dec2 = ConvBlock(c2 * 2, c2)
        self.up1 = nn.ConvTranspose2d(c2, c1, 2, stride=2)
        self.dec1 = ConvBlock(c1 * 2, c1)
        self.head_mu = nn.Conv2d(c1, n_leads, 1)
        self.head_sigma = nn.Conv2d(c1, n_leads, 1)
        nn.init.zeros_(self.head_mu.weight)
        nn.init.zeros_(self.head_mu.bias)
        # Learnable per-lead damping of the persistence term, initialised near an AR(1) e-folding of ~30 days.
        leads = torch.arange(1, n_leads + 1, dtype=torch.float32)
        self.damp_logit = nn.Parameter(torch.logit(torch.exp(-leads / 30.0).clamp(1e-3, 1 - 1e-3)))
        nn.init.zeros_(self.head_sigma.weight)
        nn.init.constant_(self.head_sigma.bias, math.log(math.e**0.3 - 1))  # softplus^-1(0.3 degC)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        last = x[:, :1]  # latest SST-anomaly frame (offset 0)
        e1 = self.enc1(x)
        e2 = self.enc2(F.max_pool2d(e1, 2))
        e3 = self.enc3(F.max_pool2d(e2, 2))
        b = self.bott(F.max_pool2d(e3, 2))
        d3 = self.dec3(torch.cat([self.up3(b), e3], 1))
        d2 = self.dec2(torch.cat([self.up2(d3), e2], 1))
        d1 = self.dec1(torch.cat([self.up1(d2), e1], 1))
        damp = torch.sigmoid(self.damp_logit)[None, :, None, None]
        mu = damp * last + self.head_mu(d1)
        sigma = F.softplus(self.head_sigma(d1)) + 0.02
        return mu, sigma


def exceed_prob(mu: torch.Tensor, sigma: torch.Tensor, thr: torch.Tensor) -> torch.Tensor:
    z = (thr - mu) / sigma
    return 0.5 * torch.erfc(z / math.sqrt(2.0))


def hybrid_loss(mu, sigma, y, thr, mask, bce_weight: float = 1.0):
    """Masked Gaussian NLL + binary cross-entropy on the derived exceedance probability."""
    m = mask[:, None].expand_as(mu)
    nll = (torch.log(sigma) + 0.5 * ((y - mu) / sigma) ** 2)[m].mean()
    p = exceed_prob(mu, sigma, thr).clamp(1e-5, 1 - 1e-5)
    target = (y > thr).float()
    bce = F.binary_cross_entropy(p[m], target[m])
    return nll + bce_weight * bce, nll.detach(), bce.detach()
