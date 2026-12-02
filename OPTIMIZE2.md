# Deeper search, round 3 (written and committed BEFORE any result)

Date: 2026-12-02. You asked to dig deeper. Rounds 1–2 (10 designs) all failed the same way: they
switched whole positions in and out, so they sat in cash or got stopped out in normal rising years.
This round tries a different family of ideas instead of more tweaks.

## The idea: stay invested, size by risk, use regimes as a dial

- **Hold all 6 funds by default.**
- **Size each fund by its risk.** Each fund gets a wide trailing stop (k x its daily range) and is sized
  so that hitting the stop would lose 2% of the account. Calm funds get more money, jumpy ones less.
  Total invested is capped at 100% (no borrowing), and at most 34% in any one fund.
- **Regime dial per fund:** CALM and RANGING full size, NERVOUS half size, FREE FALL zero.
- **Rebalance** on the first trading day of each month, and whenever a fund's regime changes. Trades
  smaller than 2% of the account are skipped to save costs.
- Every emergency brake is unchanged: 15% drawdown OFF until restarted by hand, 3% daily loss, stale
  data, at most 6 positions, a stop on every order.
- The exam tunes only k (8 or 12) on the 3 years before each test year.

## The 3 designs

| Design | What it is | Eligible to win? |
|---|---|---|
| A | The idea above | yes |
| B | A, plus half size for any fund below its 200-day average | yes |
| C | Risk sizing only, no regime dial (a control: shows whether the regimes add anything) | **no** |

## Pass rules (fixed now)

A winner (A or B) must pass ALL THREE tests. Each is the same walk-forward exam with the same rule:
beat equal-weight buy-and-hold on BOTH Sharpe and max drawdown in more than half the test years.

1. **Exam**: the 6 funds, 2016 to today.
2. **Hold-out**: the 6 funds, 2003–2011. (Already used once, in round 2, for other designs.)
3. **New, never used: 6 different funds**, 2005 to today: DIA (Dow 30), MDY (US mid-caps), EFA
   (international), XIC.TO (whole TSX), XFN.TO (Canadian financials), XMA.TO (Canadian materials).
   If Yahoo has no data for one of them, it is dropped and that is reported.

If both pass, the one with the most years passed across all three wins. If neither passes, the search
stops and I report that plainly.

An honest note in advance: beating buy-and-hold on drawdown is partly easier for any design that holds
some cash. That is why Sharpe (return per unit of risk, which cash does not improve) must ALSO be beaten
every counted year, and why returns are shown next to buy-and-hold for every year.
