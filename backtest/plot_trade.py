"""Draws one long trade of the NQ 12:00-22:00 setup the way it looks on the TradingView chart:
NQ (top) with the Goldbach PO3 levels drawn like the "Goldbach PO3 Levels" indicator (RL / RH with red and
green zones, FCL / FCH with the blue CSD zones, EQ), EMA 9/21 bands from 60m, the SMT against ES (bottom),
entry / stop / target as a TradingView long position.
Usage: python3 plot_trade.py "<entry time UTC>" out.png"""
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import gb_scalp as g

P, TF, CYC = 27, 15, 30
# like the indicator with enough "Съседни диапазони" to fill the visible price range
BG = "Europe/Sofia"
# TradingView light theme
UP, DN = "#089981", "#f23645"
BGC, GRID, TXT = "#ffffff", "#f0f3fa", "#131722"
# colors of the Goldbach PO3 Levels indicator
RL_C, RH_C, EQ_C, STEP_C, CSD_C = "#f23645", "#4caf50", "#ff9800", "#2962ff", "#42a5f5"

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
m1 = m.m1.loc[t_entry:]
exit_t = m1[(m1.h >= tp) | (m1.l <= t.stop)].index[0].floor(f"{TF}min")

t0 = m.t[i] - pd.Timedelta(hours=2.5)
t1 = exit_t + pd.Timedelta(hours=1.25)
sel = (m.t >= t0) & (m.t <= t1)
A, B = m.a[sel], m.b[sel]
keys = key[sel]
n = len(A)
x = np.arange(n)
xi = {ts: j for j, ts in enumerate(A.index)}
js = xi[m.t[i]]
je = xi[t_entry]
jx = xi.get(exit_t, n - 1)

hc = m.m1.c.resample("60min").last().dropna()
close_t = A.index + pd.Timedelta(minutes=TF)
ef = pd.Series(g.ema(hc.to_numpy(), 9), index=hc.index + pd.Timedelta(minutes=60)).reindex(close_t, method="ffill").to_numpy()
es = pd.Series(g.ema(hc.to_numpy(), 21), index=hc.index + pd.Timedelta(minutes=60)).reindex(close_t, method="ffill").to_numpy()

plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TXT, "xtick.color": "#787b86", "ytick.color": "#787b86"})
fig, (ax, axb) = plt.subplots(2, 1, figsize=(16, 11), gridspec_kw={"height_ratios": [3.2, 1.45]}, sharex=True)
fig.patch.set_facecolor(BGC)
for a_ in (ax, axb):
    a_.set_facecolor(BGC)
    a_.grid(color=GRID, lw=0.8)
    for s in a_.spines.values():
        s.set_color("#e0e3eb")
    a_.yaxis.tick_right()

XR = n + 16          # right end of the level lines (like extend.both up to the labels)
LX = n + 1.0         # label column (labelShift)

# ── Goldbach PO3 levels, as drawn by the indicator ──
active_low = np.floor(A.c.loc[m.t[i]] / P) * P
active_high = active_low + P
YLO, YHI = t.stop - 22, tp + 22
J0 = int(np.floor((YLO - active_low) / P)) - 1
J1 = int(np.ceil((YHI - active_high) / P)) + 1


def hline(y, col, alpha=0.4, lw=1.0):
    ax.hlines(y, -1, XR, color=col, lw=lw, alpha=alpha, zorder=1)


def label(y, txt, col, size=8.5):
    if YLO + 2 < y < YHI - 2:
        ax.text(LX, y, txt, color=col, fontsize=size, va="center", zorder=5)


def zone(lo_, hi_, col, alpha):
    ax.add_patch(Rectangle((-1, lo_), XR + 1, hi_ - lo_, color=col, alpha=alpha, lw=0, zorder=0))


