import glob, sys
import pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
df = pd.concat(pd.read_csv(f) for f in glob.glob("results/grid_*.csv"))
cols = ["asset","tf","cycle","P","ema","rr","confirmed","levels","is_n","is_win","is_avgR","is_totR","is_pf","oos_n","oos_win","oos_avgR","oos_totR","oos_pf","oos_mdd","oos_perday"]
for a, d in df.groupby("asset"):
    print(f"\n===== {a}: {len(d)} configs | IS>0: {(d.is_totR>0).mean():.0%} | OOS>0: {(d.oos_totR>0).mean():.0%} | both>0: {((d.is_totR>0)&(d.oos_totR>0)).mean():.0%}")
    print("by tf (median avgR IS / OOS):")
    print(d.groupby("tf")[["is_avgR","oos_avgR"]].median().round(3).T.to_string())
    q = d[(d.is_n >= 40) & (d.oos_n >= 15)]
    print("top 8 by IS avgR (n>=40) -> their OOS:")
    print(q.sort_values("is_avgR", ascending=False)[cols].head(8).to_string(index=False))
    print("IS rank-1 per tf:")
    print(q.sort_values("is_avgR", ascending=False).groupby("tf").head(1)[cols].sort_values("tf").to_string(index=False))
