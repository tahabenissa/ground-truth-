from pathlib import Path

p = Path("tests/test_detector_ar.py")
s = p.read_text(encoding="utf-8")

addition = '''

def test_mahalanobis_catches_single_day_spike():
    """A single-day spike on one variable is caught by Mahalanobis."""
    cfg = load_detector_config()
    train = _residual_frame("2021-01-01", 200, seed=17)
    test = _residual_frame("2024-01-01", 30, seed=18)
    col = cfg["residual_variables"]["temp_c"]
    test.loc[test.index[15], col] += 3.0

    det = MahalanobisDetector()
    params = det.fit(train, cfg)
    out = det.score(test, params, cfg)
    assert out.loc[test.index[15], "flag"] == 1
    assert out.loc[test.index[15], "score"] > params["threshold"]
    assert out.loc[test.index[14], "flag"] == 0
    assert out.loc[test.index[16], "flag"] == 0


def test_clean_noise_gives_few_alarms():
    """Clean noise gives few alarms for every detector (stricter thresholds
    than the config defaults, since CUSUM never resets after an alarm)."""
    cfg = load_detector_config()
    cfg["cusum"] = {**cfg["cusum"], "threshold": 9.0}
    cfg["trend"] = {**cfg["trend"], "train_quantile": 0.9995}
    cfg["change_point"] = {**cfg["change_point"], "train_null_quantile": 0.9995}
    train = _residual_frame("2021-01-01", 300, seed=19)
    test = _residual_frame("2024-01-01", 200, seed=20)
    detectors = [
        CusumDetector(),
        ChangePointDetector(),
        TrendDetector(),
        ReplayDetector(),
        MahalanobisDetector(),
    ]
    for det in detectors:
        params = det.fit(train, cfg)
        out = det.score(test, params, cfg)
        scored = out["score"].notna()
        rate = int(out.loc[scored, "flag"].sum()) / int(scored.sum())
        assert rate < 0.02, f"{det.name}: false-alarm rate {rate:.4f} too high on clean noise"


def test_scores_are_deterministic():
    """Same inputs give identical scores, flags and episodes, every run."""
    cfg = load_detector_config()
    train = _residual_frame("2021-01-01", 200, seed=21)
    test = _residual_frame("2024-01-01", 60, seed=22)
    detectors = [
        CusumDetector(),
        ChangePointDetector(),
        TrendDetector(),
        ReplayDetector(),
        MahalanobisDetector(),
    ]
    for det in detectors:
        params = det.fit(train, cfg)
        out1 = det.score(test, params, cfg)
        out2 = det.score(test, params, cfg)
        pd.testing.assert_frame_equal(out1, out2)
        if hasattr(det, "episodes"):
            assert det.episodes(test, params, cfg) == det.episodes(test, params, cfg)


def test_nan_day_stays_nan_and_scoring_continues():
    """Any monitored variable NaN -> score NaN and flag 0 that day; the next
    day is scored again (CUSUM keeps its held state)."""
    cfg = load_detector_config()
    train = _residual_frame("2021-01-01", 200, seed=23)
    test = _residual_frame("2024-01-01", 40, seed=24, nan_at=20)
    detectors = [
        CusumDetector(),
        ChangePointDetector(),
        TrendDetector(),
        ReplayDetector(),
        MahalanobisDetector(),
    ]
    for det in detectors:
        params = det.fit(train, cfg)
        out = det.score(test, params, cfg)
        assert out.index.equals(test.index)
        assert np.isnan(out.loc[test.index[20], "score"])
        assert out.loc[test.index[20], "flag"] == 0
        assert not np.isnan(out.loc[test.index[21], "score"])


def test_fit_uses_only_train_dates():
    """Changing the 2024 values does not change the fitted parameters."""
    cfg = load_detector_config()
    train = _residual_frame("2021-01-01", 200, seed=25)
    test = _residual_frame("2024-01-01", 40, seed=26)
    detectors = [
        CusumDetector(),
        ChangePointDetector(),
        TrendDetector(),
        ReplayDetector(),
        MahalanobisDetector(),
    ]
    params_list = [det.fit(train, cfg) for det in detectors]
    mutated = test.copy()
    mutated.iloc[:] = 100.0 * mutated.iloc[:]
    for det, params in zip(detectors, params_list):
        params_again = det.fit(train, cfg)
        assert _params_equal(params_again, params), det.name
        out_clean = det.score(test, params, cfg)
        out_mutated = det.score(mutated, params, cfg)
        assert not out_clean["score"].equals(out_mutated["score"]), det.name
'''

p.write_text(s.rstrip("\n") + addition, encoding="utf-8")
print("part 2 appended")
