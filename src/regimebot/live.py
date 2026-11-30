"""Live PAPER trading: one run per day after the close (15:00 Whitehorse).

It downloads fresh prices, replays any trading days it has not seen yet through the same
Engine the exam used, saves its state, and sends a Telegram alert for every trade and brake.
It refuses to trade unless the exam passed on the current config.yaml.
"""

from __future__ import annotations

import csv
import fcntl
import json
import logging
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from . import backtest as bt
from . import config as C
from . import exam, telegram
from .data import DataError, load_market
from .engine import Engine
from .regimes import explain

log = logging.getLogger(__name__)
STATE = C.ROOT / "state"


@contextmanager
def lock():
    STATE.mkdir(exist_ok=True)
    with open(STATE / ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)  # never two runs at once
        yield


def load_engine(cfg) -> Engine:
    p = STATE / "engine.json"
    return Engine(cfg, json.loads(p.read_text()) if p.exists() else None)


def save_engine(eng: Engine) -> None:
    STATE.mkdir(exist_ok=True)
    tmp = STATE / "engine.json.tmp"
    tmp.write_text(json.dumps(eng.state, indent=2, default=str))
    tmp.replace(STATE / "engine.json")
    if eng.trades:
        p = STATE / "trades.csv"
        new = not p.exists()
        with open(p, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(eng.trades[0]))
            if new:
                w.writeheader()
            w.writerows(eng.trades)
    with open(STATE / "events.jsonl", "a") as f:
        for e in eng.events:
            f.write(json.dumps(e) + "\n")


def live_cfg() -> dict:
    cfg = C.load()
    res = exam.load_result()
    return C.with_params(cfg, res["live_params"]) if res else cfg


def expected_last_session(now: datetime) -> pd.Timestamp:
    """Most recent weekday whose close has passed (markets close 16:00 New York time)."""
    ny = now.astimezone(ZoneInfo("America/New_York"))
    d = pd.Timestamp(ny.date())
    if ny.hour < 17 or d.weekday() >= 5:
        d -= pd.offsets.BDay(1)
    while d.weekday() >= 5:
        d -= pd.Timedelta(days=1)
    return d


def run_daily(now: datetime | None = None) -> None:
    now = now or datetime.now(ZoneInfo("UTC"))
    with lock():
        ok, why = exam.gate()
        if not ok:
            telegram.send(f"Regime bot is NOT trading: {why}")
            return
        cfg = live_cfg()
        eng = load_engine(cfg)
        if eng.state["halted"]:
            telegram.send("Regime bot is OFF after the emergency brake: " + eng.state["halt_reason"]
                          + "\nNothing will trade until you run `regimebot restart` on the server.")
        try:
            frames, fx = load_market(cfg)
        except Exception as e:  # feed died: treat as stale data
            eng._brake(now.date(), [f"STALE DATA: price feed failed ({type(e).__name__})"])
            _finish(eng)
            return
        inds = bt.prepare(frames, cfg)
        cal = bt.calendar(frames)
        ages = bt.data_ages(frames, cal)
        fxs = fx.reindex(cal).ffill()
        last = pd.Timestamp(eng.state["last_date"]) if eng.state["last_date"] else cal[-2]
        new_days = cal[cal > last]
        for d in new_days:
            bars = {s: frames[s].loc[d].to_dict() for s in frames if d in frames[s].index}
            ind = {s: inds[s].loc[d, bt.IND_COLS].to_dict() for s in frames if d in inds[s].index}
            age = {s: int(ages.at[d, s]) for s in frames}
            eng.step(d, bars, ind, float(fxs.loc[d]), age)
        # Has the whole feed stopped updating?
        exp = expected_last_session(now)
        feed_age = {s: len(pd.bdate_range(frames[s].index.max(), exp)) - 1 for s in frames}
        stale = {s: a for s, a in feed_age.items() if a > cfg["brake"]["max_data_age_bars"]}
        if stale:
            eng._brake(exp.date(), [f"STALE DATA: no fresh prices for {', '.join(sorted(stale))}"])
        # Save today's regimes for the morning report
        regimes = {s: {"date": str(inds[s].index[-1].date()), "regime": inds[s]["regime"].iloc[-1],
                       "why": explain(inds[s].iloc[-1], cfg["regimes"])} for s in frames}
        (STATE / "regimes.json").write_text(json.dumps(regimes, indent=2, default=str))
        _finish(eng)


def _finish(eng: Engine) -> None:
    save_engine(eng)
    for e in eng.events:
        if e["kind"] in ("BUY", "SELL", "BRAKE", "STOP", "SKIP", "RESTART"):
            telegram.send(f"[{e['date']}] {e['text']}")


def restart() -> None:
    """`regimebot restart`: the only way to switch the bot back on after the 15% brake."""
    with lock():
        ok, why = exam.gate()
        if not ok:
            print(f"Cannot restart: {why}")
            return
        eng = load_engine(live_cfg())
        if not eng.state["halted"] and eng.state["pause_bars"] == 0:
            print("The bot is not switched off. Nothing to do.")
            return
        eng.restart(datetime.now().date())
        _finish(eng)
        print("Restarted. Drawdown is now measured from the current account value.")


def status() -> str:
    cfg = live_cfg()
    eng = load_engine(cfg)
    s = eng.state
    ok, why = exam.gate()
    dd = 1 - s["equity"] / s["peak_equity"]
    lim = cfg["brake"]["max_drawdown_pct"] / 100
    lines = [f"Exam: {why}",
             f"Account: {s['equity']:,.2f} CAD (peak {s['peak_equity']:,.2f}).",
             f"Distance to the {lim:.0%} brake: {(lim - dd) * 100:.1f} percentage points.",
             "Bot is OFF (emergency brake)." if s["halted"] else "Bot is ON.",
             f"Open positions: {', '.join(s['positions']) or 'none'}"]
    return "\n".join(lines)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        run_daily()
    except DataError as e:
        telegram.send(f"Regime bot daily run failed: {e}")
        raise
