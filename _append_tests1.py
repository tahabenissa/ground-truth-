from pathlib import Path

p = Path("tests/test_detector_ar.py")
s = p.read_text(encoding="utf-8")

addition = '''

import math


def _params_equal(a, b) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        if set(a) != set(b):
            return False
        return all(_params_equal(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        if len(a) != len(b):
            return False
        return all(_params_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, np.ndarray):
        return a.shape == b.shape and np.array_equal(a, b)
    return a == b


def test_cusum_catches_constant_shift_and_change_point_dates_it():
    """A constant shift on one variable is caught by CUSUM within days; the
    change-point detector dates the episode and types it "step"."""
    cfg = load_detector_config()
    train = _residual_frame("2021-01-01", 300, seed=11)
    test = _residual_frame("2024-01-01", 100, seed=12)
    shift_start = 35  # 2024-02-05
    col = cfg["residual_variables"]["temp_c"]
    test.loc[test.index[shift_start:], col] += 2.0

    det = CusumDetector()
    params = det.fit(train, cfg)
    out = det.score(test, params, cfg)
    alarmed = out["flag"].to_numpy().astype(bool)
    assert not alarmed[:shift_start].any(), "alarms before the shift"
    assert alarmed[shift_start: shift_start + 9].any(), "shift not caught within 9 days"

    dated = ChangePointDetector()
    p2 = dated.fit(train, cfg)
    episodes = dated.episodes(test, p2, cfg)
    assert len(episodes) >= 1, "change detector found no episode"
    first = episodes[0]
    assert first["type"] == "step", first
    assert abs((pd.Timestamp(first["start"]) - pd.Timestamp("2024-02-05")).days) <= 10, first

    out2 = det.score(test, params, cfg)
    pd.testing.assert_frame_equal(out, out2)


def test_trend_catches_slow_drift():
    """A slow linear drift on one variable is caught by the trend detector."""
    cfg = load_detector_config()
    train = _residual_frame("2021-01-01", 300, seed=13)
    test = _residual_frame("2024-01-01", 200, seed=14)
    col = cfg["residual_variables"]["temp_c"]
    test.loc[:, col] = test.loc[:, col].to_numpy() + 0.05 * np.arange(200, dtype=float)

    det = TrendDetector()
    params = det.fit(train, cfg)
    out = det.score(test, params, cfg)
    alarmed = out["flag"].to_numpy().astype(bool)
    assert alarmed[100:].any(), "trend did not catch the slow drift"


def test_replay_catches_copied_seven_day_block():
    """A copied 7-day block is caught by the replay detector."""
    cfg = load_detector_config()
    train = _residual_frame("2021-01-01", 120, seed=15)
    test = _residual_frame("2024-01-01", 40, seed=16)
    cols = list(cfg["residual_variables"].values())
    test.iloc[7:14] = train.iloc[0:7][cols].to_numpy()

    det = ReplayDetector()
    params = det.fit(train, cfg)
    out = det.score(test, params, cfg)
    assert out["flag"].iloc[7:14].sum() == 7, "copied block not flagged"


'''

p.write_text(s.rstrip("\n") + addition, encoding="utf-8")
print("part 1 appended")
