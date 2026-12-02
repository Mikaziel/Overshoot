"""Preferências locais de áudio e interface."""

import json
from typing import NamedTuple

from .records import write_json


class Settings(NamedTuple):
    volume: int = 100
    muted: bool = False
    minimap: bool = True


def load_settings(path):
    defaults = Settings()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return defaults
    if not isinstance(data, dict):
        return defaults
    volume, muted, minimap = (data.get(key) for key in Settings._fields)
    return Settings(
        volume if type(volume) is int and 0 <= volume <= 100 else defaults.volume,
        muted if isinstance(muted, bool) else defaults.muted,
        minimap if isinstance(minimap, bool) else defaults.minimap,
    )


def save_settings(path, settings):
    return write_json(path, settings._asdict())
