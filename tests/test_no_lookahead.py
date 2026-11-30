"""The regime detector must never peek at future data."""
import numpy as np
import pandas as pd

from regimebot.regimes import detect


def test_changing_the_future_does_not_change_the_past(cfg, market):
    frames, _ = market
    df = frames["SPY"]
    full = detect(df, cfg["regimes"])
    cut = 2000
    future_changed = df.copy()
    future_changed.iloc[cut:] = future_changed.iloc[cut:] * 0.5  # crash everything after `cut`
    alt = detect(future_changed, cfg["regimes"])
    cols = ["atr", "vol_rank", "trend", "dd20", "regime"]
    pd.testing.assert_frame_equal(full.iloc[:cut][cols], alt.iloc[:cut][cols])


def test_truncated_history_gives_same_regimes(cfg, market):
    frames, _ = market
    df = frames["XIU.TO"]
    full = detect(df, cfg["regimes"])
    for cut in (600, 1500, 3000):
        part = detect(df.iloc[:cut], cfg["regimes"])
        assert list(part["regime"]) == list(full["regime"].iloc[:cut])


def test_regime_change_needs_three_bars():
    from regimebot.regimes import confirm
    raw = pd.Series(["CALM"] * 5 + ["RANGING"] * 2 + ["CALM"] + ["RANGING"] * 3 + ["FREE_FALL"])
    out = confirm(raw, 3, 1)
    assert list(out[:10]) == ["CALM"] * 10          # 2 noisy bars, then 3rd RANGING bar not yet
    assert out.iloc[10] == "RANGING"                 # 3 in a row -> switch
    assert out.iloc[11] == "FREE_FALL"               # free fall after 1 bar
    assert np.all(out.notna())
