"""FREE FALL -> STEP ASIDE (v2)

ENTRY: never. No new trades in a fund that is in FREE FALL.
EXIT:  any position in that fund is SOLD at the next open.
SIZE:  not applicable.
"""

NAME = "step aside"
SECTION = "free_fall"
SELL_ON_ENTRY_TO_REGIME = True


def size_factor(cfg):
    return 0.0


def wants_entry(row, cfg) -> bool:
    return False


def stop_distance(row, cfg) -> float:
    return float("nan")
