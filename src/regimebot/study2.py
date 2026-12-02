"""Round 3 (OPTIMIZE2.md): designs A, B and control C through three tests:
exam (2016-today), hold-out (2003-2011), and 6 never-used funds (2005-today). Every result is reported."""

from __future__ import annotations

import copy
import json
import logging

from . import config as C
from . import exam
from .data import DataError, download
from .study import HOLDOUT, _slice, apply_variant

ALT_FUNDS = ["DIA", "MDY", "EFA", "XIC.TO", "XFN.TO", "XMA.TO"]
ALT = {"start": "2001-01-01", "first_test_year": 2005}

COMMON = {
    "playbook": "allocate", "max_open_positions": 6, "risk_per_trade_pct": 2, "max_position_pct": 34,
    "calm.trailing": True, "tuning.trend_strength": [0.5], "tuning.trail_atr": [8.0, 12.0],
    "allocate.dial": {"CALM": 1.0, "RANGING": 1.0, "NERVOUS": 0.5, "FREE_FALL": 0.0},
    "allocate.max_invested": 0.99, "allocate.min_trade_pct": 2,
}
DESIGNS = {
    "A": {**COMMON, "allocate.use_dial": True, "allocate.half_below_sma200": False},
    "B": {**COMMON, "allocate.use_dial": True, "allocate.half_below_sma200": True},
    "C": {**COMMON, "allocate.use_dial": False, "allocate.half_below_sma200": False},
}
ELIGIBLE = ("A", "B")


def _load(symbols, start):
    frames, dropped = {}, []
    for s in symbols:
        try:
            frames.update(download([s], start))
        except DataError:
            dropped.append(s)
    return frames, dropped


def run():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    base = C.load()
    main, d1 = _load(base["watchlist"] + [base["fx_symbol"]], HOLDOUT["start"])
    fx = main.pop(base["fx_symbol"])["Close"]
    alt, d2 = _load(ALT_FUNDS, ALT["start"])
    m_f, m_fx = _slice(main, fx, base["exam"]["data_start"], None)
    h_f, h_fx = _slice(main, fx, HOLDOUT["start"], HOLDOUT["end"])
    a_f, a_fx = _slice(alt, fx, ALT["start"], None)
    rows = []
    for name, d in DESIGNS.items():
        cfg = apply_variant(base, d)
        r = {"design": name, "eligible": name in ELIGIBLE}
        tests = {
            "exam": (m_f, m_fx, cfg, None),
            "holdout": (h_f, h_fx, {**copy.deepcopy(cfg), "exam": {**cfg["exam"], "first_test_year": HOLDOUT["first_test_year"]}},
                        HOLDOUT["last_test_year"]),
            "new_funds": (a_f, a_fx, {**copy.deepcopy(cfg), "watchlist": list(a_f),
                                      "exam": {**cfg["exam"], "first_test_year": ALT["first_test_year"]}}, None),
        }
        for t, (f, x, c, last) in tests.items():
            res = exam.run_exam(f, x, c, last_test_year=last)
            r[t] = {"passed": res["periods_passed"], "total": res["periods_total"], "verdict": res["verdict"],
                    "rows": res["rows"], "live_params": res["live_params"]}
            logging.info("design %s %s: %s/%s", name, t, res["periods_passed"], res["periods_total"])
        r["passes_all"] = all(r[t]["verdict"] == "PASS" for t in tests)
        rows.append(r)
    out = exam.RESULTS
    (out / "round3.json").write_text(json.dumps({"rows": rows, "dropped": d1 + d2}, indent=2, default=str))
    (out / "round3.md").write_text(to_markdown(rows, d1 + d2))
    print(to_markdown(rows, d1 + d2).split("\n## ")[0])


def to_markdown(rows, dropped) -> str:
    L = ["# Round 3 results (plan: OPTIMIZE2.md)", "",
         "Real daily prices from Yahoo Finance, costs included. Each test: beat equal-weight buy-and-hold on "
         "BOTH Sharpe and max drawdown in more than half the test years.", "",
         "| Design | Exam 2016-today | Hold-out 2003-2011 | 6 new funds 2005-today | Passes all 3? |",
         "|---|---:|---:|---:|:---:|"]
    for r in rows:
        tag = "" if r["eligible"] else " (control)"
        L.append(f"| {r['design']}{tag} | " + " | ".join(f"{r[t]['passed']} of {r[t]['total']}"
                 for t in ("exam", "holdout", "new_funds")) + f" | {'YES' if r['passes_all'] else 'no'} |")
    if dropped:
        L += ["", "Dropped for missing data: " + ", ".join(dropped)]
    win = [r for r in rows if r["eligible"] and r["passes_all"]]
    L.append("")
    if win:
        best = max(win, key=lambda r: sum(r[t]["passed"] for t in ("exam", "holdout", "new_funds")))
        L.append(f"**Winner by the pre-set rule: design {best['design']}.**")
    else:
        L.append("**No eligible design passed all three tests. By the pre-set rule, the search stops.**")
    for r in rows:
        for t, title in (("exam", "Exam"), ("holdout", "Hold-out"), ("new_funds", "6 new funds")):
            L += ["", f"## Design {r['design']}: {title}", "",
                  "| Year | Bot return | B&H return | Bot Sharpe | B&H Sharpe | Bot max drop | B&H max drop | Trades | Brakes | Beat both? |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|"]
            for x in r[t]["rows"]:
                b, h = x["bot"], x["buy_and_hold"]
                L.append(f"| {x['test_period']} | {b['return_pct']:+.1f}% | {h['return_pct']:+.1f}% | {b['sharpe']:.2f} | "
                         f"{h['sharpe']:.2f} | {b['max_drawdown_pct']:.1f}% | {h['max_drawdown_pct']:.1f}% | {x['trades']} | "
                         f"{x['brake_events']} | {'YES' if x['passed'] else 'no'} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    run()
