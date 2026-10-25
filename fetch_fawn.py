import requests
from pathlib import Path
base = "https://fawn.ifas.ufl.edu/data/fawnpub/15_minute_obs/BY_STATION/Okahumpka_303/"
out = Path("data/raw_2021_2022/fawn")
out.mkdir(parents=True, exist_ok=True)
for y in ["2021","2022"]:
    url = base + y + ".csv"
    print("downloading", url)
    r = requests.get(url, stream=True, timeout=120)
    r.raise_for_status()
    p = out/(y+".csv")
    with open(p, "wb") as f:
        for chunk in r.iter_content(chunk_size=1<<20):
            f.write(chunk)
    print("saved", p, p.stat().st_size)
print("DONE")
