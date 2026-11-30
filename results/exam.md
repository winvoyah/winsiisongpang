# Exam result: FAIL

The bot beat buy-and-hold on BOTH Sharpe and max drawdown in **2 of 11** test years. It needs more than half to pass.

Real daily prices from Yahoo Finance, 2012-01-03 to 2026-11-30. Exam run on 2026-11-30. Costs included: $1.00 per order and 0.1% slippage per fill (both estimates). Buy-and-hold = equal amounts of all 6 funds bought on the first day of each test year, in CAD.

| Test year | Bot return | B&H return | Bot Sharpe | B&H Sharpe | Bot max drop | B&H max drop | Trades | Brakes | Beat both? |
|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| 2016 | -7.0% | +21.2% | -0.93 | 1.35 | 11.8% | 10.6% | 35 | 0 | no |
| 2017 | +3.0% | +8.6% | 0.54 | 0.94 | 4.7% | 7.5% | 40 | 0 | no |
| 2018 | -7.0% | -6.2% | -1.11 | -0.36 | 10.6% | 20.3% | 34 | 0 | no |
| 2019 | +6.2% | +22.6% | 0.99 | 1.77 | 5.5% | 9.3% | 30 | 0 | no |
| 2020 | -0.6% | +8.2% | -0.06 | 0.40 | 9.5% | 36.8% | 25 | 0 | no |
| 2021 | +4.2% | +36.0% | 0.55 | 2.14 | 5.2% | 5.6% | 43 | 0 | no |
| 2022 | -8.0% | -4.3% | -1.13 | -0.10 | 8.8% | 15.2% | 25 | 0 | no |
| 2023 | +10.2% | +18.2% | 1.48 | 1.31 | 3.8% | 7.3% | 25 | 0 | YES |
| 2024 | +9.4% | +25.6% | 1.30 | 1.97 | 4.7% | 6.9% | 35 | 0 | no |
| 2025 | +9.5% | +19.6% | 1.56 | 1.13 | 3.0% | 18.1% | 33 | 0 | YES |
| 2026 (to 2026-11-30) | -3.0% | +20.0% | -0.48 | 1.57 | 4.9% | 10.4% | 34 | 0 | no |

Settings the exam chose for each year (tuned only on the 3 years before it):

- 2016: trend_strength = 0.3, trail_atr = 2.5, band_width_sd = 2.0
- 2017: trend_strength = 0.6, trail_atr = 2.5, band_width_sd = 2.0
- 2018: trend_strength = 0.6, trail_atr = 3.5, band_width_sd = 2.0
- 2019: trend_strength = 0.6, trail_atr = 3.5, band_width_sd = 2.0
- 2020: trend_strength = 0.6, trail_atr = 3.5, band_width_sd = 2.0
- 2021: trend_strength = 0.6, trail_atr = 2.5, band_width_sd = 2.0
- 2022: trend_strength = 0.6, trail_atr = 3.5, band_width_sd = 2.0
- 2023: trend_strength = 0.3, trail_atr = 2.5, band_width_sd = 2.0
- 2024: trend_strength = 0.3, trail_atr = 2.5, band_width_sd = 2.0
- 2025: trend_strength = 0.3, trail_atr = 2.5, band_width_sd = 2.0
- 2026 (to 2026-11-30): trend_strength = 0.6, trail_atr = 3.5, band_width_sd = 2.0

Settings for live paper trading (tuned on the latest 3 years): trend_strength = 0.3, trail_atr = 3.5, band_width_sd = 2.0

**The bot refuses to paper trade with these settings.** It did not beat simply holding the funds often enough. That is the exam doing its job.
