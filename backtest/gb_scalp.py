"""Backtest of the Goldbach + SMT + EMA band scalp strategy.

Short: the period high reaches a Goldbach PO3 level zone, a bearish SMT forms against the
correlated symbol, the EMA bands are red, and the bar closes back below the level.
Long is the mirror image. Entry on the next bar's open, stop beyond the swept extreme,
target a fixed multiple of risk. Exits are resolved on 1-minute bars (stop first when a
bar touches both). Costs are subtracted from every trade.

Data: Binance USD-M perpetual 1m klines (data.binance.vision), see download_data.sh.
NQ and ES are proxied by QQQUSDT and SPYUSDT scaled to futures prices; gold by XAUUSDT,
silver by XAGUSDT, BTC by BTCUSDT, ETH by ETHUSDT.
"""
import os
import sys
import itertools
import numpy as np
import pandas as pd

DATA = os.environ.get("GB_DATA", "data")
NY = "America/New_York"

# name: (symbol, smt symbol, price scale, scale of smt symbol, round-trip cost in price units or fraction, session)
ASSETS = {
    "NQ":   ("QQQUSDT", "SPYUSDT", 41.2, 10.05, 1.0, "rth"),
    "ES":   ("SPYUSDT", "QQQUSDT", 10.05, 41.2, 0.5, "rth"),
    "GOLD": ("XAUUSDT", "XAGUSDT", 1.0, 1.0, 0.40, "fx"),
    "BTC":  ("BTCUSDT", "ETHUSDT", 1.0, 1.0, 0.0008, "all"),  # 0.08% of price
}
PO3 = {"NQ": [27, 81, 243, 729], "ES": [9, 27, 81, 243], "GOLD": [9, 27, 81, 243], "BTC": [243, 729, 2187, 6561]}


def load(sym, scale):
    d = pd.read_pickle(f"{DATA}/{sym}.pkl")[["o", "h", "l", "c"]] * scale
    return d


def resample(d, tf):
    if tf == 1:
        return d
    r = d.resample(f"{tf}min", label="left", closed="left")
    return pd.DataFrame({"o": r.o.first(), "h": r.h.max(), "l": r.l.min(), "c": r.c.last()}).dropna()


