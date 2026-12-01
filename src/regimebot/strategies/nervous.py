"""NERVOUS -> HALF SIZE, WIDER STOP, FEWER ENTRIES (v2)

ENTRY: buy at the next open only when the price is above BOTH its 50-day and 200-day averages.
STOP:  a trailing stop one daily range wider than CALM's
       (calm.trail_atr + nervous.extra_stop_atr). It only moves up.
EXIT:  the stop is hit, OR the price closes below its 200-day average, OR the fund enters FREE FALL.
SIZE:  HALF size (nervous.size_factor): lose about 0.5% of the account if the stop is hit.
"""

NAME = "half-size holding"
SECTION = "nervous"


def _mult(cfg):
    return cfg["calm"]["trail_atr"] + cfg["nervous"]["extra_stop_atr"]


def size_factor(cfg):
    return cfg["nervous"]["size_factor"]


def wants_entry(row, cfg) -> bool:
    return row["close"] > row["sma50"] and row["close"] > row["sma200"]


def stop_distance(row, cfg) -> float:
    return _mult(cfg) * row["atr"]


def new_stop(row, pos, cfg) -> float:
    if not cfg["calm"].get("trailing", True):
        return pos["stop"]  # fixed stop: set at entry, never moved
    return max(pos["stop"], pos["high_close"] - _mult(cfg) * row["atr"])


def wants_exit(row, pos, cfg) -> str | None:
    buf = cfg.get("exits", {}).get("sma200_buffer_pct", 0) / 100
    if row["close"] < row["sma200"] * (1 - buf):
        return "closed below its 200-day average" + (f" by more than {buf:.0%}" if buf else "")
    return None
