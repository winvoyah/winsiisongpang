"""Optimization study: the 8 variants fixed in OPTIMIZE.md, each run through
(1) the normal exam (2016 to today) and (2) a hold-out exam on 2003-2011.
Every result is reported. Nothing here changes config.yaml."""

from __future__ import annotations

import copy
import json
import logging

import pandas as pd

from . import config as C
from . import exam
from .data import load_market

BASE = {"max_open_positions": 6, "risk_per_trade_pct": 2, "max_position_pct": 17}

VARIANTS = {
    1: {**BASE, "calm.trailing": True, "tuning.trail_atr": [5.0, 7.0], "exits.sma200_buffer_pct": 0},
    2: {**BASE, "calm.trailing": True, "tuning.trail_atr": [5.0, 7.0], "exits.sma200_buffer_pct": 3},
    3: {**BASE, "calm.trailing": False, "tuning.trail_atr": [6.0, 8.0], "exits.sma200_buffer_pct": 3},
    4: {**BASE, "calm.trailing": False, "tuning.trail_atr": [8.0, 10.0], "exits.sma200_buffer_pct": 100},
    5: {"max_open_positions": 3, "risk_per_trade_pct": 2, "max_position_pct": 33,
        "calm.trailing": True, "tuning.trail_atr": [5.0, 7.0], "exits.sma200_buffer_pct": 3},
    6: {"max_open_positions": 3, "risk_per_trade_pct": 2, "max_position_pct": 33,
        "calm.trailing": False, "tuning.trail_atr": [6.0, 8.0], "exits.sma200_buffer_pct": 3},
    7: {**BASE, "calm.trailing": True, "tuning.trail_atr": [5.0, 7.0], "exits.sma200_buffer_pct": 3,
        "nervous.size_factor": 1.0},
    8: {**BASE, "calm.trailing": False, "tuning.trail_atr": [6.0, 8.0], "exits.sma200_buffer_pct": 3,
        "regimes.confirm_bars": 5},
}

HOLDOUT = {"start": "1999-01-01", "end": "2011-12-31", "first_test_year": 2003, "last_test_year": 2011}


def apply_variant(cfg: dict, v: dict) -> dict:
    out = copy.deepcopy(cfg)
    out.setdefault("exits", {})
    for k, val in v.items():
        if k.startswith("tuning."):
            out["exam"]["tuning"][k.split(".", 1)[1]] = val
        elif "." in k:
            sec, key = k.split(".", 1)
            out.setdefault(sec, {})[key] = val
        else:
            out[k] = val
        if k == "tuning.trail_atr":
            out["calm"]["trail_atr"] = val[0]
    C.validate(out)
    return out


def _slice(frames, fx, start, end):
    f = {s: df.loc[start:end] for s, df in frames.items()}
    f = {s: df for s, df in f.items() if len(df)}
    return f, fx.loc[start:end]


def run_study(frames, fx, cfg) -> list[dict]:
    main_f, main_fx = _slice(frames, fx, cfg["exam"]["data_start"], None)
    ho_f, ho_fx = _slice(frames, fx, HOLDOUT["start"], HOLDOUT["end"])
    rows = []
    for n, v in VARIANTS.items():
        vc = apply_variant(cfg, v)
        a = exam.run_exam(main_f, main_fx, vc)
        hc = copy.deepcopy(vc)
        hc["exam"]["first_test_year"] = HOLDOUT["first_test_year"]
        b = exam.run_exam(ho_f, ho_fx, hc, last_test_year=HOLDOUT["last_test_year"])
        trades = sum(r["trades"] for r in a["rows"])
        rows.append({"variant": n, "settings": v,
                     "exam_passed": a["periods_passed"], "exam_total": a["periods_total"],
                     "holdout_passed": b["periods_passed"], "holdout_total": b["periods_total"],
                     "passes_both": a["verdict"] == "PASS" and b["verdict"] == "PASS",
                     "trades_2016_on": trades, "exam_rows": a["rows"], "holdout_rows": b["rows"],
                     "live_params": a["live_params"]})
        logging.info("variant %s: exam %s/%s, hold-out %s/%s", n, a["periods_passed"], a["periods_total"],
                     b["periods_passed"], b["periods_total"])
    return rows


def to_markdown(rows) -> str:
    L = ["# Optimization study results", "",
         "All 8 variants from OPTIMIZE.md, each through the normal exam (2016 to today) and the hold-out "
         "exam (2003-2011). Real daily prices from Yahoo Finance, costs included. A variant must beat "
         "buy-and-hold on BOTH Sharpe and max drawdown in more than half the years of BOTH tests.", "",
         "| Variant | Exam 2016-today | Hold-out 2003-2011 | Trades since 2016 | Passes both? |",
         "|---|---:|---:|---:|:---:|"]
    for r in rows:
        L.append(f"| {r['variant']} | {r['exam_passed']} of {r['exam_total']} | {r['holdout_passed']} of "
                 f"{r['holdout_total']} | {r['trades_2016_on']} | {'YES' if r['passes_both'] else 'no'} |")
    win = [r for r in rows if r["passes_both"]]
    L.append("")
    if win:
        best = max(win, key=lambda r: (r["exam_passed"] + r["holdout_passed"], -r["trades_2016_on"]))
        L.append(f"**Winner by the pre-set rule: variant {best['variant']}.**")
    else:
        L.append("**No variant passed both tests. By the pre-set rule, optimization stops and the bot stays off.**")
    for r in rows:
        L += ["", f"## Variant {r['variant']}", "",
              "| Test year | Bot return | B&H return | Bot Sharpe | B&H Sharpe | Bot max drop | B&H max drop | Beat both? |",
              "|---|---:|---:|---:|---:|---:|---:|:---:|"]
        for x in r["holdout_rows"] + r["exam_rows"]:
            b, h = x["bot"], x["buy_and_hold"]
            L.append(f"| {x['test_period']} | {b['return_pct']:+.1f}% | {h['return_pct']:+.1f}% | {b['sharpe']:.2f} | "
                     f"{h['sharpe']:.2f} | {b['max_drawdown_pct']:.1f}% | {h['max_drawdown_pct']:.1f}% | "
                     f"{'YES' if x['passed'] else 'no'} |")
    return "\n".join(L) + "\n"


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    cfg = C.load()
    frames, fx = load_market(cfg, start=HOLDOUT["start"])
    rows = run_study(frames, fx, cfg)
    out = exam.RESULTS
    out.mkdir(exist_ok=True)
    (out / "study.md").write_text(to_markdown(rows))
    (out / "study.json").write_text(json.dumps(rows, indent=2, default=str))
    print(to_markdown(rows).split("\n## ")[0])


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    main()
