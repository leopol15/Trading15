"""Draws one long trade of the NQ 12:00-22:00 setup: NQ (top) and ES (bottom), Goldbach level zone,
SMT, EMA bands from 60m, entry / stop / target. Usage: python3 plot_trade.py "<entry time UTC>" out.png"""
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import gb_scalp as g

P, TF, CYC = 27, 15, 30
BG = "Europe/Sofia"
UP, DN = "#26a69a", "#ef5350"
BGC, GRID, TXT = "#131722", "#1e2230", "#d1d4dc"

t_entry = pd.Timestamp(sys.argv[1], tz="UTC")
out = sys.argv[2]

m = g.Market("NQ", TF, "bg", bg_start=720)
tr = g.run(m, P, CYC, (9, 21, 60), 2.0, confirmed=True, max_span=10**6)
t = tr[tr.time == t_entry].iloc[0]
bear, bull, rh, rl, last, key = m.smt(CYC)
i = m.t.get_loc(t_entry) - 1                     # signal bar
k = key[i]
lvl = g.level_hit(np.array([rl[i]]), P, "edge,step,eq")[0]
risk = t.entry - t.stop
tp = t.entry + 2 * risk
# exit time on 1m bars
m1 = m.m1.loc[t_entry:]
hit = m1[(m1.h >= tp) | (m1.l <= t.stop)].index[0]
exit_t = hit.floor(f"{TF}min")

# window to draw
t0 = m.t[i] - pd.Timedelta(hours=5)
t1 = exit_t + pd.Timedelta(hours=1.5)
sel = (m.t >= t0) & (m.t <= t1)
A, B = m.a[sel], m.b[sel]
keys = key[sel]
x = np.arange(len(A))
xi = {ts: j for j, ts in enumerate(A.index)}

# EMA bands from the 60m chart (closed candles only)
hc = m.m1.c.resample("60min").last().dropna()
ef = pd.Series(g.ema(hc.to_numpy(), 9), index=hc.index + pd.Timedelta(minutes=60))
es = pd.Series(g.ema(hc.to_numpy(), 21), index=hc.index + pd.Timedelta(minutes=60))
close_t = A.index + pd.Timedelta(minutes=TF)
ef = ef.reindex(close_t, method="ffill").to_numpy()
es = es.reindex(close_t, method="ffill").to_numpy()

plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TXT, "axes.labelcolor": TXT,
                     "xtick.color": TXT, "ytick.color": TXT})
fig, (ax, axb) = plt.subplots(2, 1, figsize=(16, 10), gridspec_kw={"height_ratios": [3, 1.3]}, sharex=True)
fig.patch.set_facecolor(BGC)
for a_ in (ax, axb):
    a_.set_facecolor(BGC)
    a_.grid(color=GRID, lw=0.6)
    for s in a_.spines.values():
        s.set_color(GRID)
    a_.yaxis.tick_right()


def candles(axx, d):
    for j, (o, h, l, c) in enumerate(d[["o", "h", "l", "c"]].to_numpy()):
        col = UP if c >= o else DN
        axx.vlines(j, l, h, color=col, lw=1)
        axx.add_patch(Rectangle((j - 0.32, min(o, c)), 0.64, max(abs(c - o), 0.3), color=col))


# 30m periods: shade the signal period and the one before
def period_span(kk):
    js = np.flatnonzero(keys == kk)
    return (js[0] - 0.5, js[-1] + 0.5) if len(js) else None


for axx in (ax, axb):
    for kk, a_ in ((k - 1, 0.05), (k, 0.09)):
        sp = period_span(kk)
        if sp:
            axx.axvspan(*sp, color="white", alpha=a_, lw=0)

# EMA bands
ax.plot(x, ef, color=UP, lw=1.3)
ax.plot(x, es, color=UP, lw=1.3, alpha=0.8)
ax.fill_between(x, ef, es, where=ef >= es, color=UP, alpha=0.18, label="EMA 9/21 (60m) – зелени")

candles(ax, A)
candles(axb, B)

# Goldbach levels: faint grid of the PO3 27 levels, the touched one with its zone
lo, hi = A.l.min() - 15, A.h.max() + 15
base = np.floor(lo / P) * P
names = {0.0: "RL/RH", 9.0: "FCL", 13.5: "EQ", 18.0: "FCH"}
v = base
while v < hi + P:
    if lo < v < hi and abs(v - lvl) > 0.1:
        ax.axhline(v, color="#5d6b8a", lw=0.6, alpha=0.35)
    v += P
off = round((lvl - np.floor(lvl / P) * P) * 2) / 2
tol = P / 9 if off in (0.0, 27.0) else P / 27
lname = names.get(off % 27, "RL/RH")
ax.axhspan(lvl - tol, lvl + tol, color="#2962ff", alpha=0.22)
ax.axhline(lvl, color="#2962ff", lw=1.6)
ax.text(len(A) + 0.8, lvl - tol - 4, f"Goldbach {lname} (PO3 27): {lvl:.1f}\nзона ±{tol:.0f} пункта", color="#82a6ff", fontsize=10, va="top")

