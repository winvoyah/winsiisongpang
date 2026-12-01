"""Runs the Engine day by day over history, and the buy-and-hold benchmark."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .data import is_cad
from .engine import Engine
from .regimes import detect

IND_COLS = ["close", "atr", "vol_rank", "vol_jump", "trend", "dd20", "sma20", "sd20", "sma50",
            "sma200", "prior_high10", "regime"]


def prepare(frames: dict[str, pd.DataFrame], cfg: dict) -> dict[str, pd.DataFrame]:
    """Indicators + regimes for each fund on its full history (backward-looking only)."""
    return {s: detect(df, cfg["regimes"]) for s, df in frames.items()}


def calendar(frames: dict[str, pd.DataFrame]) -> pd.DatetimeIndex:
    idx = pd.DatetimeIndex([])
    for df in frames.values():
        idx = idx.union(df.index)
    return idx.sort_values()


def data_ages(frames: dict[str, pd.DataFrame], cal: pd.DatetimeIndex) -> pd.DataFrame:
    """For each calendar day and fund: how many calendar bars since that fund last had data."""
    ages = {}
    pos = np.arange(len(cal))
    for s, df in frames.items():
        has = cal.isin(df.index)
        last = pd.Series(np.where(has, pos, np.nan), index=cal).ffill()
        # Before a fund's first ever bar it is not listed yet, so it is not "stale".
        ages[s] = (pos - last).fillna(0).astype(int)
    return pd.DataFrame(ages, index=cal)


def run(frames, fx: pd.Series, cfg: dict, start, end, inds=None, engine: Engine | None = None):
    """Simulate from `start` to `end` (inclusive), starting flat with fresh capital.
    Returns (equity series in CAD, engine)."""
    inds = inds if inds is not None else prepare(frames, cfg)
    cal = calendar(frames)
    ages = data_ages(frames, cal)
    fxs = fx.reindex(cal).ffill().bfill()
    days = cal[(cal >= pd.Timestamp(start)) & (cal <= pd.Timestamp(end))]
    eng = engine or Engine(cfg)
    # Seed last closes so a fund that does not trade on the first day can still be valued.
    for s, df in frames.items():
        prior = df.loc[: days[0]]
        if len(prior):
            eng.state["last_close"][s] = float(prior["Close"].iloc[-1])
    bar_rows = {s: df.to_dict("index") for s, df in frames.items()}
    ind_rows = {s: d[IND_COLS].to_dict("index") for s, d in inds.items()}
    eq = []
    for d in days:
        bars = {s: bar_rows[s][d] for s in frames if d in bar_rows[s]}
        ind = {s: ind_rows[s][d] for s in frames if d in ind_rows[s]}
        age = {s: int(ages.at[d, s]) for s in frames}
        eq.append(eng.step(d, bars, ind, float(fxs.loc[d]), age))
    return pd.Series(eq, index=days, name="equity"), eng


def buy_and_hold(frames, fx: pd.Series, cfg: dict, start, end) -> pd.Series:
    """Equal amounts of every watchlist fund bought at the first open, held to the end, valued in CAD.
    Pays the same slippage and commission on the way in."""
    cal = calendar(frames)
    days = cal[(cal >= pd.Timestamp(start)) & (cal <= pd.Timestamp(end))]
    fxs = fx.reindex(cal).ffill().bfill()
    cap = float(cfg["starting_capital_cad"])
    slip = cfg["slippage_pct"] / 100
    per = cap / len(frames)
    total = pd.Series(0.0, index=days)
    cash = 0.0
    for s, df in frames.items():
        d = df.loc[days[0]:days[-1]]
        if d.empty:
            cash += per
            continue
        f = 1.0 if is_cad(s) else fxs
        first_f = 1.0 if is_cad(s) else float(fxs.loc[d.index[0]])
        price = float(d["Open"].iloc[0]) * (1 + slip)
        qty = (per - cfg["commission_per_order"]) / (price * first_f)
        close = d["Close"].reindex(days).ffill().bfill()
        total += qty * close * (f.reindex(days) if isinstance(f, pd.Series) else f)
    return total + cash


def metrics(eq: pd.Series, start_value: float | None = None) -> dict:
    """Sharpe: daily returns, annualized, no risk-free rate. Max drawdown: worst fall from a peak."""
    if start_value is not None:
        eq = pd.concat([pd.Series([start_value], index=[eq.index[0] - pd.Timedelta(days=1)]), eq])
    r = eq.pct_change().dropna()
    sd = r.std()
    sharpe = float(r.mean() / sd * math.sqrt(252)) if sd and sd > 0 else 0.0
    dd = float((eq / eq.cummax() - 1).min())
    return {"return_pct": round((eq.iloc[-1] / eq.iloc[0] - 1) * 100, 2),
            "sharpe": round(sharpe, 2),
            "max_drawdown_pct": round(-dd * 100, 2),
            "days": int(len(eq))}
