"""NQ with entries and exits only 12:00-22:00 Bulgarian time (flat by 22:00), against 08:00-22:00 and NY cash."""
import itertools
import pandas as pd
import gb_scalp as g
pd.set_option("display.width", 250)
rows, nb = [], []
for tf in [1, 3, 5, 15]:
    for name, kw in (("12-22 BG", dict(sess="bg", bg_start=720)), ("08-22 BG", dict(sess="bg")), ("NY cash", dict(sess="rth"))):
        m = g.Market("NQ", tf, **kw)
        t0, t1 = m.t[0], m.t[-1]
        split = t0 + (t1 - t0) * 0.65
        tr = g.run(m, 27, 30, (9, 21, 60), 2.0, confirmed=True, max_span=10**6 if kw["sess"] == "bg" else 240)
        r = dict(tf=tf, window=name)
        r.update(g.stats(tr, (t1 - t0).days))
        for tag, x in (("IS", tr[tr.time < split]), ("OOS", tr[tr.time >= split])):
            s = g.stats(x, 1)
            r[f"{tag}_n"], r[f"{tag}_avgR"], r[f"{tag}_totR"] = s["n"], s["avgR"], s["totR"]
        # monthly consistency
        mo = tr.groupby(tr.time.dt.tz_convert("UTC").dt.strftime("%Y-%m")).R.sum()
        r["months+"] = f"{(mo > 0).sum()}/{len(mo)}"
        rows.append(r)
        if name == "12-22 BG":
            res = []
            for P, rr, c, cyc, e in itertools.product(g.PO3["NQ"], [1.5, 2, 3], [False, True], [10, 30, 90], [(9, 21, 0), (9, 21, 60), (21, 55, 0)]):
                if cyc < tf or cyc % tf:
                    continue
                res.append(g.stats(g.run(m, P, cyc, e, rr, confirmed=c, max_span=10**6), 1)["avgR"])
            res = pd.Series(res).dropna()
            nb.append(dict(tf=tf, configs=len(res), profitable=f"{(res > 0).mean():.0%}", median_avgR=round(res.median(), 3)))
            if tf in (5, 15):
                h = tr.time.dt.tz_convert("Europe/Sofia").dt.hour
                print(f"tf {tf} 12-22 by entry hour, IS / OOS:")
                print(pd.DataFrame({"IS": tr[tr.time < split].groupby(h).R.mean().round(2), "OOS": tr[tr.time >= split].groupby(h).R.mean().round(2), "n": tr.groupby(h).R.size()}).T.to_string())
print(pd.DataFrame(rows).to_string(index=False))
print()
print(pd.DataFrame(nb).to_string(index=False))
