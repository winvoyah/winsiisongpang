# Exam result: FAIL

The bot beat buy-and-hold on BOTH Sharpe and max drawdown in **0 of 11** test years. It needs more than half to pass.

Real daily prices from Yahoo Finance, 2012-01-03 to 2026-11-30. Exam run on 2026-12-01. Costs included: $1.00 per order and 0.1% slippage per fill (both estimates). Buy-and-hold = equal amounts of all 6 funds bought on the first day of each test year, in CAD.

| Test year | Bot return | B&H return | Bot Sharpe | B&H Sharpe | Bot max drop | B&H max drop | Trades | Brakes | Beat both? |
|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| 2016 | +1.8% | +21.2% | 0.35 | 1.35 | 5.1% | 10.6% | 21 | 0 | no |
| 2017 | +4.8% | +8.6% | 0.64 | 0.94 | 9.0% | 7.5% | 17 | 0 | no |
| 2018 | -3.7% | -6.2% | -0.80 | -0.36 | 7.7% | 20.3% | 18 | 0 | no |
| 2019 | +6.3% | +22.6% | 1.11 | 1.77 | 4.8% | 9.3% | 17 | 0 | no |
| 2020 | +0.9% | +8.2% | 0.16 | 0.40 | 9.8% | 36.8% | 22 | 0 | no |
| 2021 | +6.0% | +36.0% | 0.88 | 2.14 | 3.7% | 5.6% | 20 | 0 | no |
| 2022 | -8.7% | -4.3% | -2.28 | -0.10 | 8.8% | 15.2% | 29 | 0 | no |
| 2023 | +5.2% | +18.2% | 0.79 | 1.31 | 4.8% | 7.3% | 25 | 0 | no |
| 2024 | +15.4% | +25.6% | 1.76 | 1.97 | 4.1% | 6.9% | 29 | 0 | no |
| 2025 | -2.3% | +19.6% | -0.46 | 1.13 | 8.2% | 18.1% | 20 | 0 | no |
| 2026 (to 2026-11-30) | -0.1% | +19.9% | 0.01 | 1.56 | 5.3% | 10.4% | 26 | 0 | no |

Settings the exam chose for each year (tuned only on the 3 years before it):

- 2016: trend_strength = 0.3, trail_atr = 4.0
- 2017: trend_strength = 0.6, trail_atr = 4.0
- 2018: trend_strength = 0.6, trail_atr = 4.0
- 2019: trend_strength = 0.3, trail_atr = 4.0
- 2020: trend_strength = 0.3, trail_atr = 4.0
- 2021: trend_strength = 0.3, trail_atr = 4.0
- 2022: trend_strength = 0.3, trail_atr = 3.0
- 2023: trend_strength = 0.3, trail_atr = 3.0
- 2024: trend_strength = 0.3, trail_atr = 3.0
- 2025: trend_strength = 0.3, trail_atr = 3.0
- 2026 (to 2026-11-30): trend_strength = 0.3, trail_atr = 3.0

Settings for live paper trading (tuned on the latest 3 years): trend_strength = 0.3, trail_atr = 3.0

**The bot refuses to paper trade with these settings.** It did not beat simply holding the funds often enough. That is the exam doing its job.
