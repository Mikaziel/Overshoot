"""Formato do checkpoint da campanha. A leitura aceita somente dados validados."""

from dataclasses import asdict, dataclass
import json
from typing import Optional, Tuple

from .config import CAMPAIGN_MODS, DISC, ENEMIES, MAGNETIC, MAGNETIC_MODS, OVERLOAD_MAX, SENTINEL_REWARDS, STARTER_WEAPONS, WEAPONS
from .contracts import CONTRACTS
from .records import write_json
from .world import GridLevel


CHECKPOINT_LABELS = {
    "sublevel": "INICIO DO SUBNIVEL 03",
    "sentinel": "ARENA DA SENTINELA",
    "evacuation": "TERMINAL DE EVACUACAO",
    "cargo": "ESTACAO DE CARGA",
    "yard": "PATIO DE MANOBRAS",
    "sorting": "TERMINAL DE TRIAGEM",
    "machinist": "ARENA DO MAQUINISTA",
    "return": "VOLTA AO SETOR 07",
    "cooling": "CENTRAL DE REFRIGERAÇÃO",
    "guardian": "ARENA DO GUARDIÃO",
    "command": "CENTRO DE COMANDO",
}
OVERLOAD_VARIANTS = ("fenda", "onda", "rebote", "guarda")


def integer(value, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("Número inteiro fora dos limites do checkpoint")
    return value


def number(value, lower, upper):
    if type(value) not in (int, float) or not lower <= value <= upper:
        raise ValueError("Número fora dos limites do checkpoint")
    return float(value)


def choice(value, allowed):
    if value not in allowed:
        raise ValueError("Opção desconhecida no checkpoint")
    return value


def sequence(value, cap):
    if not isinstance(value, list) or len(value) > cap:
        raise ValueError("Lista inválida no checkpoint")
    return value


def coordinates(x, y):
    return number(x, 0, GridLevel.width - .01), number(y, 0, GridLevel.height - .01)


@dataclass(frozen=True)
class Checkpoint:
    point: str
    position: Tuple[float, float, float]
    health: int
    shells: int
    weapon: int
    charge: int
    variant: str
    mod: Optional[str]
    score: int
    elapsed: float
    kills: int
    shots: int
    hits: int
    power: Optional[str]
    contracts: Tuple[str, ...]
    pickups: Tuple[Tuple[str, float, float], ...]
    runners: Tuple[Tuple[float, float, float], ...]
    seen: Tuple[Tuple[int, int], ...]
    weapon_slots: Tuple[int, int] = STARTER_WEAPONS
    sentinel_reward: Optional[int] = None
    reward_claimed: bool = False
    rail_branch: Optional[str] = None
    rail_data_delivered: bool = False
    magnetic_claimed: bool = False
    magnetic_mod: str = MAGNETIC_MODS[0]

    @classmethod
    def from_json(cls, data):
        if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
            raise ValueError("Versão desconhecida do checkpoint")
        point = choice(data["point"], CHECKPOINT_LABELS)
        x, y, angle = data["position"]
        shots = integer(data["shots"], 0, 10_000_000)
        power = choice(data["power"], ("lights", "lift") if point in ("sentinel", "evacuation") else (None,))
        rail_branch = choice(data.get("rail_branch"), ("short", "long") if point == "machinist" else (None,))
        rail_data_delivered = data.get("rail_data_delivered", False)
        if type(rail_data_delivered) is not bool or (rail_data_delivered and point != "machinist"):
            raise ValueError("Estado da carga de dados inválido")
        reward = data.get("sentinel_reward")
        if reward is not None and (type(reward) is not int or reward not in SENTINEL_REWARDS):
            raise ValueError("Recompensa da Sentinela inválida")
        claimed = data.get("reward_claimed", False)
        if type(claimed) is not bool or (claimed and reward is None):
            raise ValueError("Estado do baú inválido")
        slots = tuple(integer(weapon, 0, len(WEAPONS) - 1)
                      for weapon in sequence(data.get("weapon_slots", list(STARTER_WEAPONS)), 2))
        owned = (*STARTER_WEAPONS, reward) if claimed else STARTER_WEAPONS
        magnetic_claimed = data.get("magnetic_claimed", False)
        if type(magnetic_claimed) is not bool or (magnetic_claimed and point not in ("return", "cooling", "guardian", "command")):
            raise ValueError("Estado do Lançador Magnético inválido")
        if magnetic_claimed:
            owned = (*owned, MAGNETIC)
        if len(slots) != 2 or len(set(slots)) != 2 or any(weapon not in (*owned, DISC) for weapon in slots):
            raise ValueError("Equipamento do checkpoint inválido")
        return cls(
            point=point,
            position=(*coordinates(x, y), number(angle, -7, 7)),
            health=integer(data["health"], 1, 100),
            shells=integer(data["shells"], 0, 60),
            weapon=integer(data["weapon"], 0, 1),
            charge=integer(data["charge"], 0, OVERLOAD_MAX),
            variant=choice(data["variant"], OVERLOAD_VARIANTS),
            mod=choice(data["mod"], (None, *CAMPAIGN_MODS)),
            score=integer(data["score"], 0, 1_000_000_000),
            elapsed=number(data["elapsed"], 0, 10_000_000),
            kills=integer(data["kills"], 0, 32),
            shots=shots,
            hits=integer(data["hits"], 0, shots),
            power=power,
            contracts=tuple(choice(key, CONTRACTS)
                            for key in sequence(data["contracts"], len(CONTRACTS))),
            pickups=tuple((choice(kind, ("health", "shells")), *coordinates(x, y))
                          for kind, x, y in sequence(data["pickups"], 64)),
            runners=tuple((*coordinates(x, y), number(hp, .001, ENEMIES["runner"]["hp"]))
                          for x, y, hp in sequence(data["runners"], 2)),
            seen=tuple((integer(x, 0, GridLevel.width - 1),
                        integer(y, 0, GridLevel.height - 1))
                       for x, y in sequence(data["seen"], GridLevel.width * GridLevel.height)),
            weapon_slots=slots,
            sentinel_reward=reward,
            reward_claimed=claimed,
            rail_branch=rail_branch,
            rail_data_delivered=rail_data_delivered,
            magnetic_claimed=magnetic_claimed,
            magnetic_mod=choice(data.get("magnetic_mod", MAGNETIC_MODS[0]), MAGNETIC_MODS),
        )


def load_checkpoint(path):
    try:
        return Checkpoint.from_json(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return None


def write_checkpoint(path, checkpoint):
    data = None if checkpoint is None else {"version": 1, **asdict(checkpoint)}
    return write_json(path, data)
