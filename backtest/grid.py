"""Parameter grid per asset with an in-sample / out-of-sample split (last 35% of the dates is OOS)."""
import sys
import itertools
import numpy as np
import pandas as pd
import gb_scalp as g

TFS = [1, 3, 5, 15]
CYCLES = [3, 10, 30, 90]
EMAS = [(9, 21, 0), (21, 55, 0), (9, 21, 60)]
RRS = [1.0, 1.5, 2.0, 3.0]
OOS_FRAC = 0.35


def main(assets):
    rows = []
    for a in assets:
        for tf in TFS:
            m = g.Market(a, tf)
            t0, t1 = m.t[0], m.t[-1]
            split = t0 + (t1 - t0) * (1 - OOS_FRAC)
            d_is = (split - t0).days
            d_oos = (t1 - split).days
            for cyc in CYCLES:
                if cyc < tf or cyc % tf:
                    continue
                for P, e, rr, conf, kinds in itertools.product(g.PO3[a], EMAS, RRS, [False, True], ["edge,step,eq", "edge"]):
                    tr = g.run(m, P, cyc, e, rr, kinds=kinds, confirmed=conf)
                    tis, tos = tr[tr.time < split], tr[tr.time >= split]
                    r = dict(asset=a, tf=tf, cycle=cyc, P=P, ema=f"{e[0]}/{e[1]}" + (f"@{e[2]}m" if e[2] else ""),
                             rr=rr, confirmed=conf, levels=kinds)
                    for tag, x, d in (("is", tis, d_is), ("oos", tos, d_oos)):
                        for kk, v in g.stats(x, d).items():
                            r[f"{tag}_{kk}"] = v
                    rows.append(r)
            print(a, tf, "done", file=sys.stderr, flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(f"results/grid_{'_'.join(assets)}.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or list(g.ASSETS))
