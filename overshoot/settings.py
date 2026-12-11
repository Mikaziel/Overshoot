"""Preferências locais de controles, áudio e interface."""

import json
from typing import NamedTuple

from .records import write_json


SENSITIVITY_MIN = 50
SENSITIVITY_MAX = 200
SENSITIVITY_STEP = 10
DAMAGE_STYLES = {"hit": "POR ACERTO", "total": "ACUMULADO"}


class Settings(NamedTuple):
    volume: int = 100
    muted: bool = False
    minimap: bool = True
    damage_numbers: bool = True
    damage_style: str = "hit"
    enemy_health: bool = True
    show_fps: bool = False
    weapon_bob: bool = True
    flashes: bool = True
    directional_audio: bool = True
    mouse_sensitivity: int = 100
    stage_timer: bool = False


def load_settings(path):
    defaults = Settings()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return defaults
    if not isinstance(data, dict):
        return defaults
    volume, style = data.get("volume"), data.get("damage_style")
    sensitivity = data.get("mouse_sensitivity")
    if type(sensitivity) is not int or not SENSITIVITY_MIN <= sensitivity <= SENSITIVITY_MAX:
        sensitivity = defaults.mouse_sensitivity
    flags = {key: data[key] for key in ("muted", "minimap", "damage_numbers", "enemy_health", "show_fps",
                                        "weapon_bob", "flashes", "directional_audio", "stage_timer")
             if type(data.get(key)) is bool}
    return defaults._replace(
        mouse_sensitivity=sensitivity,
        volume=volume if type(volume) is int and 0 <= volume <= 100 else defaults.volume,
        damage_style=style if isinstance(style, str) and style in DAMAGE_STYLES else defaults.damage_style,
        **flags)


def save_settings(path, settings):
    return write_json(path, settings._asdict())
