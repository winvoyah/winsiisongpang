"""Loads config.yaml. The bot never writes to config.yaml except through `set_value`,
which the night shift uses only after you reply "apply N"."""

from __future__ import annotations

import copy
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config.yaml"


def load(path: Path | str = CONFIG_PATH) -> dict:
    with open(path) as f:
        cfg = yaml.safe_load(f)
    validate(cfg)
    return cfg


def validate(cfg: dict) -> None:
    if cfg.get("mode") != "paper":
        raise ValueError("Only mode: paper is supported. Real money is not built.")
    if cfg.get("broker") != "simulator":
        raise ValueError("Only the built-in simulator broker is supported.")
    if not cfg.get("watchlist"):
        raise ValueError("watchlist is empty")
    b = cfg["brake"]
    if not (0 < b["max_drawdown_pct"] <= 15):
        raise ValueError("max_drawdown_pct must be between 0 and 15")
    if cfg["max_open_positions"] < 1:
        raise ValueError("max_open_positions must be at least 1")


def with_params(cfg: dict, params: dict) -> dict:
    """Copy of cfg with tuned values set. Keys: trend_strength, trail_atr, band_width_sd."""
    out = copy.deepcopy(cfg)
    for k, v in params.items():
        section, key = PARAM_LOCATIONS[k]
        out[section][key] = v
    return out


# Where each tunable / proposable setting lives in config.yaml: name -> (section, key)
PARAM_LOCATIONS = {
    "trend_strength": ("regimes", "trend_strength"),
    "trail_atr": ("calm", "trail_atr"),
    "band_width_sd": ("ranging", "band_width_sd"),
    "free_fall_drop_pct": ("regimes", "free_fall_drop_pct"),
    "nervous_vol_rank": ("regimes", "nervous_vol_rank"),
    "ranging_stop_atr": ("ranging", "stop_atr"),
    "nervous_stop_atr": ("nervous", "stop_atr"),
    "calm_max_hold_days": ("calm", "max_hold_days"),
}


def get_param(cfg: dict, name: str):
    section, key = PARAM_LOCATIONS[name]
    return cfg[section][key]


def set_value(path: Path | str, section: str, key: str, value) -> tuple[str, str]:
    """Change exactly one `key: value` line inside `section:` of config.yaml, keeping
    every comment. Returns (old_line, new_line)."""
    p = Path(path)
    lines = p.read_text().splitlines(keepends=True)
    in_section = False
    for i, line in enumerate(lines):
        if re.match(rf"^{re.escape(section)}:\s*(#.*)?$", line):
            in_section = True
            continue
        if in_section and re.match(r"^\S", line) and not line.startswith("#"):
            break
        m = re.match(rf"^(\s+{re.escape(key)}:\s*)([^#\n]*?)(\s*#.*)?(\n?)$", line) if in_section else None
        if m:
            new = f"{m.group(1)}{value}{m.group(3) or ''}{m.group(4)}"
            old = lines[i]
            lines[i] = new
            text = "".join(lines)
            validate(yaml.safe_load(text))  # refuse to write a broken file
            p.write_text(text)
            return old.rstrip("\n"), new.rstrip("\n")
    raise KeyError(f"{section}.{key} not found in {p}")
