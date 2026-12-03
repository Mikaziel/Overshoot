"""Preferências locais de áudio e interface."""

import json
from typing import NamedTuple

from .records import write_json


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


def load_settings(path):
    defaults = Settings()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return defaults
    if not isinstance(data, dict):
        return defaults
    volume, style = data.get("volume"), data.get("damage_style")
    flags = {key: data[key] for key in ("muted", "minimap", "damage_numbers", "enemy_health", "show_fps",
                                        "weapon_bob", "flashes", "directional_audio")
             if type(data.get(key)) is bool}
    return defaults._replace(
        volume=volume if type(volume) is int and 0 <= volume <= 100 else defaults.volume,
        damage_style=style if isinstance(style, str) and style in DAMAGE_STYLES else defaults.damage_style,
        **flags)


def save_settings(path, settings):
    return write_json(path, settings._asdict())
