# Optimization study (written and committed BEFORE any variant was tested)

Date: 2026-12-01. You asked to optimize after v1 (2 of 11) and v2 (0 of 11) failed, and you allowed
looser risk rules: up to 6 funds and up to 2% risk per trade. The **15% drawdown brake, the 3% daily
brake, the stale-data brake, costs, data and the exam itself are unchanged.**

## Why v1 and v2 failed

Risking 1% per trade with only 3 positions forced either small positions (v1 sat in cash) or tight
stops (v2 was stopped out ~200 times). Simply holding all 6 funds was always more invested and traded less.

## The 8 variants (all of them get reported, not just the best)

All keep v2's regimes and entries, and all sell a fund that enters FREE FALL. The exam still tunes
trend strength (0.3 or 0.6) and the stop width (the two values listed) on the 3 years before each test year.

| # | Funds held at once | Risk per trade | Max per fund | Stop | Stop width (x daily range) | Sell below 200-day average by more than | Other |
|---|---|---|---|---|---|---|---|
| 1 | 6 | 2% | 17% | trailing | 5 or 7 | 0% | |
| 2 | 6 | 2% | 17% | trailing | 5 or 7 | 3% | |
| 3 | 6 | 2% | 17% | fixed at entry | 6 or 8 | 3% | |
| 4 | 6 | 2% | 17% | fixed at entry | 8 or 10 | never (exits only on stop or FREE FALL) | |
| 5 | 3 | 2% | 33% | trailing | 5 or 7 | 3% | |
| 6 | 3 | 2% | 33% | fixed at entry | 6 or 8 | 3% | |
| 7 | 6 | 2% | 17% | trailing | 5 or 7 | 3% | NERVOUS at full size |
| 8 | 6 | 2% | 17% | fixed at entry | 6 or 8 | 3% | regime change needs 5 days, not 3 |

## Pass rules (fixed now, before any result is seen)

A variant passes only if it passes BOTH:

1. **The same exam as before**: 2016 to today, walk-forward, after costs. It must beat buy-and-hold on
   both Sharpe and max drawdown in more than half the test years.
2. **A hold-out test on 2003–2011**, which no version of this bot has ever been run on. It includes the
   2008 crash. Same walk-forward method and the same rule (more than half of the 9 years). ZEB.TO only
   started trading in 2010, and IWM and XEG.TO in 2000–2001. A fund that does not exist yet is simply
   left out, and buy-and-hold keeps its share in cash.

If more than one variant passes, the one with the most years passed across both tests wins (ties go to
fewer trades). If none passes, optimization stops here and the bot stays off. Testing 8 variants makes a
lucky pass more likely than testing 1, which is why the hold-out test is required.
