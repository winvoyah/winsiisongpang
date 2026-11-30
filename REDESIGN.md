# Redesign v2 (written and committed BEFORE it was tested)

Date: 2026-11-30. You approved one honest redesign after v1 failed its exam (2 of 11 years,
see [results/exam_v1.md](results/exam_v1.md)). This file fixes the plan in advance. The exam, the
pass rule, the costs, the data, the brake and the 1% risk limit are **unchanged**. Whatever the result,
it is reported as-is, and no further redesign is tried without your say-so.

## What v1 got wrong

It waited for a breakout or a dip before buying and held for at most 7–30 days, so it sat mostly in cash
and missed most of every rising year.

## The one main idea of v2

**Stay invested while markets are calm, and use the regimes only to step aside.**

| Regime | v1 | v2 |
|---|---|---|
| CALM | buy only on a new 10-day high, sell after 30 days | own the fund while it is above its 50- and 200-day averages and trending up |
| RANGING | buy only below the bottom of the range, sell at the middle | own the fund while it is above its 200-day average |
| NERVOUS | half size, deep dips only | half size, only above its 50- and 200-day averages, wider stop |
| FREE FALL | no new trades, tighter stops | **sell that fund at the next open** and buy nothing in it |

Every position still has a trailing stop (3 or 4 x daily range, chosen by the exam; one more in NERVOUS) and is also sold if the price
closes below its 200-day average. No time limit on holding. With at most 3 positions and 1% risk per trade,
when more than 3 funds qualify the bot picks the 3 with the strongest trend.

The exam tunes only 2 settings, each with 2 choices, on the 3 years before each test year:
trend strength (0.3 or 0.6) and the trailing stop (3 or 4 x daily range).
