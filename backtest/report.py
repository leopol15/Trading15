"""Default setup of the Pine strategy on all four markets and all chart timeframes, IS / OOS."""
import pandas as pd
import gb_scalp as g
AUTO_P = {"NQ": 27, "ES": 9, "GOLD": 243, "BTC": 6561}
rows = []
for a in g.ASSETS:
    for tf in [1, 3, 5, 15]:
        m = g.Market(a, tf)
        t0, t1 = m.t[0], m.t[-1]
        split = t0 + (t1 - t0) * 0.65
        tr = g.run(m, AUTO_P[a], 30, (9, 21, 60), 2.0, confirmed=True)
        for tag, x, d in (("all", tr, (t1 - t0).days), ("IS", tr[tr.time < split], (split - t0).days), ("OOS", tr[tr.time >= split], (t1 - split).days)):
            rows.append(dict(asset=a, tf=f"{tf}m", part=tag, **g.stats(x, d)))
df = pd.DataFrame(rows)
print(df.to_string(index=False))