csd = P / 9
# Every range edge is RH of the range below and RL of the range above: below the active range it is
# drawn as RL (red), above it as RH (green), like the indicator does with its neighbouring ranges.
for j in range(J0, J1 + 1):
    y0 = active_low + j * P
    col, nm = (RL_C, "RL") if j <= 0 else (RH_C, "RH")
    zone(y0 - csd, y0 + csd, col, 0.13)
    for y in (y0 - csd, y0, y0 + csd):
        hline(y, col, 0.35)
    label(y0, f"{nm}: {y0:.2f}" + (f"   PO3: {P}" if j == 0 else ""), col)
for j in range(J0, J1):                      # inner levels of every range
    lo_ = active_low + j * P
    for c_ in (lo_ + P / 3, lo_ + 2 * P / 3):
        zone(c_ - P / 27, c_ + P / 27, CSD_C, 0.13)
    hline(lo_ + P / 2, EQ_C, 0.6)
    label(lo_ + P / 2, f"EQ: {lo_ + P / 2:.2f}", EQ_C)
    for c_, nm in ((lo_ + P / 3, "FCL"), (lo_ + 2 * P / 3, "FCH")):
        hline(c_, STEP_C, 0.5)
        label(c_, f"{nm}: {c_:.2f}" + (f"   Step 3: {P / 3:g}" if nm == "FCL" else ""), STEP_C)
        for y in (c_ - P / 27, c_ + P / 27):        # CSD 1 / CSD 2 lines (labels left out: 1 point apart)
            hline(y, CSD_C, 0.5, 0.8)

# ── EMA bands (60m) ──
ax.plot(x, ef, color=UP, lw=1.4, zorder=2)
ax.plot(x, es, color=UP, lw=1.4, alpha=0.8, zorder=2)
ax.fill_between(x, ef, es, where=ef >= es, color=UP, alpha=0.12, zorder=1)
ax.text(n - 0.5, es[-1] - 3, "EMA бандове 9/21 (60m) – зелени ", color=UP, fontsize=9.5, va="top", ha="right", zorder=6,
        bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.8))


def candles(axx, d):
    for j, (o, h, l, c) in enumerate(d[["o", "h", "l", "c"]].to_numpy()):
        col = UP if c >= o else DN
        axx.vlines(j, l, h, color=col, lw=1.1, zorder=3)
        axx.add_patch(Rectangle((j - 0.33, min(o, c)), 0.66, max(abs(c - o), 0.3), color=col, zorder=3))


def period_span(kk):
    jj = np.flatnonzero(keys == kk)
    return (jj[0] - 0.5, jj[-1] + 0.5) if len(jj) else None


for axx in (ax, axb):
    for kk, a_ in ((k - 1, 0.05), (k, 0.09)):
        sp = period_span(kk)
        if sp:
            axx.axvspan(*sp, color="#787b86", alpha=a_, lw=0, zorder=0)
sp_prev, sp_cur = period_span(k - 1), period_span(k)
ax.text((sp_prev[0] + sp_prev[1]) / 2, 1.005, "предишен\n30m период", transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=8.5, color="#787b86")
ax.text((sp_cur[0] + sp_cur[1]) / 2, 1.005, "сигнален\n30m период", transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=8.5, color="#787b86")

candles(ax, A)
candles(axb, B)

# ── SMT ──
j_prev = np.flatnonzero(keys == k - 1)
j_cur = np.flatnonzero(keys == k)
j_cur = j_cur[j_cur <= js]
for axx, d, nm in ((ax, A, "NQ"), (axb, B, "ES")):
    lows = d.l.to_numpy()
    jp = j_prev[np.argmin(lows[j_prev])]
    jc = j_cur[np.argmin(lows[j_cur])]
    pl, cl = lows[jp], lows[jc]
    axx.hlines(pl, jp, jc + 1, color="#f0b90b", lw=1.4, ls="--", zorder=4)
    axx.plot([jp, jc], [pl, cl], color=UP, lw=2.2, zorder=4)
    took = cl < pl
    yr = (d.h.max() - d.l.min())
    axx.annotate(f"{nm} взема лоуто (sweep) → в RL зоната" if took else f"{nm} НЕ взема лоуто",
                 (jc, cl), (jc - 9, (cl - 14) if axx is ax else (cl - yr * 0.22)), fontsize=10, color=TXT,
                 arrowprops=dict(arrowstyle="->", color=TXT), zorder=6)
