"""THE EXAM: walk-forward test against buy-and-hold, after costs.

For each test year: tune the settings listed under exam.tuning on the 3 years BEFORE it only,
then trade the test year with those settings, unseen. Slide forward one year and repeat.
The bot passes only if it beats buy-and-hold on BOTH Sharpe and max drawdown in more than
half of the test years. If it fails, live paper trading refuses to start.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import logging
from datetime import date
from pathlib import Path

import pandas as pd

from . import backtest as bt
from . import config as C
from .data import load_cache, load_market

log = logging.getLogger(__name__)
RESULTS = C.ROOT / "results"


def config_fingerprint(path: Path = C.CONFIG_PATH) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def grid(cfg: dict) -> list[dict]:
    t = cfg["exam"]["tuning"]
    keys = list(t)
    return [dict(zip(keys, vals, strict=True)) for vals in itertools.product(*(t[k] for k in keys))]


class Runner:
    """Caches regime calculations per setting combination."""

    def __init__(self, frames, fx, cfg):
        self.frames, self.fx, self.cfg = frames, fx, cfg
        self._inds: dict = {}

    def inds(self, cfg):
        key = json.dumps(cfg["regimes"], sort_keys=True)
        if key not in self._inds:
            self._inds[key] = bt.prepare(self.frames, cfg)
        return self._inds[key]

    def run(self, params: dict, start, end):
        cfg = C.with_params(self.cfg, params)
        eq, eng = bt.run(self.frames, self.fx, cfg, start, end, inds=self.inds(cfg))
        return eq, eng

    def tune(self, start, end) -> tuple[dict, list[dict]]:
        scores = []
        for p in grid(self.cfg):
            eq, _ = self.run(p, start, end)
            m = bt.metrics(eq, self.cfg["starting_capital_cad"])
            scores.append({**p, **m})
        best = max(scores, key=lambda r: (r["sharpe"], -r["max_drawdown_pct"]))
        return {k: best[k] for k in self.cfg["exam"]["tuning"]}, scores


def run_exam(frames, fx, cfg, today: date | None = None, last_test_year: int | None = None) -> dict:
    ex = cfg["exam"]
    cap = cfg["starting_capital_cad"]
    r = Runner(frames, fx, cfg)
    data_end = min(df.index.max() for df in frames.values())
    last_year = last_test_year or data_end.year
    rows, all_trades, curves = [], [], []
    for y in range(ex["first_test_year"], last_year + 1):
        tr_start = pd.Timestamp(f"{y - ex['train_years']}-01-01")
        tr_end = pd.Timestamp(f"{y - 1}-12-31")
        te_start = pd.Timestamp(f"{y}-01-01")
        te_end = min(pd.Timestamp(f"{y + ex['test_years'] - 1}-12-31"), data_end)
        params, _ = r.tune(tr_start, tr_end)
        eq, eng = r.run(params, te_start, te_end)
        if len(eq) < ex["min_test_days"]:
            log.info("Skipping %s: only %d days", y, len(eq))
            continue
        bh = bt.buy_and_hold(frames, fx, cfg, te_start, te_end)
        m, mb = bt.metrics(eq, cap), bt.metrics(bh, cap)
        beat_sharpe = m["sharpe"] > mb["sharpe"]
        beat_dd = m["max_drawdown_pct"] < mb["max_drawdown_pct"]
        n_trades = len(eng.trades)
        wins = sum(1 for t in eng.trades if t["pnl_cad"] > 0)
        brakes = [e["text"] for e in eng.events if e["kind"] == "BRAKE"]
        rows.append({
            "test_period": f"{y}" if te_end.year == y and te_end.month == 12 else f"{y} (to {te_end.date()})",
            "tuned_settings": params,
            "bot": m, "buy_and_hold": mb,
            "beat_sharpe": beat_sharpe, "beat_drawdown": beat_dd, "passed": beat_sharpe and beat_dd,
            "trades": n_trades, "winning_trades": wins, "brake_events": len(brakes),
        })
        for t in eng.trades:
            all_trades.append({"test_period": y, **t})
        curves.append(pd.DataFrame({"bot": eq, "buy_and_hold": bh}))
    passed = sum(1 for x in rows if x["passed"])
    verdict = "PASS" if passed > len(rows) / 2 else "FAIL"
    # Settings for live paper trading: tuned on the most recent training window.
    live_params, live_scores = r.tune(data_end - pd.DateOffset(years=ex["train_years"]), data_end)
    return {
        "verdict": verdict,
        "periods_passed": passed,
        "periods_total": len(rows),
        "rows": rows,
        "live_params": live_params,
        "data_start": str(min(df.index.min() for df in frames.values()).date()),
        "data_end": str(data_end.date()),
        "run_date": str(today or date.today()),
        "config_fingerprint": config_fingerprint(),
        "costs": {"commission_per_order": cfg["commission_per_order"], "slippage_pct": cfg["slippage_pct"]},
        "_trades": all_trades,
        "_curves": pd.concat(curves) if curves else pd.DataFrame(),
    }


def to_markdown(res: dict) -> str:
    L = [f"# Exam result: {res['verdict']}", "",
         f"The bot beat buy-and-hold on BOTH Sharpe and max drawdown in **{res['periods_passed']} of "
         f"{res['periods_total']}** test years. It needs more than half to pass.", "",
         f"Real daily prices from Yahoo Finance, {res['data_start']} to {res['data_end']}. "
         f"Exam run on {res['run_date']}. Costs included: ${res['costs']['commission_per_order']:.2f} per order "
         f"and {res['costs']['slippage_pct']}% slippage per fill (both estimates). Buy-and-hold = equal amounts "
         f"of all 6 funds bought on the first day of each test year, in CAD.", "",
         "| Test year | Bot return | B&H return | Bot Sharpe | B&H Sharpe | Bot max drop | B&H max drop | Trades | Brakes | Beat both? |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|"]
    for x in res["rows"]:
        b, h = x["bot"], x["buy_and_hold"]
        L.append(f"| {x['test_period']} | {b['return_pct']:+.1f}% | {h['return_pct']:+.1f}% | {b['sharpe']:.2f} | "
                 f"{h['sharpe']:.2f} | {b['max_drawdown_pct']:.1f}% | {h['max_drawdown_pct']:.1f}% | "
                 f"{x['trades']} | {x['brake_events']} | {'YES' if x['passed'] else 'no'} |")
    L += ["", "Settings the exam chose for each year (tuned only on the 3 years before it):", ""]
    for x in res["rows"]:
        L.append(f"- {x['test_period']}: " + ", ".join(f"{k} = {v}" for k, v in x["tuned_settings"].items()))
    L += ["", "Settings for live paper trading (tuned on the latest 3 years): "
          + ", ".join(f"{k} = {v}" for k, v in res["live_params"].items()), ""]
    if res["verdict"] == "FAIL":
        L += ["**The bot refuses to paper trade with these settings.** It did not beat simply holding the funds "
              "often enough. That is the exam doing its job."]
    else:
        L += ["The bot is allowed to start paper trading. Passing the exam is not a promise of future profit."]
    return "\n".join(L) + "\n"


def save(res: dict, out: Path = RESULTS) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "exam.md").write_text(to_markdown(res))
    clean = {k: v for k, v in res.items() if not k.startswith("_")}
    (out / "exam.json").write_text(json.dumps(clean, indent=2, default=str))
    pd.DataFrame(res["_trades"]).to_csv(out / "exam_trades.csv", index=False)
    if not res["_curves"].empty:
        res["_curves"].round(2).to_csv(out / "exam_equity.csv")


def load_result(out: Path = RESULTS) -> dict | None:
    p = out / "exam.json"
    return json.loads(p.read_text()) if p.exists() else None


def gate(cfg_path: Path = C.CONFIG_PATH, out: Path = RESULTS) -> tuple[bool, str]:
    """Live trading is only allowed after a PASS on the current config.yaml."""
    res = load_result(out)
    if res is None:
        return False, "No exam result yet. Run the exam first."
    if res["config_fingerprint"] != config_fingerprint(cfg_path):
        return False, "config.yaml changed since the last exam. The exam must be re-run."
    if res["verdict"] != "PASS":
        return False, (f"The bot failed the exam ({res['periods_passed']} of {res['periods_total']} test years). "
                       "See results/exam.md.")
    return True, "Exam passed on the current settings."


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the walk-forward exam")
    ap.add_argument("--cache", type=Path, help="read prices from this folder instead of downloading")
    ap.add_argument("--save-cache", type=Path, help="save downloaded prices here")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    cfg = C.load()
    if a.cache:
        frames, fx = load_cache(a.cache, cfg["watchlist"])
    else:
        frames, fx = load_market(cfg, cache_dir=a.save_cache)
    res = run_exam(frames, fx, cfg)
    save(res)
    print(to_markdown(res))


if __name__ == "__main__":
    main()