def minutes(idx):
    return ((idx - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta("1min")).to_numpy()


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


class Market:
    """Chart-timeframe bars of both symbols on one index, plus the 1m bars for exits."""

    def __init__(self, name, tf, sess=None, bg_start=480, bg_end=1320):
        sym, ref, sc, scr, cost, sess0 = ASSETS[name]
        sess = sess or sess0
        self.name, self.tf, self.sess = name, tf, sess
        self.bg_start, self.bg_end = bg_start, bg_end
        a1 = load(sym, sc)
        b1 = load(ref, scr)
        self.m1 = a1
        a = resample(a1, tf)
        b = resample(b1, tf)
        idx = a.index.intersection(b.index)
        self.a, self.b = a.loc[idx], b.loc[idx]
        self.t = idx
        ny = idx.tz_convert(NY)
        self.nymin = ((ny.tz_localize(None) - pd.Timestamp("1970-01-01")) // pd.Timedelta("1min")).to_numpy()
        self.hm = (ny.hour * 60 + ny.minute).to_numpy()
        self.dow = ny.dayofweek.to_numpy()
        # Bulgarian time of each bar's close (= entry time of a signal on that bar)
        bg = (idx + pd.Timedelta(minutes=tf)).tz_convert("Europe/Sofia")
        self.bg_entry = (bg.hour * 60 + bg.minute).to_numpy()
        self.bg_dow = bg.dayofweek.to_numpy()
        self.cost_abs = cost if cost >= 0.01 else None
        self.cost_frac = cost if cost < 0.01 else None
        self.m1t = minutes(a1.index)
        self.m1o, self.m1h, self.m1l, self.m1c = (a1[k].to_numpy() for k in "ohlc")
        self._cache = {}

    def tradable(self):
        hm, dow = self.hm, self.dow
        if self.sess == "bg":  # entries bg_start-bg_end Bulgarian time (default 08:00-22:00), Mon-Fri
            return (self.bg_dow < 5) & (self.bg_entry >= self.bg_start) & (self.bg_entry < self.bg_end)
        if self.sess == "rth":  # NY cash session, entries until 15:45
            return (dow < 5) & (hm >= 570) & (hm < 945)
        if self.sess == "fx":  # no weekend, no 17:00-18:00 NY break
            wk = (dow == 5) | ((dow == 4) & (hm >= 1020)) | ((dow == 6) & (hm < 1080))
            return ~wk & ~((hm >= 1020) & (hm < 1080))
        return np.ones(len(hm), bool)

    def ema_dir(self, fast, slow, htf=0):
        """+1 green (fast EMA above slow), -1 red. With htf (minutes) the bands come from that
        timeframe's completed candles only."""
        k = ("ema", fast, slow, htf)
        if k not in self._cache:
            if htf and htf > self.tf:
                hc = self.m1.c.resample(f"{htf}min", label="left", closed="left").last().dropna()
                d = pd.Series(np.sign(ema(hc.to_numpy(), fast) - ema(hc.to_numpy(), slow)),
                              index=hc.index + pd.Timedelta(minutes=htf))
                close_t = self.t + pd.Timedelta(minutes=self.tf)
                self._cache[k] = d.reindex(close_t, method="ffill").fillna(0).to_numpy()
            else:
                c = self.a.c.to_numpy()
                self._cache[k] = np.sign(ema(c, fast) - ema(c, slow))
        return self._cache[k]

    def smt(self, cycle):
        """Per bar: running high/low of the current cycle period and the previous period's high/low,
        for both symbols, plus whether this bar is the last one of its period (confirmed SMT)."""
        k = ("smt", cycle)
        if k in self._cache:
            return self._cache[k]
        anchor = 60 if cycle == 90 else 0  # 90m cycle: 01:00 NY + n*90 (indicator: 02:30, 04:00, ... 07:00)
        key = (self.nymin - anchor) // cycle
        out = {}
        for s, df in (("a", self.a), ("b", self.b)):
            g = pd.DataFrame({"k": key, "h": df.h.to_numpy(), "l": df.l.to_numpy()})
            run_h = g.groupby("k").h.cummax().to_numpy()
            run_l = g.groupby("k").l.cummin().to_numpy()
            ph = g.groupby("k").h.max()
            pl = g.groupby("k").l.min()
            prev_h = ph.shift(1).reindex(key).to_numpy()
            prev_l = pl.shift(1).reindex(key).to_numpy()
            out[s] = (run_h, run_l, prev_h, prev_l)
        last = np.r_[key[1:] != key[:-1], True]
        ah, al, aph, apl = out["a"]
        bh, bl, bph, bpl = out["b"]
        bear = (ah > aph) != (bh > bph)
        bull = (al < apl) != (bl < bpl)
        valid = ~np.isnan(aph) & ~np.isnan(bph)
        res = (bear & valid, bull & valid, ah, al, last, key)
        self._cache[k] = res
        return res


def level_hit(x, P, kinds):
    """Nearest Goldbach level whose zone contains x, else nan. kinds: 'edge' RL/RH (+-P/9),
    'step' FCL/FCH (+-P/27), 'eq' EQ (+-P/27)."""
    base = np.floor(x / P) * P
    cands = []
    if "edge" in kinds:
        cands += [(0.0, P / 9), (P, P / 9)]
    if "step" in kinds:
        cands += [(P / 3, P / 27), (2 * P / 3, P / 27)]
    if "eq" in kinds:
        cands += [(P / 2, P / 27)]
    best = np.full(len(x), np.nan)
    bestd = np.full(len(x), np.inf)
    for off, tol in cands:
        L = base + off
        d = np.abs(x - L)
        ok = (d <= tol) & (d < bestd)
        best[ok], bestd[ok] = L[ok], d[ok]
    return best


def run(m, P, cycle, ema_fs, rr, kinds="edge,step,eq", confirmed=False, use_smt=True, use_lvl=True,
        use_ema=True, hold=30, rej=True, start=None, end=None, cost_mult=1.0, max_span=240):
    a = m.a
    o, h, l, c = (a[k].to_numpy() for k in "ohlc")
    bear, bull, run_h, run_l, last, key = m.smt(cycle)
    n = len(c)
    ok = m.tradable()
    if start is not None:
        ok = ok & (m.t >= start)
    if end is not None:
        ok = ok & (m.t < end)
    if confirmed:
        ok = ok & last
    dirn = m.ema_dir(*ema_fs) if use_ema else np.zeros(n)
    sig_s = ok.copy()
    sig_l = ok.copy()
    if use_smt:
        sig_s &= bear
        sig_l &= bull
    if use_ema:
        sig_s &= dirn < 0
        sig_l &= dirn > 0
    # levels at the period's swept extreme
    Ls = level_hit(run_h, P, kinds) if use_lvl else np.full(n, np.nan)
    Ll = level_hit(run_l, P, kinds) if use_lvl else np.full(n, np.nan)
    if use_lvl:
        sig_s &= ~np.isnan(Ls) & (c < Ls if rej else True)
        sig_l &= ~np.isnan(Ll) & (c > Ll if rej else True)
    sig_s &= c < o
    sig_l &= c > o
    buf = P / 54 if use_lvl else 0.0
    # one signal per period and direction
    trades = []
    busy_until = -1
    used = set()
    tf = m.tf
    bar_t = minutes(m.t)
    for i in np.flatnonzero(sig_s | sig_l)[:]:
        if i + 1 >= n:
            break
        if bar_t[i] < busy_until:
            continue
        side = -1 if sig_s[i] else 1
        if (key[i], side) in used:
            continue
        used.add((key[i], side))
        entry = o[i + 1]
        t_in = bar_t[i + 1]
        if t_in - bar_t[i] != tf:  # gap in data
            continue
        stop = run_h[i] + buf if side < 0 else run_l[i] - buf
        risk = (stop - entry) * -side
        cost = (m.cost_abs if m.cost_abs is not None else m.cost_frac * entry) * cost_mult
        if risk <= 2 * cost:  # stop too tight to be tradable
            continue
        tp = entry + side * rr * risk
        j0 = np.searchsorted(m.m1t, t_in)
        span = min(hold * tf, max_span)
        if m.sess == "bg":  # flat by bg_end Bulgarian time, same day
            span = min(span, m.bg_end - int(m.bg_entry[i]))
        if m.sess == "rth":  # flat by 16:00 NY
            span = min(span, 960 - int(m.hm[i + 1]))
        j1 = min(j0 + span, len(m.m1t))
        if j1 <= j0:
            continue
        hh, ll = m.m1h[j0:j1], m.m1l[j0:j1]
        if side < 0:
            hit_sl = hh >= stop
            hit_tp = ll <= tp
        else:
            hit_sl = ll <= stop
            hit_tp = hh >= tp
        isl = np.argmax(hit_sl) if hit_sl.any() else 10**9
        itp = np.argmax(hit_tp) if hit_tp.any() else 10**9
        if isl == 10**9 and itp == 10**9:
            ex = m.m1c[j1 - 1]
            k_ex = j1 - 1
        elif isl <= itp:
            ex, k_ex = stop, j0 + isl
        else:
            ex, k_ex = tp, j0 + itp
        pnl = (ex - entry) * side - cost
        trades.append((m.t[i + 1], side, entry, stop, ex, pnl / risk))
        busy_until = m.m1t[k_ex] + 1
    return pd.DataFrame(trades, columns=["time", "side", "entry", "stop", "exit", "R"])


def stats(tr, days):
    if len(tr) == 0:
        return dict(n=0, win=np.nan, avgR=np.nan, totR=0.0, pf=np.nan, mdd=0.0, perday=0.0)
    R = tr.R.to_numpy()
    eq = np.cumsum(R)
    mdd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
    g, ls = R[R > 0].sum(), -R[R < 0].sum()
    return dict(n=len(R), win=round((R > 0).mean() * 100, 1), avgR=round(R.mean(), 3), totR=round(R.sum(), 1),
                pf=round(g / ls, 2) if ls > 0 else np.inf, mdd=round(mdd, 1), perday=round(len(R) / days, 2))
