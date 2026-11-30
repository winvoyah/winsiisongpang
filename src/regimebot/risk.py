"""EMERGENCY BRAKE. Plain code, no judgment calls. Runs before EVERY order.

An order is only allowed when ALL of these are true:
  1. The account is less than 15% below its highest value (brake.max_drawdown_pct).
  2. Today's loss is less than 3% (brake.max_daily_loss_pct).
  3. Fewer than 3 positions are open or about to open (max_open_positions).
  4. The order has a stop attached.
  5. The price data for that fund is no older than 2 bars (brake.max_data_age_bars).
  6. The fund is on the watchlist.
  7. The bot is not switched off or paused.

Any failure cancels all orders, sells everything at the next open, pauses the bot and
sends a Telegram message with the reason. At 15% drawdown the bot stays OFF until you
run `regimebot restart` on the server yourself. Nothing in the code can switch it back on.
"""

from __future__ import annotations

import math


def account_checks(state: dict, equity: float, cfg: dict, data_age: dict[str, int]) -> list[str]:
    """Checks that apply to the whole account, run every day after the close."""
    b = cfg["brake"]
    fails = []
    peak = max(state["peak_equity"], equity)
    dd = 1 - equity / peak
    if dd >= b["max_drawdown_pct"] / 100:
        fails.append(f"DRAWDOWN: account is {dd:.1%} below its peak (limit {b['max_drawdown_pct']}%)")
    if state["prev_equity"] > 0:
        day = equity / state["prev_equity"] - 1
        if day <= -b["max_daily_loss_pct"] / 100:
            fails.append(f"DAILY LOSS: account fell {-day:.1%} today (limit {b['max_daily_loss_pct']}%)")
    stale = sorted(s for s, age in data_age.items() if age > b["max_data_age_bars"])
    if stale:
        fails.append(f"STALE DATA: no fresh prices for {', '.join(stale)} (older than {b['max_data_age_bars']} bars)")
    return fails


def order_checks(order: dict, state: dict, equity: float, cfg: dict, data_age: dict[str, int],
                 open_or_pending: int) -> list[str]:
    """Checks for one new order. Returns the list of failures (empty = allowed)."""
    fails = account_checks(state, equity, cfg, data_age)
    if state.get("halted"):
        fails.append("bot is switched OFF (needs a manual restart)")
    if state.get("pause_bars", 0) > 0:
        fails.append("bot is paused")
    if open_or_pending >= cfg["max_open_positions"]:
        fails.append(f"TOO MANY POSITIONS: {open_or_pending} open or pending (limit {cfg['max_open_positions']})")
    sd = order.get("stop_dist")
    if sd is None or not math.isfinite(sd) or sd <= 0:
        fails.append("NO STOP: order has no valid stop attached")
    if order["symbol"] not in cfg["watchlist"]:
        fails.append(f"NOT ALLOWED: {order['symbol']} is not on the watchlist")
    if data_age.get(order["symbol"], 10**9) > cfg["brake"]["max_data_age_bars"]:
        fails.append(f"STALE DATA for {order['symbol']}")
    return fails
