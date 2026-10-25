from pathlib import Path
from sensorguard.data.stations import fetch_kansas_daily, fetch_azmet_daily
from sensorguard.data.power import fetch_power_daily

base = Path("data/raw_2021_2022")
stations_dir = base/"stations"
power_dir = base/"power"

print("Kansas...")
k = fetch_kansas_daily("Manhattan", "2021-01-01", "2022-12-31", cache_dir=stations_dir)
print("Kansas rows", len(k), k.index.min(), k.index.max())

print("AZMET...")
a = fetch_azmet_daily("az09", "2021-01-01", "2022-12-31", cache_dir=stations_dir)
print("AZMET rows", len(a), a.index.min(), a.index.max())

sites = {
 "fawn": (28.682, -81.886),
 "azmet": (32.480, -109.930),
 "kansas": (39.209, -96.592),
}
for name,(lat,lon) in sites.items():
    print("POWER", name)
    p = fetch_power_daily(lat, lon, "2021-01-01", "2022-12-31", cache_dir=power_dir)
    print("POWER rows", len(p), p.index.min(), p.index.max())
print("DONE")
