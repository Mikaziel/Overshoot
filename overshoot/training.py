"""Cenários de treino e suas condições iniciais."""

from dataclasses import dataclass
import math

from .cargo import SortingLevel
from .config import BOSS_KINDS, ENEMIES
from .cooling import CoolingLevel
from .records import format_duration
from .sentinel import MiniSentinel
from .stages import BenchLevel, ReactorLevel
from .world import Enemy


TRAINING_TARGETS = (None, *(kind for kind in ENEMIES if kind not in BOSS_KINDS), *BOSS_KINDS)
TRAINING_SPECIAL = (*BOSS_KINDS, "saboteur")
LAB_TARGETS = ("brute", "spitter", "runner", "shield", "scrapper", "flanker")
TRAINING_GROUP_LIMIT = 4
TRAINING_GROUP_HINT = "Use cobertura, separe o grupo e priorize as ameaças."
TRAINING_HINTS = {
    None: "Compare dano e mods com alvos parados.",
    "runner": "Pratique manter distância e acertar alvos em movimento.",
    "spitter": "Desvie dos projéteis ou teste a Sobrecarga Guarda.",
    "weaver": "Interrompa a preparação da barreira ou quebre-a.",
    "flanker": "Use os pilares para cortar a linha de tiro.",
    "drainer": "Quebre a linha de visão para cortar o vínculo.",
    "digger": "Saia da marca no chão e ataque na recuperação.",
    "saboteur": "Proteja a transferência no terminal.",
    "amplifier": "Quebre o vínculo entre o Amplificador e seu aliado.",
    "scrapper": "Flanqueie a chapa ou ataque enquanto ele a levanta.",
    "shield": "Passe pela lateral para contornar o escudo.",
    "brute": "Desvie da investida depois do aviso.",
    "sentinel": "Atraia a investida contra um pilar para expor o núcleo.",
    "mini_sentinel": "Desvie da investida e use os pilares de metal.",
    "machinist": "Atraia o pulso do Maquinista para um receptor.",
    "guardian": "Abra a válvula marcada durante o aviso de pressão.",
}


@dataclass(frozen=True)
class TrainingAttempt:
    outcome: str
    centiseconds: int
    accuracy: int

    def summary(self):
        result = "VITÓRIA" if self.outcome == "win" else "DERROTA"
        return f"{result}   {format_duration(self.centiseconds)}   {self.accuracy}% DE PRECISÃO"


def create_training_level(target):
    if isinstance(target, tuple):
        return create_training_group_level(target)
    if target == "sentinel":
        level = ReactorLevel()
        level.enemies.clear()
        level.set_power("lights", [])
        level.open_gate()
        level.spawn = level.arena_entry
        level.enter_sentinel_room(*level.spawn[:2])
    elif target == "machinist":
        level = SortingLevel("short")
        level.restore_boss_arena()
        level.open_maintenance(supplies=False)
        level.spawn = level.boss_entry
    elif target == "guardian":
        level = CoolingLevel()
        level.restore_guardian_room()
        level.spawn = level.boss_entry
    elif target == "saboteur":
        level = SortingLevel("short")
        level.enemies.clear()
        level.spawn = (8.5, 6.5, 0.0)
        level.start_data_transfer()
    else:
        level = BenchLevel()
        if target == "mini_sentinel":
            level.enemies = [MiniSentinel(14.5, 13.5)]
        elif target is not None:
            placements = [(target, 14.5, 13.5)]
            if target == "amplifier":
                placements.append(("runner", 16.5, 14.5))
            level.populate(placements)
    if target is not None:
        level.total_enemies = len(level.enemies)
        level.pickups.clear()
    return level


def create_training_group_level(targets):
    special = next((kind for kind in targets if kind in TRAINING_SPECIAL), None)
    level = create_training_level(special)
    if special is None:
        level.enemies.clear()
    level.pickups.clear()
    field = level.flow_field(*level.spawn[:2])
    protected = level.protected_cells()
    cells = sorted((cell for cell in field if field[cell] >= 3 and cell not in protected),
                   key=lambda cell: (abs(field[cell] - 5), cell))
    for kind in targets:
        if kind == special:
            continue
        for tx, ty in cells:
            x, y = tx + .5, ty + .5
            if (level.can_stand(x, y, ENEMIES[kind]["radius"])
                    and all(math.hypot(x - enemy.x, y - enemy.y) >= 1.6 for enemy in level.enemies)):
                level.enemies.append(Enemy(kind, x, y))
                break
    level.total_enemies = len(level.enemies)
    return level
