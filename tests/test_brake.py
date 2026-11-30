"""The emergency brake: plain rules, no exceptions."""
import pandas as pd

from regimebot import risk
from regimebot.engine import Engine


def bar(p, low=None):
    return {"Open": p, "High": p * 1.01, "Low": low if low is not None else p * 0.99, "Close": p}


def row(p, regime="RANGING"):
    # deep below the band so RANGING wants to buy
    return {"close": p, "atr": 1.0, "vol_rank": 50, "vol_jump": 1, "trend": 0, "dd20": 0, "sma20": p + 10,
            "sd20": 1.0, "sma50": p, "sma200": p - 5, "prior_high10": p + 1, "regime": regime}


def fresh(cfg):
    return {s: 0 for s in cfg["watchlist"]}


def test_drawdown_15_switches_off_and_stays_off(cfg):
    e = Engine(cfg)
    e.state["positions"]["SPY"] = {"qty": 100, "entry_price": 100, "entry_fx": 1.0, "stop": 1, "high_close": 100,
                                   "bars_held": 1, "strategy": "x", "regime": "RANGING", "entry_date": "2020-01-01"}
    e.state["cash"] = 0
    e.state["peak_equity"] = e.state["prev_equity"] = 10000
    e.step(pd.Timestamp("2020-01-02"), {"SPY": bar(84)}, {"SPY": row(84)}, 1.0, fresh(cfg))
    assert e.state["halted"]
    assert any(o["side"] == "SELL" for o in e.state["pending"])
    # Prices recover: still OFF, no buys
    for i, p in enumerate([84, 120, 130, 140]):
        e.step(pd.Timestamp("2020-01-03") + pd.Timedelta(days=i), {s: bar(p) for s in cfg["watchlist"]},
               {s: row(p) for s in cfg["watchlist"]}, 1.0, fresh(cfg))
    assert e.state["halted"]
    assert not e.state["positions"]
    assert not any(o["side"] == "BUY" for o in e.state["pending"])
    assert any(ev["kind"] == "BRAKE" for ev in e.events)
    e.restart()
    assert not e.state["halted"]


def test_daily_loss_3_pauses(cfg):
    e = Engine(cfg)
    e.state["prev_equity"] = 10400
    e.state["peak_equity"] = 10400
    e.state["cash"] = 10000  # -3.8% today
    e.step(pd.Timestamp("2020-01-02"), {"SPY": bar(100)}, {"SPY": row(100)}, 1.0, fresh(cfg))
    assert e.state["pause_bars"] == 1 and not e.state["halted"]
    assert not any(o["side"] == "BUY" for o in e.state["pending"])


def test_stale_data_triggers_brake(cfg):
    e = Engine(cfg)
    age = fresh(cfg)
    age["QQQ"] = 3
    e.step(pd.Timestamp("2020-01-02"), {"SPY": bar(100)}, {"SPY": row(100)}, 1.0, age)
    assert any("STALE" in ev["text"] for ev in e.events)
    assert not e.state["pending"]


def test_never_more_than_max_positions(cfg):
    e = Engine(cfg)
    syms = cfg["watchlist"]
    for i in range(10):
        e.step(pd.Timestamp("2020-01-02") + pd.Timedelta(days=i), {s: bar(100) for s in syms},
               {s: row(100) for s in syms}, 1.0, fresh(cfg))
        n = len(e.state["positions"]) + sum(o["side"] == "BUY" for o in e.state["pending"])
        assert n <= cfg["max_open_positions"]
    assert len(e.state["positions"]) == cfg["max_open_positions"]


def test_order_without_stop_is_refused(cfg):
    s = Engine(cfg).state
    fails = risk.order_checks({"symbol": "SPY", "stop_dist": None}, s, 10000, cfg, fresh(cfg), 0)
    assert any("NO STOP" in f for f in fails)


def test_symbol_not_on_watchlist_is_refused(cfg):
    s = Engine(cfg).state
    fails = risk.order_checks({"symbol": "TQQQ", "stop_dist": 1.0}, s, 10000, cfg, fresh(cfg), 0)
    assert any("NOT ALLOWED" in f for f in fails)


def test_every_position_has_a_stop_below_entry(cfg):
    e = Engine(cfg)
    syms = cfg["watchlist"]
    for i in range(3):
        e.step(pd.Timestamp("2020-01-02") + pd.Timedelta(days=i), {s: bar(100) for s in syms},
               {s: row(100) for s in syms}, 1.0, fresh(cfg))
    assert e.state["positions"]
    for p in e.state["positions"].values():
        assert 0 < p["stop"] < p["entry_price"]


def test_stop_gap_fills_at_open(cfg):
    e = Engine(cfg)
    e.state["positions"]["SPY"] = {"qty": 10, "entry_price": 100, "entry_fx": 1.0, "stop": 95, "high_close": 100,
                                   "bars_held": 1, "strategy": "x", "regime": "RANGING", "entry_date": "2020-01-01"}
    e.state["cash"] -= 1000
    gap = {"Open": 90, "High": 91, "Low": 89, "Close": 90}
    e.step(pd.Timestamp("2020-01-02"), {"SPY": gap}, {"SPY": row(90)}, 1.0, fresh(cfg))
    t = e.trades[0]
    assert t["reason"] == "stop hit"
    assert abs(t["exit_price"] - 90 * (1 - cfg["slippage_pct"] / 100)) < 1e-9


def test_free_fall_sells_the_fund(cfg):
    e = Engine(cfg)
    e.state["positions"]["SPY"] = {"qty": 10, "entry_price": 100, "entry_fx": 1.0, "stop": 50, "high_close": 100,
                                   "bars_held": 1, "strategy": "x", "regime": "CALM", "entry_date": "2020-01-01"}
    e.state["cash"] -= 1000
    e.step(pd.Timestamp("2020-01-02"), {"SPY": bar(100)}, {"SPY": row(100, "FREE_FALL")}, 1.0, fresh(cfg))
    assert any(o["symbol"] == "SPY" and o["side"] == "SELL" for o in e.state["pending"])
    assert not any(o["side"] == "BUY" and o["symbol"] == "SPY" for o in e.state["pending"])
