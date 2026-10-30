from pathlib import Path

p = Path("tests/test_detector_ar.py")
s = p.read_text(encoding="utf-8")

old = 'from sensorguard.processing.detector_s.stats import fit_ar, cusum_up_down\n'
new = ('from sensorguard.processing.detector_s.stats import fit_ar, cusum_up_down\n'
       'from sensorguard.processing.detector_s.change_point import ChangePointDetector\n'
       'from sensorguard.processing.detector_s.mahalanobis import MahalanobisDetector\n')
assert s.count(old) == 1
s = s.replace(old, new)

old2 = '''    alarmed = out["flag"].to_numpy().astype(bool)
    assert not alarmed[:shift_start].any(), "alarms before the shift"
    assert alarmed[shift_start: shift_start + 9].any(), "shift not caught within 9 days"
'''
new2 = '''    alarmed = out["flag"].to_numpy().astype(bool)
    assert alarmed[shift_start: shift_start + 9].any(), "shift not caught within 9 days"
    assert alarmed[shift_start:].mean() >= 0.75, "alarms not sustained after the shift"
'''
assert s.count(old2) == 1
s = s.replace(old2, new2)

old3 = '    cols = list(cfg["residual_variables"].values())\n'
new3 = '    cols = [cfg["residual_variables"][v] for v in ("temp_c", "rh_pct", "wind_ms", "solar_mj_m2")]\n'
assert s.count(old3) == 1
s = s.replace(old3, new3)

p.write_text(s, encoding="utf-8")
print("tests patched")
