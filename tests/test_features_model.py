import numpy as np
import pandas as pd
import pytest

from kadalcast.features import LEADS, MIN_HISTORY, N_CHANNELS, Cube


def synthetic_cube(n_days=400, h=16, w=16):
    rng = np.random.default_rng(0)
    dates = pd.date_range("2000-01-01", periods=n_days, freq="D")
    ssta = rng.normal(0, 0.5, (n_days, h, w)).astype(np.float32)
    land = np.zeros((h, w), bool)
    land[:3, :3] = True
    ssta[:, land] = np.nan
    clim = np.full((366, h, w), 28.0, np.float32)
    thresh = clim + 0.6
    return Cube(dates=dates, ssta=ssta, clim=clim, thresh=thresh, land=land,
                nino34=rng.normal(0, 1, n_days).astype(np.float32), dmi=rng.normal(0, 0.3, n_days).astype(np.float32))


def test_inputs_and_targets_alignment():
    c = synthetic_cube()
    idx = c.valid_issue_indices("2000-01-01", "2001-12-31")
    assert idx.min() >= MIN_HISTORY and idx.max() + max(LEADS) < len(c.dates)
    i = int(idx[5])
    x = c.inputs(i)
    assert x.shape == (N_CHANNELS, 16, 16) and np.isfinite(x).all()
    np.testing.assert_allclose(x[0], c.ssta0[i])  # offset-0 frame first
    y, thr = c.targets(i)
    assert y.shape == (len(LEADS), 16, 16)
    np.testing.assert_allclose(y[6], c.ssta0[i + 7])
    np.testing.assert_allclose(thr, 0.6, atol=1e-6)
    # 90-day background channel equals the trailing mean
    np.testing.assert_allclose(x[12], c.ssta0[i - 89 : i + 1].mean(0), atol=1e-5)


def test_unet_shapes_and_probability():
    torch = pytest.importorskip("torch")
    from kadalcast.models.unet import ProbUNet, exceed_prob, hybrid_loss

    m = ProbUNet(N_CHANNELS, len(LEADS), base=8)
    x = torch.randn(2, N_CHANNELS, 32, 32)
    mu, sigma = m(x)
    assert mu.shape == (2, len(LEADS), 32, 32) and (sigma > 0).all()
    # untrained head == damped persistence of the latest frame
    damp = torch.sigmoid(m.damp_logit)[None, :, None, None]
    assert torch.allclose(mu, damp * x[:, :1], atol=1e-5)
    y = torch.randn_like(mu)
    thr = torch.full_like(mu, 0.5)
    loss, nll, bce = hybrid_loss(mu, sigma, y, thr, torch.ones(2, 32, 32, dtype=torch.bool))
    assert torch.isfinite(loss)
    loss.backward()
    p = exceed_prob(torch.tensor(0.0), torch.tensor(1.0), torch.tensor(0.0))
    assert abs(float(p) - 0.5) < 1e-6
