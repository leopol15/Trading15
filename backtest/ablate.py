"""For a fixed setup per asset: full strategy vs. without each confirmation, with and without costs,
over the whole period, plus how many of the neighbouring settings are profitable."""
import itertools
import pandas as pd
import gb_scalp as g
pd.set_option("display.width", 250)
SETUPS = {  # asset: tf, cycle, P, ema, rr, confirmed, levels
    "NQ":   (15, 30, 27, (9, 21, 60), 2.0, True, "edge,step,eq"),
    "ES":   (15, 30, 9, (9, 21, 60), 2.0, True, "edge,step,eq"),
    "GOLD": (15, 90, 243, (9, 21, 60), 2.0, True, "edge,step,eq"),
    "BTC":  (15, 30, 6561, (9, 21, 60), 2.0, True, "edge,step,eq"),
}
rows = []
for a, (tf, cyc, P, e, rr, conf, kinds) in SETUPS.items():
    m = g.Market(a, tf)
    days = (m.t[-1] - m.t[0]).days
    for name, kw in [("ALL 3 confirmations", {}), ("no SMT", dict(use_smt=False)), ("no levels", dict(use_lvl=False)),
                     ("no EMA bands", dict(use_ema=False)), ("only candle (none)", dict(use_smt=False, use_lvl=False, use_ema=False)),
                     ("ALL 3, zero costs", dict(cost_mult=0))]:
        s = g.stats(g.run(m, P, cyc, e, rr, kinds=kinds, confirmed=conf, **kw), days)
        rows.append(dict(asset=a, variant=name, **s))
    # neighbourhood on this tf: all P, rr, both modes, with HTF bands
    tot = []
    for P2, rr2, c2 in itertools.product(g.PO3[a], [1.0, 1.5, 2.0, 3.0], [False, True]):
        tot.append(g.stats(g.run(m, P2, cyc, e, rr2, kinds=kinds, confirmed=c2), days)["avgR"])
    tot = pd.Series(tot)
    print(a, f"neighbourhood: {len(tot)} configs, profitable {(tot>0).mean():.0%}, median avgR {tot.median():.3f}")
print(pd.DataFrame(rows).to_string(index=False))
