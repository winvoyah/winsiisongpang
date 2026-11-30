"""Data feed: daily prices from Yahoo Finance (free). Real data only; nothing is filled in or invented.

Prices are split- and dividend-adjusted, so buy-and-hold comparisons include dividends.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)
COLS = ["Open", "High", "Low", "Close"]


class DataError(RuntimeError):
    pass


def download(symbols: list[str], start: str, end: str | None = None) -> dict[str, pd.DataFrame]:
    import yfinance as yf

    out: dict[str, pd.DataFrame] = {}
    for sym in symbols:
        df = yf.download(sym, start=start, end=end, interval="1d", auto_adjust=True,
                         progress=False, threads=False)
        if df is None or df.empty:
            raise DataError(f"No data returned for {sym}")
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[COLS].dropna()
        df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
        df = df[~df.index.duplicated(keep="last")].sort_index()
        bad = (df["High"] < df["Low"]) | (df[COLS] <= 0).any(axis=1)
        if bad.any():
            log.warning("%s: dropping %d bad bars", sym, int(bad.sum()))
            df = df[~bad]
        out[sym] = df
    return out


def load_market(cfg: dict, start: str | None = None, end: str | None = None,
                cache_dir: Path | None = None) -> tuple[dict[str, pd.DataFrame], pd.Series]:
    """Returns ({symbol: OHLC frame}, USDCAD close series)."""
    start = start or cfg["exam"]["data_start"]
    syms = list(cfg["watchlist"])
    fx_sym = cfg["fx_symbol"]
    frames = download(syms + [fx_sym], start, end)
    fx = frames.pop(fx_sym)["Close"]
    if cache_dir:
        cache_dir.mkdir(parents=True, exist_ok=True)
        for s, df in frames.items():
            df.to_csv(cache_dir / f"{s}.csv")
        fx.to_csv(cache_dir / "FX.csv")
    return frames, fx


def load_cache(cache_dir: Path, symbols: list[str]) -> tuple[dict[str, pd.DataFrame], pd.Series]:
    frames = {s: pd.read_csv(cache_dir / f"{s}.csv", index_col=0, parse_dates=True) for s in symbols}
    fx = pd.read_csv(cache_dir / "FX.csv", index_col=0, parse_dates=True).iloc[:, 0]
    return frames, fx


def is_cad(symbol: str) -> bool:
    return symbol.endswith(".TO")
