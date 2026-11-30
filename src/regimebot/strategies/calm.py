"""CALM -> TREND FOLLOWING WITH A TRAILING STOP

ENTRY: buy at the next open when ALL are true at today's close:
  - the 50-day average is rising (trend slope above zero),
  - the price is above its 50-day average,
  - the price closed at a new 10-day high.
STOP:  3 x the average daily range below the entry (calm.trail_atr in config.yaml).
       Each day it moves UP to 3 x daily range below the highest close since entry. It never moves down.
EXIT:  the stop is hit, OR the trade is 30 trading days old (calm.max_hold_days).
SIZE:  full size: lose about 1% of the account if the stop is hit, never more than 33% of the account in one fund.
"""

NAME = "trend following"
SECTION = "calm"


def size_factor(cfg):
    return 1.0


def wants_entry(row, cfg) -> bool:
    return row["trend"] > 0 and row["close"] > row["sma50"] and row["close"] > row["prior_high10"]


def stop_distance(row, cfg) -> float:
    return cfg["calm"]["trail_atr"] * row["atr"]


def new_stop(row, pos, cfg) -> float:
    return max(pos["stop"], pos["high_close"] - cfg["calm"]["trail_atr"] * row["atr"])


def wants_exit(row, pos, cfg) -> str | None:
    if pos["bars_held"] >= cfg["calm"]["max_hold_days"]:
        return "held the maximum number of days"
    return None
