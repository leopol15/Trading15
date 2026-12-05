"""Default setup with the 08:00-22:00 Bulgarian time window (open and close inside it, same day),
compared with the NY cash session. Time exit: 4h cap, or none (only TP / SL / 22:00)."""
import itertools
import pandas as pd
import gb_scalp as g
pd.set_option("display.width", 250)
AUTO_P = {"NQ": 27, "ES": 9, "GOLD": 243, "BTC": 6561}
rows, nb = [], []
for a in g.ASSETS:
    for tf in [1, 3, 5, 15]:
        for sess in (["rth"] if a in ("NQ", "ES") else []) + ["bg"]:
            m = g.Market(a, tf, sess)
            t0, t1 = m.t[0], m.t[-1]
            split = t0 + (t1 - t0) * 0.65
            for span_name, span in (("4h", 240), ("до 22ч", 10**6)):
                if sess == "rth" and span_name != "4h":
                    continue
                tr = g.run(m, AUTO_P[a], 30, (9, 21, 60), 2.0, confirmed=True, max_span=span)
                r = dict(asset=a, tf=tf, session=sess, timeexit=span_name)
                for tag, x, d in (("", tr, (t1 - t0).days), ("IS_", tr[tr.time < split], (split - t0).days), ("OOS_", tr[tr.time >= split], (t1 - split).days)):
                    s = g.stats(x, d)
                    if tag:
                        r[tag + "avgR"] = s["avgR"]; r[tag + "n"] = s["n"]
                    else:
                        r.update(s)
                rows.append(r)
            if sess == "bg":
                res = []
                for P, rr, c, cyc, e in itertools.product(g.PO3[a], [1.5, 2, 3], [False, True], [10, 30, 90], [(9, 21, 0), (9, 21, 60)]):
                    if cyc < tf or cyc % tf:
                        continue
                    res.append(g.stats(g.run(m, P, cyc, e, rr, confirmed=c, max_span=10**6), 1)["avgR"])
                res = pd.Series(res).dropna()
                nb.append(dict(asset=a, tf=tf, configs=len(res), profitable=f"{(res > 0).mean():.0%}", median_avgR=round(res.median(), 3)))
print(pd.DataFrame(rows).to_string(index=False))
print()
print(pd.DataFrame(nb).to_string(index=False))
