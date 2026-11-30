"""NERVOUS -> HALF SIZE, WIDER STOPS, FEWER ENTRIES

ENTRY: buy at the next open only on a deep dip inside a long-term uptrend, when BOTH are true:
  - the price is above its 200-day average,
  - today's close is below the 20-day average minus 2.5 standard deviations (nervous.band_width_sd).
  (A deeper dip than RANGING needs, so it trades less often.)
STOP:  4 x the average daily range below the entry (nervous.stop_atr). It does not move.
EXIT:  the price closes back at or above its 20-day average, OR the stop is hit,
       OR the trade is 10 trading days old (nervous.max_hold_days).
SIZE:  HALF size (nervous.size_factor): lose about 0.5% of the account if the stop is hit.
"""

NAME = "half-size dip buying"
SECTION = "nervous"


def size_factor(cfg):
    return cfg["nervous"]["size_factor"]


def wants_entry(row, cfg) -> bool:
    return (row["close"] > row["sma200"]
            and row["close"] < row["sma20"] - cfg["nervous"]["band_width_sd"] * row["sd20"])


def stop_distance(row, cfg) -> float:
    return cfg["nervous"]["stop_atr"] * row["atr"]


def new_stop(row, pos, cfg) -> float:
    return pos["stop"]


def wants_exit(row, pos, cfg) -> str | None:
    if row["close"] >= row["sma20"]:
        return "back to the 20-day average"
    if pos["bars_held"] >= cfg["nervous"]["max_hold_days"]:
        return "held the maximum number of days"
    return None
