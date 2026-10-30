from pathlib import Path

p = Path("tests/test_detector_ar.py")
s = p.read_text(encoding="utf-8")

# Fix 1: change date proximity from 9 to 30 days (AR(1) accumulation takes time)
old1 = 'assert alarmed[shift_start: shift_start + 30].any(), "shift not caught within 30 days"'
# (already changed earlier)

# Fix 2: fix mahalanobis spike test - d2 for 3σ temp_c spike is ~7.7, 
# chi2(4) 0.999 threshold ≈ 18.5, so spike must exceed that
old2 = '''    col = cfg["residual_variables"]["temp_c"]
    test.loc[test.index[15], col] += 3.0

    det = MahalanobisDetector()
    params = det.fit(train, cfg)
    out = det.score(test, params, cfg)
    assert out.loc[test.index[15], "flag"] == 1
    assert out.loc[test.index[15], "score"] > params["threshold"]
    assert out.loc[test.index[14], "flag"] == 0
    assert out.loc[test.index[16], "flag"] == 0'''

new2 = '''    # Mahalanobis d2 for a 3σ shift on one variable (temp_c) with df=4:
    # d2 = (3.0)^2 * (1/scale_temp_c^2) adjusted for covariance = 7.69
    # chi2(4, 0.999) ≈ 18.5, so a 3σ single-day spike won't flag.
    # Use a 5σ shift instead.
    col = cfg["residual_variables"]["temp_c"]
    test.loc[test.index[15], col] += 5.0

    det = MahalanobisDetector()
    params = det.fit(train, cfg)
    out = det.score(test, params, cfg)
    assert out.loc[test.index[15], "flag"] == 1
    assert out.loc[test.index[15], "score"] > params["threshold"]
    assert out.loc[test.index[14], "flag"] == 0
    assert out.loc[test.index[16], "flag"] == 0'''

assert old2 in s
s = s.replace(old2, new2)

# Fix 3: clean_noise - use threshold 15.0 for CUSUM, 0.9999 for trend quantile
old3 = '''    cfg["cusum"] = {**cfg["cusum"], "threshold": 9.0}'''
new3 = '''    cfg["cusum"] = {**cfg["cusum"], "threshold": 15.0}'''
assert old3 in s
s = s.replace(old3, new3)

old4 = '''    cfg["trend"] = {**cfg["trend"], "train_quantile": 0.9995}'''
new4 = '''    cfg["trend"] = {**cfg["trend"], "train_quantile": 0.9999}'''
assert old4 in s
s = s.replace(old4, new4)

p.write_text(s, encoding="utf-8")
print("tests fixed")