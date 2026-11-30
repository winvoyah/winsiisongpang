"""MORNING REPORT (08:00 Whitehorse): one Telegram message."""

from __future__ import annotations

import json

import pandas as pd

from . import nightly, telegram
from .live import STATE, live_cfg, load_engine


def build() -> str:
    cfg = live_cfg()
    eng = load_engine(cfg)
    s = eng.state
    lines = ["GOOD MORNING. Regime bot (PAPER money)."]
    rp = STATE / "regimes.json"
    if rp.exists():
        lines.append("Regime right now and why:")
        for sym, r in json.loads(rp.read_text()).items():
            lines.append(f"- {sym}: {r['why']}")
    tp = STATE / "trades.csv"
    last_day = s.get("last_date")
    if tp.exists() and last_day:
        t = pd.read_csv(tp)
        t = t[t["exit_date"] == last_day]
        if len(t):
            lines.append(f"Trades closed on {last_day}: " + "; ".join(
                f"{r.symbol} {r.pnl_cad:+.2f} CAD ({r.reason})" for r in t.itertuples()))
            lines.append(f"Closed-trade P&L that day: {t['pnl_cad'].sum():+.2f} CAD")
    ep = STATE / "events.jsonl"
    if ep.exists() and last_day:
        buys = [json.loads(x)["text"] for x in ep.read_text().splitlines()
                if json.loads(x)["date"] == last_day and json.loads(x)["kind"] == "BUY"]
        if buys:
            lines.append("Bought: " + "; ".join(buys))
    lim = cfg["brake"]["max_drawdown_pct"]
    dd = (1 - s["equity"] / s["peak_equity"]) * 100
    lines.append(f"Account: {s['equity']:,.2f} CAD. Down {dd:.1f}% from its peak; the {lim}% brake is "
                 f"{lim - dd:.1f} points away.")
    lines.append("Open: " + (", ".join(f"{k} (stop {v['stop']:.2f})" for k, v in s["positions"].items()) or "nothing"))
    if s["halted"]:
        lines.append("BOT IS OFF after the emergency brake: " + s["halt_reason"])
    pend = nightly.pending_summary()
    if pend:
        lines.append("Night-shift ideas waiting for your reply (\"apply 1\" or \"skip\"):")
        lines += pend
    return "\n".join(lines)


def send() -> None:
    telegram.send(build())
