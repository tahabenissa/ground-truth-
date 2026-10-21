"""Nettoyage des données météo. Usage: python3 clean.py <dossier data/raw> <dossier sortie>"""
import sys, json, glob, os
import pandas as pd, numpy as np

RAW, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
COLS = ["date", "temp_c", "rh_pct", "wind_ms", "precip_mm", "solar_mj_m2"]

# ---------- 1. FAWN (15 min, Floride) ----------
f = pd.concat([pd.read_csv(p) for p in sorted(glob.glob(f"{RAW}/fawn/*.csv"))])
f["Date Time"] = pd.to_datetime(f["Date Time"])
f = f.drop_duplicates().sort_values("Date Time").set_index("Date Time")
f = f.drop(columns="Station ID")

# valeurs impossibles -> NaN (capteur en panne : HR = 0 %, point de rosée absurde)
bad_rh = f["Relative Humidity (%)"] <= 1
f.loc[bad_rh, ["Relative Humidity (%)", "Dew Point Temp (C)"]] = np.nan
f.loc[f["Dew Point Temp (C)"] < -10, "Dew Point Temp (C)"] = np.nan
f.loc[f["Temp @ 2m (C)"] < f["Dew Point Temp (C)"], "Dew Point Temp (C)"] = np.nan

# grille 15 min complète (révèle les trous), interpolation des trous courts (<= 1 h)
f = f.reindex(pd.date_range("2023-01-01", "2024-12-31 23:45", freq="15min"))
for c in f.columns:
    if c != "Rainfall Amount (in)":                      # pluie : jamais interpolée
        f[c] = f[c].interpolate(limit=4, limit_area="inside")

# unités : pouces -> mm, mph -> m/s
f["precip_mm"] = f["Rainfall Amount (in)"] * 25.4
f["wind_ms"] = f["Wind Speed (mph)"] * 0.44704
f["temp_c"] = f["Temp @ 2m (C)"]
f["rh_pct"] = f["Relative Humidity (%)"]
f["solar_w"] = f["Solar Radiation (w/m2)"]
f.index.name = "datetime"
f[["temp_c", "rh_pct", "wind_ms", "precip_mm", "solar_w"]].round(3).to_csv(f"{OUT}/fawn_15min_clean.csv")

# agrégation journalière (jour valide si >= 80 % des mesures)
g = f.resample("D")
d = pd.DataFrame({
    "temp_c": g["temp_c"].mean(), "rh_pct": g["rh_pct"].mean(), "wind_ms": g["wind_ms"].mean(),
    "precip_mm": g["precip_mm"].sum(min_count=1),
    "solar_mj_m2": g["solar_w"].mean() * 0.0864,         # W/m2 moyen -> MJ/m2/jour
})
ok = g["temp_c"].count() >= 0.8 * 96
d.loc[~ok, :] = np.nan
d.index.name = "date"
d.round(3).reset_index().to_csv(f"{OUT}/fawn_daily_clean.csv", index=False)

# ---------- 2. Kansas Mesonet (journalier) ----------
k = pd.read_csv(glob.glob(f"{RAW}/stations/kansas_*.csv")[0], parse_dates=["TIMESTAMP"])
k = k.drop_duplicates("TIMESTAMP").sort_values("TIMESTAMP").set_index("TIMESTAMP")
k = k.reindex(pd.date_range(k.index.min(), k.index.max(), freq="D"))
for c in ["TEMP2MAVG", "RELHUM2MAVG"]:
    k[c] = k[c].interpolate(limit=2, limit_area="inside")  # trou isolé de 1 jour
kk = pd.DataFrame({"temp_c": k["TEMP2MAVG"], "rh_pct": k["RELHUM2MAVG"], "wind_ms": k["WSPD2MAVG"],
                   "precip_mm": k["PRECIP"], "solar_mj_m2": k["SRAVG"] * 0.0864})  # W/m2 -> MJ/m2/j
kk.index.name = "date"
kk.round(3).reset_index().to_csv(f"{OUT}/kansas_daily_clean.csv", index=False)

# ---------- 3. AZMET (journalier) ----------
a = pd.read_csv(glob.glob(f"{RAW}/stations/azmet_*.csv")[0], parse_dates=["datetime"])
a = a.drop_duplicates("datetime").sort_values("datetime")
aa = a.rename(columns={"datetime": "date", "temp_air_meanC": "temp_c", "relative_humidity_mean": "rh_pct",
                       "wind_spd_mean_mps": "wind_ms", "precip_total_mm": "precip_mm", "sol_rad_total": "solar_mj_m2"})
aa[COLS].to_csv(f"{OUT}/azmet_daily_clean.csv", index=False)

# ---------- 4. NASA POWER (JSON -> CSV) ----------
ren = {"T2M": "temp_c", "RH2M": "rh_pct", "WS2M": "wind_ms", "PRECTOTCORR": "precip_mm", "ALLSKY_SFC_SW_DWN": "solar_mj_m2"}
for p in sorted(glob.glob(f"{RAW}/power/power_*_20230101_20241231.json")):   # le fichier janv. 2024 est un doublon -> ignoré
    j = json.load(open(p))
    df = pd.DataFrame(j["properties"]["parameter"]).rename(columns=ren)
    df = df.replace(-999, np.nan)
    df.index = pd.to_datetime(df.index, format="%Y%m%d"); df.index.name = "date"
    lon, lat = j["geometry"]["coordinates"][:2]
    df[list(ren.values())].reset_index().to_csv(f"{OUT}/power_{lat}_{lon}_daily_clean.csv", index=False)
print("OK ->", sorted(os.listdir(OUT)))
