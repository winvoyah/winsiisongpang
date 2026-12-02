"""The trading engine and the paper broker simulator.

The SAME `Engine.step` runs in the exam (backtest) and in live paper trading, one call per
trading day, so the exam tests exactly the code that trades.

Order of one day (all decisions use data up to that day's close; they fill at the NEXT open):
  1. Fill yesterday's orders at today's open (plus slippage and commission).
  2. Stops: if today's low touched a stop, sell at the stop (or at the open if it gapped below).
  3. Move trailing stops up, count days held.
  4. Value the account at today's close (US funds converted to CAD).
  5. Emergency brake (risk.py). If anything fails: cancel orders, sell everything at the next open, pause.
  6. Otherwise: exits (including selling any fund in FREE FALL), then new entries, strongest
     trend first, each passing the brake checks first.
"""

from __future__ import annotations

import math

from . import risk
from .data import is_cad
from .strategies import BY_REGIME


def new_state(cfg: dict) -> dict:
    cap = float(cfg["starting_capital_cad"])
    return {
        "cash": cap,
        "positions": {},       # symbol -> position dict
        "pending": [],         # orders to fill at the next open
        "peak_equity": cap,
        "prev_equity": cap,
        "halted": False,       # True after the 15% brake: only a manual restart clears it
        "halt_reason": "",
        "pause_bars": 0,       # >0: no new trades for this many more days
        "last_close": {},      # symbol -> last close seen
        "last_date": None,
        "equity": cap,
    }


