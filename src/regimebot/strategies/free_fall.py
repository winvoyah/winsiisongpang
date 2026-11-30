"""FREE FALL -> OPEN NOTHING NEW, ONLY MANAGE EXITS

ENTRY: never. No new trades while a fund is in FREE FALL.
STOP:  every open trade in that fund has its stop moved UP to 2 x the average daily range
       below today's close (free_fall.tighten_stop_atr), if that is higher than its current stop.
EXIT:  the (tightened) stop is hit, or the trade's own exit rule fires.
SIZE:  not applicable.
"""

NAME = "exits only"
SECTION = "free_fall"


def size_factor(cfg):
    return 0.0


def wants_entry(row, cfg) -> bool:
    return False


def stop_distance(row, cfg) -> float:
    return float("nan")


def tightened_stop(row, pos, cfg) -> float:
    return max(pos["stop"], row["close"] - cfg["free_fall"]["tighten_stop_atr"] * row["atr"])
