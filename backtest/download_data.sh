#!/usr/bin/env bash
# Downloads Binance USD-M perpetual 1m klines and builds data/<SYMBOL>.pkl for gb_scalp.py
set -euo pipefail
OUT="${GB_DATA:-data}"; mkdir -p "$OUT"; cd "$OUT"
months() { for y in 2026; do for m in 01 02 03 04 05 06 07 08 09 10 11; do echo "$y-$m"; done; done; }
for s in QQQUSDT SPYUSDT XAUUSDT XAGUSDT BTCUSDT ETHUSDT; do
  for mo in $(months); do
    f="$s-1m-$mo.zip"; [ -f "$f" ] || curl -s -f -O "https://data.binance.vision/data/futures/um/monthly/klines/$s/1m/$f" || true
  done
done
python3 - <<'PY'
import pandas as pd, glob, zipfile
for s in ["QQQUSDT","SPYUSDT","XAUUSDT","XAGUSDT","BTCUSDT","ETHUSDT"]:
    dfs=[]
    for f in sorted(glob.glob(f"{s}-1m-*.zip")):
        z=zipfile.ZipFile(f); d=pd.read_csv(z.open(z.namelist()[0]),header=None)
        if not str(d.iloc[0,0]).isdigit(): d=d.iloc[1:]
        d=d.iloc[:,:6]; d.columns=["t","o","h","l","c","v"]; dfs.append(d.astype(float))
    d=pd.concat(dfs); d["t"]=pd.to_datetime(d.t.astype("int64"),unit="ms",utc=True)
    d.drop_duplicates("t").set_index("t").sort_index().to_pickle(f"{s}.pkl")
    print(s, len(d))
PY
