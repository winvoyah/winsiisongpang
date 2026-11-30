"""Regime detector. Every value on row t uses only prices up to and including day t's close,
and the bot acts on it at the NEXT day's open. tests/test_no_lookahead.py checks this."""

from __future__ import annotations

import numpy as np
import pandas as pd

CALM, RANGING, NERVOUS, FREE_FALL = "CALM", "RANGING", "NERVOUS", "FREE_FALL"
REGIMES = [CALM, RANGING, NERVOUS, FREE_FALL]


def indicators(df: pd.DataFrame, rcfg: dict) -> pd.DataFrame:
    h, lo, c = df["High"], df["Low"], df["Close"]
    prev = c.shift(1)
    tr = pd.concat([h - lo, (h - prev).abs(), (lo - prev).abs()], axis=1).max(axis=1)
    atr = tr.rolling(rcfg["atr_days"]).mean()
    atr_pct = atr / c
    out = pd.DataFrame(index=df.index)
    out["close"] = c
    out["atr"] = atr
    out["atr_pct"] = atr_pct
    out["vol_rank"] = atr_pct.rolling(rcfg["atr_rank_window"]).rank(pct=True) * 100
    out["vol_jump"] = atr_pct / atr_pct.shift(10)
    out["sma20"] = c.rolling(20).mean()
    out["sd20"] = c.rolling(20).std()
    out["sma50"] = c.rolling(50).mean()
    out["sma200"] = c.rolling(200).mean()
    # Trend slope: how far the 50-day average moved in 10 days, measured in daily ranges.
    out["trend"] = (out["sma50"] / out["sma50"].shift(10) - 1) / atr_pct
    out["dd20"] = c / h.rolling(20).max() - 1
    out["prior_high10"] = c.shift(1).rolling(10).max()
    return out


def raw_regime(ind: pd.DataFrame, rcfg: dict) -> pd.Series:
    ready = ind[["vol_rank", "vol_jump", "trend", "dd20", "sma200"]].notna().all(axis=1)
    ff = (ind["dd20"] <= -rcfg["free_fall_drop_pct"] / 100) & (ind["vol_rank"] >= rcfg["free_fall_vol_rank"])
    nerv = (ind["vol_rank"] >= rcfg["nervous_vol_rank"]) | (ind["vol_jump"] >= rcfg["nervous_vol_jump"])
    calm = ind["trend"].abs() >= rcfg["trend_strength"]
    r = np.select([ff, nerv, calm], [FREE_FALL, NERVOUS, CALM], default=RANGING).astype(object)
    r[~ready.to_numpy()] = None
    return pd.Series(r, index=ind.index, name="raw")


def confirm(raw: pd.Series, confirm_bars: int, free_fall_bars: int) -> pd.Series:
    """A change only counts after it shows `confirm_bars` days in a row (FREE_FALL: `free_fall_bars`)."""
    out = []
    current = cand = None
    count = 0
    for r in raw:
        if r is None:
            out.append(current)
            continue
        if current is None:
            current = r
        elif r == current:
            cand, count = None, 0
        else:
            if r == cand:
                count += 1
            else:
                cand, count = r, 1
            need = free_fall_bars if r == FREE_FALL else confirm_bars
            if count >= need:
                current, cand, count = r, None, 0
        out.append(current)
    return pd.Series(out, index=raw.index, name="regime", dtype=object)


def detect(df: pd.DataFrame, rcfg: dict) -> pd.DataFrame:
    ind = indicators(df, rcfg)
    ind["raw"] = raw_regime(ind, rcfg)
    ind["regime"] = confirm(ind["raw"], rcfg["confirm_bars"], rcfg["free_fall_confirm_bars"])
    return ind


def explain(row: pd.Series, rcfg: dict) -> str:
    """One plain-English line on why a fund is in its regime."""
    return (f"{row['regime']}: volatility in its {row['vol_rank']:.0f}th percentile of the last year, "
            f"trend slope {row['trend']:+.2f} (needs ±{rcfg['trend_strength']} for CALM), "
            f"{-row['dd20'] * 100:.1f}% below its 20-day high")
