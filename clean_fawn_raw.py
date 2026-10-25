import pandas as pd
from pathlib import Path
d = Path("data/raw_2021_2022/fawn")
for p in sorted(d.glob("*.csv")):
    df = pd.read_csv(p, dtype=str)
    # keep only rows whose Date Time contains a time component
    mask = df["Date Time"].astype(str).str.contains(" ", na=False)
    before = len(df)
    df = df[mask]
    df.to_csv(p, index=False)
    print(p.name, "rows", before, "->", len(df))
print("DONE")