class Engine:
    def __init__(self, cfg: dict, state: dict | None = None):
        self.cfg = cfg
        self.state = state or new_state(cfg)
        self.trades: list[dict] = []
        self.events: list[dict] = []

    # ---------- helpers ----------
    def _fxc(self, sym: str, fx: float) -> float:
        return 1.0 if is_cad(sym) else fx

    def _event(self, date, kind: str, text: str):
        self.events.append({"date": str(date)[:10], "kind": kind, "text": text})

    def equity(self, fx: float) -> float:
        s = self.state
        val = sum(p["qty"] * s["last_close"][sym] * self._fxc(sym, fx) for sym, p in s["positions"].items())
        return s["cash"] + val

    def _sell(self, date, sym: str, price: float, fx: float, reason: str, qty: int | None = None):
        s, cfg = self.state, self.cfg
        p = s["positions"][sym]
        q = p["qty"] if qty is None or qty >= p["qty"] else int(qty)
        if q == p["qty"]:
            s["positions"].pop(sym)
        else:
            p["qty"] -= q
        fxc = self._fxc(sym, fx)
        proceeds = q * price * fxc - cfg["commission_per_order"]
        s["cash"] += proceeds
        cost = q * p["entry_price"] * p["entry_fx"] + cfg["commission_per_order"]
        pnl = proceeds - cost
        tr = {"symbol": sym, "strategy": p["strategy"], "regime_at_entry": p["regime"],
              "entry_date": p["entry_date"], "exit_date": str(date)[:10], "qty": q,
              "entry_price": round(p["entry_price"], 4), "exit_price": round(price, 4),
              "stop_at_exit": round(p["stop"], 4), "pnl_cad": round(pnl, 2), "reason": reason}
        self.trades.append(tr)
        self._event(date, "SELL", f"SELL {q} {sym} at {price:.2f} ({reason}). P&L {pnl:+.2f} CAD")

    # ---------- one trading day ----------
    def step(self, date, bars: dict, ind: dict, fx: float, data_age: dict[str, int]):
        """bars: symbol -> {'Open','High','Low','Close'} for symbols that traded today.
        ind: symbol -> indicator row (from regimes.detect) as of today's close, for symbols that traded today.
        data_age: symbol -> bars since that symbol last had data (0 = today)."""
        s, cfg = self.state, self.cfg
        slip = cfg["slippage_pct"] / 100
        comm = cfg["commission_per_order"]

        # 1. fill pending orders at the open
        still_pending = []
        for o in s["pending"]:
            sym = o["symbol"]
            if sym not in bars:
                still_pending.append(o)
                continue
            op = bars[sym]["Open"]
            if o["side"] == "SELL":
                if sym in s["positions"]:
                    self._sell(date, sym, op * (1 - slip), fx, o["reason"], o.get("qty"))
                continue
            # BUY
            if sym in s["positions"] and not o.get("add"):
                continue
            price = op * (1 + slip)
            fxc = self._fxc(sym, fx)
            qty = o["qty"]
            affordable = int((s["cash"] - comm) // (price * fxc))
            qty = min(qty, affordable)
            if qty < 1:
                self._event(date, "SKIP", f"Not enough cash to buy {sym}")
                continue
            s["cash"] -= qty * price * fxc + comm
            if sym in s["positions"]:  # adding to an existing position (rebalancing)
                p = s["positions"][sym]
                tot = p["qty"] + qty
                p["entry_price"] = (p["qty"] * p["entry_price"] + qty * price) / tot
                p["entry_fx"] = (p["qty"] * p["entry_fx"] + qty * fxc) / tot
                p["qty"] = tot
                self._event(date, "BUY", f"ADD {qty} {sym} at {price:.2f} (rebalance). Now {tot}, stop {p['stop']:.2f}")
                continue
            stop = price - o["stop_dist"]
            s["positions"][sym] = {"qty": qty, "entry_price": price, "entry_fx": fxc, "stop": stop,
                                   "high_close": price, "bars_held": 0, "strategy": o["strategy"],
                                   "regime": o["regime"], "entry_date": str(date)[:10]}
            self._event(date, "BUY", f"BUY {qty} {sym} at {price:.2f} ({o['strategy']}, {o['regime']}). "
                                     f"Stop {stop:.2f}. Risk about {qty * o['stop_dist'] * fxc:.0f} CAD")
        s["pending"] = still_pending

        # 2. stops (resting stop orders; a gap below the stop fills at the open)
        for sym in list(s["positions"]):
            if sym not in bars:
                continue
            p = s["positions"][sym]
            b = bars[sym]
            if b["Low"] <= p["stop"]:
                fill = min(b["Open"], p["stop"]) * (1 - slip)
                self._sell(date, sym, fill, fx, "stop hit")

        # 3. update positions
        for sym, p in s["positions"].items():
            if sym not in bars or sym not in ind:
                continue
            row = ind[sym]
            p["bars_held"] += 1
            p["high_close"] = max(p["high_close"], bars[sym]["Close"])
            strat = BY_REGIME["CALM" if cfg.get("playbook") == "allocate" else _regime_key(p["regime"])]
            if hasattr(strat, "new_stop") and _finite(row["atr"]):
                p["stop"] = strat.new_stop(row, p, cfg)
        for sym, b in bars.items():
            s["last_close"][sym] = b["Close"]

        # 4. value the account
        eq = self.equity(fx)
        s["equity"] = eq

        # 5. emergency brake (account level)
        if s["pause_bars"] > 0:
            s["pause_bars"] -= 1
        fails = risk.account_checks(s, eq, cfg, data_age)
        s["peak_equity"] = max(s["peak_equity"], eq)
        if fails:
            self._brake(date, fails)
        elif not s["halted"] and s["pause_bars"] == 0:
            # 6. exits then entries
            if cfg.get("playbook") == "allocate":
                self._allocate(date, ind, eq, fx, data_age)
            else:
                self._exits(date, ind)
                self._entries(date, ind, eq, fx, data_age)
        s["prev_equity"] = eq
        s["last_date"] = str(date)[:10]
        return eq

    def _brake(self, date, fails: list[str]):
        s = self.state
        s["pending"] = []
        for sym in s["positions"]:
            s["pending"].append({"symbol": sym, "side": "SELL", "reason": "emergency brake"})
        if any(f.startswith("DRAWDOWN") or "NO STOP" in f or "TOO MANY" in f or "NOT ALLOWED" in f
               for f in fails):
            if not s["halted"]:
                s["halted"] = True
                s["halt_reason"] = "; ".join(fails)
                self._event(date, "BRAKE", "EMERGENCY BRAKE: " + "; ".join(fails)
                            + ". Selling everything at the next open. Bot is OFF until you restart it by hand.")
        else:
            s["pause_bars"] = max(s["pause_bars"], 1)
            self._event(date, "BRAKE", "EMERGENCY BRAKE: " + "; ".join(fails)
                        + ". Selling everything at the next open and pausing for a day.")

    def _exits(self, date, ind):
        s = self.state
        for sym, p in s["positions"].items():
            if sym not in ind:
                continue
            strat = BY_REGIME[_regime_key(p["regime"])]
            if ind[sym]["regime"] == "FREE_FALL":
                reason = "FREE FALL: stepping aside"
            else:
                reason = strat.wants_exit(ind[sym], p, self.cfg) if hasattr(strat, "wants_exit") else None
            if reason and not any(o["symbol"] == sym for o in s["pending"]):
                s["pending"].append({"symbol": sym, "side": "SELL", "reason": reason})

    def _entries(self, date, ind, eq, fx, data_age):
        s, cfg = self.state, self.cfg
        # Strongest trend first, so the best candidates get the limited slots.
        order_syms = sorted((x for x in cfg["watchlist"] if x in ind),
                            key=lambda x: -(ind[x]["trend"] if _finite(ind[x]["trend"]) else -1e9))
        for sym in order_syms:
            if sym in s["positions"] or any(o["symbol"] == sym for o in s["pending"]) or sym not in ind:
                continue
            row = ind[sym]
            regime = row["regime"]
            if regime not in BY_REGIME or not _finite(row["atr"]):
                continue
            strat = BY_REGIME[regime]
            if not strat.wants_entry(row, cfg):
                continue
            n_open = len(s["positions"]) + sum(1 for o in s["pending"] if o["side"] == "BUY")
            if n_open >= cfg["max_open_positions"]:
                continue  # no free slot; the brake check below would refuse it anyway
            stop_dist = strat.stop_distance(row, cfg)
            fxc = self._fxc(sym, fx)
            risk_cad = eq * cfg["risk_per_trade_pct"] / 100 * strat.size_factor(cfg)
            qty = int(risk_cad // (stop_dist * fxc)) if stop_dist > 0 else 0
            cap = int(eq * cfg["max_position_pct"] / 100 // (row["close"] * fxc))
            qty = min(qty, cap)
            if qty < 1:
                continue
            order = {"symbol": sym, "side": "BUY", "qty": qty, "stop_dist": stop_dist,
                     "strategy": strat.NAME, "regime": regime}
            fails = risk.order_checks(order, s, eq, cfg, data_age, n_open)
            if fails:
                self._brake(date, fails)
                return
            s["pending"].append(order)

    def _allocate(self, date, ind, eq, fx, data_age):
        """Round-3 playbook: hold every fund, sized by risk, with a regime dial. See OPTIMIZE2.md."""
        s, cfg = self.state, self.cfg
        al = cfg["allocate"]
        month = str(date)[:7]
        seen = s.setdefault("regimes_seen", {})
        changed = any(ind[x]["regime"] != seen.get(x) for x in ind if x in cfg["watchlist"])
        if s.get("rebal_month") == month and not changed:
            return
        k = cfg["calm"]["trail_atr"]
        risk_frac = cfg["risk_per_trade_pct"] / 100
        cap = cfg["max_position_pct"] / 100
        weights, stops = {}, {}
        for sym in cfg["watchlist"]:
            row = ind.get(sym)
            if row is None or row["regime"] not in BY_REGIME or not _finite(row["atr"]) or not _finite(row["sma200"]):
                continue
            mult = al["dial"][row["regime"]] if al.get("use_dial", True) else 1.0
            if al.get("half_below_sma200") and row["close"] < row["sma200"]:
                mult *= 0.5
            stop_dist = k * row["atr"]
            w = min(cap, risk_frac / (stop_dist / row["close"])) * mult
            weights[sym], stops[sym] = w, stop_dist
        tot = sum(weights.values())
        if tot > al["max_invested"]:
            weights = {x: w * al["max_invested"] / tot for x, w in weights.items()}
        sells, buys = [], []
        for sym in cfg["watchlist"]:
            cur = s["positions"].get(sym, {}).get("qty", 0)
            if sym not in weights:
                continue  # no fresh data or still warming up: leave it alone
            row = ind[sym]
            fxc = self._fxc(sym, fx)
            target = int(weights[sym] * eq // (row["close"] * fxc))
            delta = target - cur
            value = abs(delta) * row["close"] * fxc
            if target == 0 and cur > 0:
                sells.append({"symbol": sym, "side": "SELL", "reason": f"regime dial: {row['regime']}"})
            elif value < al["min_trade_pct"] / 100 * eq or delta == 0:
                continue
            elif delta < 0:
                sells.append({"symbol": sym, "side": "SELL", "qty": -delta, "reason": "rebalance"})
            else:
                buys.append({"symbol": sym, "side": "BUY", "qty": delta, "stop_dist": stops[sym],
                             "strategy": "risk-balanced", "regime": row["regime"], "add": cur > 0})
        s["pending"] = [o for o in s["pending"] if o["symbol"] not in weights] + sells
        for o in buys:
            n_open = len(s["positions"]) + sum(1 for x in s["pending"] if x["side"] == "BUY" and not x.get("add"))
            fails = risk.order_checks(o, s, eq, cfg, data_age, n_open - (1 if o["add"] else 0))
            if fails:
                self._brake(date, fails)
                return
            s["pending"].append(o)
        s["rebal_month"] = month
        for x in weights:
            seen[x] = ind[x]["regime"]

    def restart(self, date=None):
        """Manual restart after the 15% brake. Only called by `regimebot restart` typed on the server."""
        s = self.state
        s["halted"] = False
        s["halt_reason"] = ""
        s["pause_bars"] = 0
        s["peak_equity"] = s["equity"]
        s["prev_equity"] = s["equity"]
        self._event(date or s["last_date"], "RESTART", "Bot restarted by hand. Drawdown is measured from today.")


def _regime_key(regime: str | None) -> str:
    return regime if regime in BY_REGIME else "RANGING"


def _finite(x) -> bool:
    try:
        return math.isfinite(float(x))
    except (TypeError, ValueError):
        return False
