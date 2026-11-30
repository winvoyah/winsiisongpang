"""NIGHT SHIFT (02:00 Whitehorse). Reviews recent trading and suggests up to 3 improvements.

It NEVER changes anything by itself. You reply on Telegram with "apply 1" (or 2, 3) or "skip".
On "apply N" it changes exactly that one setting in config.yaml, re-runs the full exam,
and logs the change in CHANGELOG.md with the date and the reason. If the re-run exam fails,
the bot stops paper trading until settings pass again.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from . import backtest as bt
from . import config as C
from . import exam, telegram
from .data import load_market
from .live import STATE, live_cfg, lock

log = logging.getLogger(__name__)
CHANGELOG = C.ROOT / "CHANGELOG.md"
PROPOSALS = STATE / "proposals.json"

# Small, single-setting nudges the night shift may test. (name, change, why it might help)
CANDIDATES = [
    ("ranging_stop_atr", +0.5, "range trades were stopped out and then recovered", "stops"),
    ("nervous_stop_atr", +1.0, "nervous-market trades were stopped out and then recovered", "stops"),
    ("ranging_stop_atr", -0.5, "range trades lost too much before their stop", "losses"),
    ("free_fall_drop_pct", -2, "FREE FALL was recognised too late", "misread"),
    ("free_fall_drop_pct", +2, "FREE FALL was called on ordinary dips", "misread"),
    ("nervous_vol_rank", -5, "NERVOUS was recognised too late", "misread"),
    ("nervous_vol_rank", +5, "NERVOUS was called too often in quiet markets", "misread"),
    ("calm_max_hold_days", +10, "trend trades were closed while the trend was still going", "exits"),
    ("calm_max_hold_days", -10, "trend trades gave back gains by being held too long", "exits"),
]


def review(frames, inds, trades: pd.DataFrame, events: list[dict], since: pd.Timestamp) -> dict:
    """Finds misread regimes, stops that were too tight, and rule breaks."""
    misread, tight, broke = [], [], []
    for s, ind in inds.items():
        recent = ind.loc[ind.index > since]
        for d, row in recent.iterrows():
            i = ind.index.get_loc(d)
            if i == 0:
                continue
            prev = ind.iloc[i - 1]
            move = (row["close"] - prev["close"]) / prev["atr"] if prev["atr"] else 0
            if prev["regime"] == "CALM" and move < -2.5:
                misread.append(f"{s} {d.date()}: called CALM, then fell {abs(move):.1f}x its normal daily range")
            if prev["regime"] == "RANGING" and abs(move) > 3:
                misread.append(f"{s} {d.date()}: called RANGING, then moved {abs(move):.1f}x its normal daily range")
    if not trades.empty:
        st = trades[(trades["reason"] == "stop hit")
                    & (pd.to_datetime(trades["exit_date"]) > since - pd.Timedelta(days=14))]
        for _, t in st.iterrows():
            after = frames[t["symbol"]]["Close"].loc[pd.Timestamp(t["exit_date"]):].iloc[1:6]
            if len(after) and after.max() > t["entry_price"]:
                tight.append(f"{t['symbol']} stopped out {t['exit_date']} at {t['exit_price']:.2f}, "
                             f"then recovered above its entry {t['entry_price']:.2f} within 5 days")
    for e in events:
        if e["kind"] in ("BRAKE", "SKIP") and pd.Timestamp(e["date"]) > since:
            broke.append(f"{e['date']}: {e['text']}")
    return {"misread": misread, "stops_too_tight": tight, "rule_breaks": broke}


def propose(frames, fx, cfg_live: dict, findings: dict, end: pd.Timestamp, max_n: int = 3) -> list[dict]:
    """Back-test each nudge on the last 3 years; keep ones that raise Sharpe without a deeper drawdown."""
    start = end - pd.DateOffset(years=cfg_live["exam"]["train_years"])
    cap = cfg_live["starting_capital_cad"]
    base_eq, _ = bt.run(frames, fx, cfg_live, start, end)
    base = bt.metrics(base_eq, cap)
    focus = {"stops": bool(findings["stops_too_tight"]), "misread": bool(findings["misread"])}
    out = []
    for name, delta, why, kind in CANDIDATES:
        old = C.get_param(cfg_live, name)
        new = round(old + delta, 2)
        if new <= 0:
            continue
        cand = C.with_params(cfg_live, {name: new})
        eq, _ = bt.run(frames, fx, cand, start, end)
        m = bt.metrics(eq, cap)
        gain = m["sharpe"] - base["sharpe"]
        if gain >= 0.05 and m["max_drawdown_pct"] <= base["max_drawdown_pct"]:
            out.append({"setting": name, "old": old, "new": new, "reason": why,
                        "related_to_today": focus.get(kind, False), "before": base, "after": m,
                        "gain": round(gain, 2)})
    out.sort(key=lambda p: (p["related_to_today"], p["gain"]), reverse=True)
    for i, p in enumerate(out[:max_n], 1):
        p["number"] = i
    return out[:max_n]


def fmt_proposal(p: dict) -> str:
    b, a = p["before"], p["after"]
    return (f"{p['number']}. Change {p['setting']} from {p['old']} to {p['new']}: {p['reason']}. "
            f"Last 3 years: Sharpe {b['sharpe']} -> {a['sharpe']}, max drop {b['max_drawdown_pct']}% -> "
            f"{a['max_drawdown_pct']}%, return {b['return_pct']}% -> {a['return_pct']}%.")


def run_nightly() -> None:
    with lock():
        cfg = live_cfg()
        frames, fx = load_market(cfg)
        inds = bt.prepare(frames, cfg)
        tp = STATE / "trades.csv"
        trades = pd.read_csv(tp) if tp.exists() else pd.DataFrame()
        ep = STATE / "events.jsonl"
        events = [json.loads(x) for x in ep.read_text().splitlines()] if ep.exists() else []
        since = pd.Timestamp(date.today()) - pd.Timedelta(days=3)
        findings = review(frames, inds, trades, events, since)
        end = min(df.index.max() for df in frames.values())
        props = propose(frames, fx, cfg, findings, end)
        PROPOSALS.write_text(json.dumps({"date": str(date.today()), "findings": findings,
                                         "proposals": props}, indent=2, default=str))
    lines = ["NIGHT SHIFT review"]
    for k, title in [("misread", "Regimes misread"), ("stops_too_tight", "Stops too tight"),
                     ("rule_breaks", "Brakes / rule breaks")]:
        lines.append(f"{title}: " + ("; ".join(findings[k][:5]) if findings[k] else "none"))
    if props:
        lines.append("Ideas (nothing changes unless you reply \"apply 1\", \"apply 2\", \"apply 3\" or \"skip\"):")
        lines += [fmt_proposal(p) for p in props]
    else:
        lines.append("No change tested better than the current settings. Nothing to approve.")
    telegram.send("\n".join(lines))


def apply(number: int) -> str:
    with lock():
        if not PROPOSALS.exists():
            return "There are no pending ideas."
        data = json.loads(PROPOSALS.read_text())
        match = [p for p in data["proposals"] if p["number"] == number]
        if not match:
            return f"There is no idea number {number}."
        p = match[0]
        section, key = C.PARAM_LOCATIONS[p["setting"]]
        old_line, new_line = C.set_value(C.CONFIG_PATH, section, key, p["new"])
        _log_change(f"Applied night-shift idea {number} (approved by you on Telegram)", p["reason"],
                    old_line, new_line, fmt_proposal(p))
        PROPOSALS.unlink()
    cfg = C.load()
    frames, fx = load_market(cfg)
    res = exam.run_exam(frames, fx, cfg)
    exam.save(res)
    _log_change("Re-ran the exam after the change", "required after every change", "", "",
                f"Exam: {res['verdict']} ({res['periods_passed']} of {res['periods_total']} test years)")
    msg = f"Applied: {new_line.strip()}. Exam re-run: {res['verdict']} ({res['periods_passed']}/{res['periods_total']})."
    if res["verdict"] != "PASS":
        msg += " The bot will NOT paper trade until settings pass the exam again."
    return msg


def skip() -> str:
    if PROPOSALS.exists():
        PROPOSALS.unlink()
        _log_change("Skipped tonight's ideas", "your reply", "", "", "")
    return "Skipped. Nothing was changed."


def _log_change(what: str, reason: str, old: str, new: str, detail: str) -> None:
    new_file = not CHANGELOG.exists()
    with open(CHANGELOG, "a") as f:
        if new_file:
            f.write("# Settings change log\n\nEvery change to config.yaml, with the date and the reason.\n\n")
        f.write(f"## {datetime.now():%Y-%m-%d %H:%M} — {what}\n- Reason: {reason}\n")
        if old or new:
            f.write(f"- Before: `{old.strip()}`\n- After: `{new.strip()}`\n")
        if detail:
            f.write(f"- {detail}\n")
        f.write("\n")


def pending_summary() -> list[str]:
    if not PROPOSALS.exists():
        return []
    return [fmt_proposal(p) for p in json.loads(Path(PROPOSALS).read_text())["proposals"]]
