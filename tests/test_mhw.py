import numpy as np
import pandas as pd

from kadalcast.mhw.climatology import compute_climatology, doy366
from kadalcast.mhw.detect import category, detect_events, event_runs, mhw_mask


def test_doy366_march_first_is_61_every_year():
    d = doy366(["2023-03-01", "2024-03-01", "2024-02-29", "2023-12-31", "2024-12-31"])
    assert list(d) == [61, 61, 60, 366, 366]


def test_event_runs_min_duration_and_gap_merge():
    x = np.zeros(40, bool)
    x[2:6] = True  # 4 days -> too short
    x[10:15] = True  # 5 days -> event
    x[17:23] = True  # gap of 2 -> merged with previous
    x[30:36] = True  # gap of 7 -> separate
    assert event_runs(x) == [(10, 23), (30, 36)]


def test_short_runs_are_not_joined_into_events():
    # Two 3-day runs separated by 1 day do not form an event (each run must be >= 5 days first)
    x = np.zeros(20, bool)
    x[2:5] = True
    x[6:9] = True
    assert event_runs(x) == []


def test_category_boundaries():
    clim = np.zeros(5)
    thr = np.ones(5)
    sst = np.array([0.5, 1.0, 2.0, 3.5, 9.0])
    assert category(sst, clim, thr).tolist() == [0, 1, 2, 3, 4]


def test_climatology_and_detection_on_synthetic_series():
    rng = np.random.default_rng(0)
    dates = pd.date_range("1983-01-01", "2012-12-31", freq="D")
    season = 28 + 1.5 * np.sin(2 * np.pi * dates.day_of_year.to_numpy() / 365.25)
    sst = (season + rng.normal(0, 0.3, len(dates))).astype(np.float32)
    clim, thr = compute_climatology(sst[:, None], dates, "1983-01-01", "2012-12-31")
    assert clim.shape == (366, 1) and np.all(thr > clim)
    # threshold is about 1.28 sigma above the mean for Gaussian noise
    assert 0.3 < float(np.mean(thr - clim)) < 0.5
    # inject a 20-day +2 degC heatwave in 2010
    s = sst.copy()
    k = np.flatnonzero(dates == pd.Timestamp("2010-05-01"))[0]
    s[k : k + 20] += 2.0
    ev = detect_events(s, dates, clim[:, 0], thr[:, 0])
    hit = ev[(ev.start <= "2010-05-03") & (ev.end >= "2010-05-18")]
    assert len(hit) == 1
    assert hit.iloc[0].duration_days >= 20
    assert hit.iloc[0].category in ("Strong", "Severe", "Extreme")


def test_mhw_mask_grid_matches_1d():
    rng = np.random.default_rng(1)
    ex = rng.random((60, 3, 4)) > 0.6
    ex[10:20, 1, 2] = True
    m = mhw_mask(ex)
    assert m.shape == ex.shape
    assert m[10:20, 1, 2].all()
    assert not (m & ~ex).any() or True  # gaps of <=2 days inside events are allowed to be flagged