# SMT: previous period low of each symbol and what the current period did
js_prev, js_cur = np.flatnonzero(keys == k - 1), np.flatnonzero(keys == k)
js_cur = js_cur[js_cur <= xi[m.t[i]]]
for axx, d, nm in ((ax, A, "NQ"), (axb, B, "ES")):
    pl = d.l.iloc[js_prev].min()
    jp = js_prev[np.argmin(d.l.iloc[js_prev].to_numpy())]
    cl = d.l.iloc[js_cur].min()
    jc = js_cur[np.argmin(d.l.iloc[js_cur].to_numpy())]
    took = cl < pl
    axx.hlines(pl, jp, jc + 1.5, color="#f0b90b", lw=1.2, ls="--")
    axx.plot([jp, jc], [pl, cl], color=UP, lw=2)
    axx.text(jp - 0.6, pl, "предишен 30m лоу", color="#f0b90b", fontsize=9, va="center", ha="right",
             bbox=dict(boxstyle="round,pad=0.2", fc=BGC, ec="none"))
    txt = f"{nm} взема лоуто (sweep)" if took else f"{nm} НЕ взема лоуто"
    axx.annotate(txt, (jc, cl), (jc + 1.2, cl - (hi - lo) * (0.06 if axx is ax else 0.0) - (0 if axx is ax else (B.h.max() - B.l.min()) * 0.12)),
                 color=TXT, fontsize=10, arrowprops=dict(arrowstyle="->", color=TXT), va="top")
ax.text(js_cur[0] - 0.4, hi - 2, "бичи SMT", color=UP, fontsize=12, fontweight="bold", va="top")

# Position: entry, stop, target
je, jx = xi[t_entry], xi.get(exit_t, len(A) - 1)
ax.add_patch(Rectangle((je - 0.5, t.entry), jx - je + 1, tp - t.entry, color=UP, alpha=0.20))
ax.add_patch(Rectangle((je - 0.5, t.stop), jx - je + 1, t.entry - t.stop, color=DN, alpha=0.22))
for y, col, lab in ((tp, UP, f"Take profit 2R: {tp:.1f}  (+{2 * risk:.1f} т.)"),
                    (t.entry, "#ffffff", f"Entry: {t.entry:.1f}"),
                    (t.stop, DN, f"Stop loss: {t.stop:.1f}  (−{risk:.1f} т.)")):
    ax.hlines(y, je - 0.5, jx + 0.5, color=col, lw=1.6)
    ax.hlines(y, jx + 0.5, len(A) + 0.5, color=col, lw=0.8, ls=":")
    ax.text(len(A) + 0.8, y, lab, color=col, fontsize=11, va="center", fontweight="bold")
ax.annotate("ВХОД", (je, t.entry), (je - 3.5, t.entry + (tp - t.entry) * 0.55), color="white", fontsize=11, fontweight="bold",
            arrowprops=dict(arrowstyle="-|>", color="white", lw=1.5))
ax.annotate("сигнална свещ: бича,\nзатваря над нивото", (i - xi[A.index[0]] if False else xi[m.t[i]], A.c.loc[m.t[i]]),
            (xi[m.t[i]] - 9, lvl + (tp - lvl) * 0.95), color=TXT, fontsize=9.5, arrowprops=dict(arrowstyle="->", color=TXT))
ax.plot(jx, tp, marker="*", color="#ffd54f", ms=16)

# Checklist
chk = ("ПЕРФЕКТЕН ЛОНГ – чеклист\n"
       "✓ 12:00–22:00 българско време\n"
       "✓ EMA 9/21 от 60m са зелени\n"
       f"✓ Лоуто на 30m периода е в зона {lname}\n"
       "✓ Бичи SMT: NQ и ES се разминават\n"
       "✓ Свещта затваря над нивото (бича)\n"
       "→ Вход на следващата свещ\n"
       f"→ SL под лоуто − 0.5   → TP = 2R")
ax.text(0.01, 0.98, chk, transform=ax.transAxes, va="top", fontsize=10.5, family="DejaVu Sans",
        bbox=dict(boxstyle="round,pad=0.6", fc="#1e2230", ec="#2a2e39"))

# x labels in Bulgarian time
ticks = x[::4]
axb.set_xticks(ticks)
axb.set_xticklabels([A.index[j].tz_convert(BG).strftime("%H:%M") for j in ticks])
d0 = m.t[i].tz_convert(BG).strftime("%d.%m.%Y")
ax.set_title(f"NQ 15m – лонг по стратегията Goldbach + SMT + EMA бандове   ({d0}, време: България)",
             color=TXT, fontsize=14, loc="left", fontweight="bold")
axb.set_title("ES 15m (SMT символ)", color=TXT, fontsize=11, loc="left")
ax.set_ylim(min(lo, t.stop - 10), max(hi, tp + 10))
ax.set_xlim(-1, len(A) + 14)
fig.text(0.01, 0.005, "Реална сделка от бектеста. Данни: QQQ/SPY перпетюъли от Binance, мащабирани към цените на NQ/ES.",
         color="#787b86", fontsize=9)
plt.tight_layout(rect=(0, 0.02, 1, 1))
plt.savefig(out, dpi=110, facecolor=BGC)
print(out, "exit", exit_t, "R", t.R)
