"""Configurações e recordes dos encontros de treino."""

import json
from typing import NamedTuple

from .checkpoints import OVERLOAD_VARIANTS
from .config import OVERLOAD_MAX
from .records import write_json


ENCOUNTERS = {
    "sentinel": ("SENTINELA", "Derrube o chefe da arena."),
    "evacuation": ("EVACUACAO", "Chegue a extracao em 30 segundos."),
}


class Kit(NamedTuple):
    label: str
    health: int
    shells: int
    weapon: int
    charge: int


KITS = {
    "light": Kit("LEVE", 80, 8, 0, 0),
    "shotgun": Kit("ESCOPETA", 100, 18, 1, 0),
    "charged": Kit("CARREGADO", 75, 10, 0, OVERLOAD_MAX),
}


class TrainingSetup(NamedTuple):
    encounter: str = "sentinel"
    kit: str = "shotgun"
    variant: str = "fenda"

    @property
    def key(self):
        return "/".join(self)


class TrainingRecord(NamedTuple):
    elapsed_ms: int
    accuracy: int

    @property
    def ranking(self):
        return self.elapsed_ms, -self.accuracy


def format_time(elapsed_ms):
    minutes, remainder = divmod(elapsed_ms, 60_000)
    seconds, milliseconds = divmod(remainder, 1_000)
    return f"{minutes:02d}:{seconds:02d}.{milliseconds:03d}"


def load_training_records(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return {}
    if not isinstance(data, dict):
        return {}
    records = {}
    for encounter in ENCOUNTERS:
        for kit in KITS:
            for variant in OVERLOAD_VARIANTS:
                key = TrainingSetup(encounter, kit, variant).key
                values = data.get(key)
                if (isinstance(values, list) and len(values) == 2
                        and all(type(value) is int for value in values)
                        and 0 <= values[0] <= 86_400_000 and 0 <= values[1] <= 100):
                    records[key] = TrainingRecord(*values)
    return records


def save_training_records(path, records):
    return write_json(path, records)
