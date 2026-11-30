"""CALM -> STAY INVESTED IN THE TREND (v2)

ENTRY: buy at the next open when ALL are true at today's close:
  - the 50-day average is rising (trend slope above zero),
  - the price is above its 50-day average AND its 200-day average.
STOP:  a trailing stop calm.trail_atr x the average daily range below the highest close since entry
       (3 or 4, chosen by the exam). It only moves up.
EXIT:  the stop is hit, OR the price closes below its 200-day average, OR the fund enters FREE FALL.
       No time limit.
SIZE:  lose about 1% of the account if the stop is hit, never more than 33% of the account in one fund.
"""

NAME = "trend holding"
SECTION = "calm"


def size_factor(cfg):
    return 1.0


def wants_entry(row, cfg) -> bool:
    return row["trend"] > 0 and row["close"] > row["sma50"] and row["close"] > row["sma200"]


def stop_distance(row, cfg) -> float:
    return cfg["calm"]["trail_atr"] * row["atr"]


def new_stop(row, pos, cfg) -> float:
    return max(pos["stop"], pos["high_close"] - cfg["calm"]["trail_atr"] * row["atr"])


def wants_exit(row, pos, cfg) -> str | None:
    if row["close"] < row["sma200"]:
        return "closed below its 200-day average"
    return None
