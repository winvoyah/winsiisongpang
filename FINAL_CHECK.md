# Final check (before any real money)

Answered from the code and the exam runs on 2026-11-30: v2 (current) in [results/exam.md](results/exam.md), v1 in [results/exam_v1.md](results/exam_v1.md).

| Question | Answer | Evidence |
|---|---|---|
| Does the kill switch run before every order? | **Yes** for every new order. Exits and stops are never blocked. | `engine._entries` calls `risk.order_checks` before queueing any buy; `tests/test_brake.py` |
| Did the walk-forward beat buy-and-hold after costs? | **No.** v1: 2 of 11 test years. v2: 0 of 11. It needed 6. The 8 variants of the 2026-12-01 optimization (looser risk rules) managed at best 4 of 11, and at most 2 of 9 on the 2003-2011 hold-out. Round 3 (2026-12-02: stay invested, size by risk, regime dial) also failed all three tests, including 6 never-used funds. Across 13 designs, the bots beat buy-and-hold's drawdown in most years but its Sharpe in only about 1 year in 4. | `results/exam_v1.md`, `results/exam.md`, `results/study.md` |
| Does the regime detector peek at future data? | **No.** Crashing all prices after a date leaves every earlier regime unchanged. | `tests/test_no_lookahead.py` |
| Would it have survived March 2020 and the 2022 bear market? | **Survived, but did not do well.** v2's worst drop was 9.8% in 2020 (buy-and-hold 36.8%) and 8.8% in 2022 (buy-and-hold 15.2%). The 15% brake never fired. It made +0.9% in 2020 and lost 8.7% in 2022. | `results/exam.md` |
| Does it stop when the data feed dies? | **Yes, in the code and tests.** Prices older than 2 bars, or a failed download, trigger the brake. This has not yet been seen on a real server. | `risk.account_checks`, `live.run_daily`, `test_stale_data_triggers_brake` |

## WHY THIS COULD FAIL (most dangerous first)

1. **It does not beat simply holding the funds, in either design.** v1 sat mostly in cash. v2 stayed invested, but
   its trailing stops were hit 201 times in 11 years, selling after dips and buying back higher, so it still
   had a lower Sharpe than holding in every year. Holding only 3 of 6 funds at about 1% risk each also caps how much it can own.
   *Fix:* do not trade it. Any further redesign must pass the same exam, and every retry raises the chance of a lucky pass.
2. **Free data can break or be wrong.** Yahoo Finance is unofficial and can change without notice.
   *Fix:* the stale-data brake already stops trading; add a second price source before relying on it.
3. **Simulated fills are not real fills.** Slippage and commission are estimates.
   *Fix:* 30+ days of paper trading through a real broker's paper account before any live order.
4. **Night-shift tweaks can overfit.** Each idea is chosen on the last 3 years.
   *Fix:* every "apply" re-runs the full walk-forward exam and trading stops if it fails. Approve at most one change a week.
5. **The server can stop silently.** *Fix:* the 08:00 report doubles as a heartbeat. No message means something is wrong. Missed runs catch up after a reboot.
6. **Prices can gap through stops** (as in March 2020), so one loss can exceed 1%.
   *Fix:* no fund can be more than 33% of the account, and the 3% daily and 15% total brakes cap the damage.
7. **Currency.** US funds are valued in CAD, so USD/CAD moves add gains or losses the strategy doesn't control.
   *Fix:* reports show results in CAD. Consider Canadian-listed versions of the US funds.
