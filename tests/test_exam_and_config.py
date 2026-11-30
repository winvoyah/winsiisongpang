import shutil

from regimebot import backtest as bt
from regimebot import config as C
from regimebot import exam


def test_exam_runs_and_compares_to_buy_and_hold(cfg, market):
    frames, fx = market
    cfg = dict(cfg)
    cfg["exam"] = {**cfg["exam"], "first_test_year": 2024, "tuning": {"trend_strength": [0.5],
                                                                        "trail_atr": [3.0], "band_width_sd": [2.0]}}
    res = exam.run_exam(frames, fx, cfg)
    assert res["verdict"] in ("PASS", "FAIL")
    assert res["periods_total"] == 3
    md = exam.to_markdown(res)
    assert "B&H" in md and "Beat both?" in md


def test_costs_make_results_worse(cfg, market):
    frames, fx = market
    free = {**cfg, "commission_per_order": 0.0, "slippage_pct": 0.0}
    a, _ = bt.run(frames, fx, free, "2020-01-01", "2021-12-31")
    b, _ = bt.run(frames, fx, cfg, "2020-01-01", "2021-12-31")
    assert b.iloc[-1] < a.iloc[-1]


def test_set_value_changes_one_line_and_keeps_comments(tmp_path):
    p = tmp_path / "config.yaml"
    shutil.copy(C.CONFIG_PATH, p)
    before = p.read_text().splitlines()
    old, new = C.set_value(p, "ranging", "stop_atr", 2.0)
    after = p.read_text().splitlines()
    diff = [i for i, (x, y) in enumerate(zip(before, after, strict=True)) if x != y]
    assert len(diff) == 1
    assert "# tight stop" in after[diff[0]] and "2.0" in after[diff[0]]
    assert C.load(p)["ranging"]["stop_atr"] == 2.0
    assert C.load(p)["nervous"]["stop_atr"] == 4.0  # same key in another section untouched


def test_gate_refuses_without_pass(tmp_path):
    ok, why = exam.gate(out=tmp_path)
    assert not ok and "No exam" in why


def test_only_paper_mode_allowed(cfg):
    import pytest
    bad = {**cfg, "mode": "live"}
    with pytest.raises(ValueError):
        C.validate(bad)
