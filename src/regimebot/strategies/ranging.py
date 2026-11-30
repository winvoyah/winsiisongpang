"""RANGING -> MEAN REVERSION AT THE EDGES OF THE RANGE, TIGHT STOPS

ENTRY: buy at the next open when today's close is below the bottom edge of the range:
       the 20-day average minus 2 standard deviations (ranging.band_width_sd in config.yaml).
STOP:  1.5 x the average daily range below the entry (ranging.stop_atr). It does not move.
EXIT:  the price closes back at or above its 20-day average (the middle of the range),
       OR the stop is hit, OR the trade is 7 trading days old (ranging.max_hold_days).
SIZE:  full size: lose about 1% of the account if the stop is hit, never more than 33% of the account in one fund.
"""

NAME = "mean reversion"
SECTION = "ranging"


def size_factor(cfg):
    return 1.0


def wants_entry(row, cfg) -> bool:
    return row["close"] < row["sma20"] - cfg["ranging"]["band_width_sd"] * row["sd20"]


def stop_distance(row, cfg) -> float:
    return cfg["ranging"]["stop_atr"] * row["atr"]


def new_stop(row, pos, cfg) -> float:
    return pos["stop"]


def wants_exit(row, pos, cfg) -> str | None:
    if row["close"] >= row["sma20"]:
        return "back to the middle of the range"
    if pos["bars_held"] >= cfg["ranging"]["max_hold_days"]:
        return "held the maximum number of days"
    return None
