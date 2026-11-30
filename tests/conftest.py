import numpy as np
import pandas as pd
import pytest

from regimebot import config as C


def synth(symbols, start="2012-01-01", end="2026-11-27", seed=0):
    """Synthetic random prices for TESTS ONLY. Never used for results."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, end)
    frames = {}
    for i, s in enumerate(symbols):
        vol = np.where((np.arange(len(idx)) // 250) % 3 == 0, 0.02, 0.008)
        r = rng.normal(0.0003, vol)
        c = 100 * np.exp(np.cumsum(r))
        o = c * np.exp(rng.normal(0, 0.002, len(idx)))
        h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol / 2)))
        lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol / 2)))
        df = pd.DataFrame({"Open": o, "High": h, "Low": lo, "Close": c}, index=idx)
        if s.endswith(".TO"):
            df = df.drop(df.index[i * 37 % 250::250])  # different holidays
        frames[s] = df
    fx = pd.Series(1.3 + 0.05 * np.sin(np.arange(len(idx)) / 200), index=idx)
    return frames, fx


@pytest.fixture
def cfg():
    return C.load()


@pytest.fixture
def market(cfg):
    return synth(cfg["watchlist"])