ax.text(j_prev[0] - 0.5, A.l.iloc[j_prev].min() + 6, "бичи SMT", color=UP, fontsize=12, fontweight="bold", ha="right", zorder=6)

# ── Position (TradingView long position tool) ──
w = jx - je + 1
ax.add_patch(Rectangle((je - 0.5, t.entry), w, tp - t.entry, color=UP, alpha=0.22, zorder=2))
ax.add_patch(Rectangle((je - 0.5, t.stop), w, t.entry - t.stop, color=DN, alpha=0.22, zorder=2))
for y, col, lab, va in ((tp, UP, f"Take profit 2R: {tp:.2f}  (+{2 * risk:.1f})", "bottom"),
                        (t.entry, "#131722", f"Entry: {t.entry:.2f}", "bottom"),
                        (t.stop, DN, f"Stop loss: {t.stop:.2f}  (−{risk:.1f})", "top")):
    ax.hlines(y, je - 0.5, jx + 0.5, color=col, lw=1.8, zorder=4)
    ax.text(je - 0.3, y + (1.5 if va == "bottom" else -1.5), lab, color=col, fontsize=10.5, va=va, fontweight="bold", zorder=6,
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.8))
ax.annotate("сигнална свещ:\nбича, затваря\nнад нивото", (js, A.h.iloc[js]), (js - 7.5, A.h.iloc[js] + 30), fontsize=9.5, color=TXT,
            arrowprops=dict(arrowstyle="->", color=TXT), zorder=6)
ax.plot(jx, tp, marker="*", color="#ffb300", ms=17, zorder=7, mec="#131722", mew=0.5)

chk = ("ПЕРФЕКТЕН ЛОНГ – чеклист\n"
       "✓ 12:00–22:00 българско време\n"
       "✓ EMA 9/21 (60m) зелени\n"
       f"✓ Лоуто на 30m периода в зона RL ±{P / 9:g}\n"
       "✓ Бичи SMT: NQ взема лоуто, ES не\n"
       "✓ Сигналната свещ затваря над нивото\n"
       "→ Вход на следващата свещ\n"
       "→ SL под лоуто − 0.5   → TP = 2R")
axb.text(0.635, 0.95, chk, transform=axb.transAxes, va="top", fontsize=10, zorder=8,
        bbox=dict(boxstyle="round,pad=0.6", fc="white", ec="#d1d4dc"))

ticks = x[::4]
axb.set_xticks(ticks)
axb.set_xticklabels([A.index[j].tz_convert(BG).strftime("%H:%M") for j in ticks])
d0 = m.t[i].tz_convert(BG).strftime("%d.%m.%Y")
fig.suptitle(f"NQ 15m – лонг: Goldbach PO3 {P} + SMT + EMA бандове   ({d0}, време: България)", x=0.01, ha="left",
             fontsize=14, fontweight="bold", color=TXT)
axb.set_title("ES 15m (SMT символ)", color=TXT, fontsize=11, loc="left")
ax.set_ylim(YLO, YHI)
ax.set_xlim(-1, XR)
fig.text(0.01, 0.005, "Реална сделка от бектеста. Данни: QQQ/SPY перпетюъли от Binance, мащабирани към цените на NQ/ES.",
         color="#787b86", fontsize=9)
plt.tight_layout(rect=(0, 0.02, 1, 0.97))
plt.savefig(out, dpi=110, facecolor=BGC)
print(out, "exit", exit_t, "R", round(t.R, 2), "active range", active_low, active_high, "level", lvl)
