"""Suspensão local de uma Incursão entre duas ondas."""

from collections import Counter
from dataclasses import dataclass
import json
from random import Random

from .checkpoints import OVERLOAD_VARIANTS, choice, coordinates, integer, number, sequence
from .config import DISC, EXTRACTION_INTERVAL, MODS, OVERLOAD_MAX, SENTINEL_REWARDS, STARTER_WEAPONS, WEAPONS
from .incursion import ARENA_BETS, ARENA_IMPROVEMENTS, ARENA_TRADEOFFS, ArenaAttempt, ArenaRun
from .records import write_json
from .world import GridLevel


COUNTER_MAX = 1_000_000_000
DAMAGE_KEYS = (*range(DISC), "overload", DISC)  # Preserva a ordem dos registros antigos.


@dataclass(frozen=True)
class IncursionSuspension:
    arena: int
    seed: int
    wave: int
    position: tuple
    health: int
    shells: int
    slots: tuple
    weapon: int
    rewards: tuple
    charge: int
    variant: str
    timers: tuple
    score: int
    elapsed: float
    kills: int
    shots: int
    hits: int
    total: int
    seen: tuple
    pickups: tuple
    rng_state: tuple
    run: ArenaRun

    @classmethod
    def capture(cls, game):
        return cls(
            game.selected_arena, game.arena_seed, game.wave, (game.px, game.py, game.angle),
            game.health, game.shells, tuple(game.weapon_slots), game.weapon, tuple(game.arena_sentinel_weapons),
            game.overload_charge, game.overload_variant,
            (game.cooldown, game.dash_cooldown, game.overheat, game.dash_time, *game.dash_direction),
            game.score, game.elapsed, game.kills, game.shots_fired, game.shots_hit, game.level.total_enemies,
            tuple(sorted(game.discovered)), tuple((p.kind, p.x, p.y) for p in game.level.pickups if not p.taken),
            game.rng.getstate(), game.arena_run,
        )

    def to_json(self):
        run = self.run
        previous = run.previous_attempt
        fields = {key: value for key, value in vars(self).items() if key != "run"}
        return {
            "version": 1, **fields,
            "run": {
                "damage": [run.damage[key] for key in DAMAGE_KEYS],
                "history": run.history,
                "entry_health": list(run.entry_health.items()),
                "previous_attempt": {
                    "wave": previous.wave, "cleared": previous.cleared, "score": previous.score,
                    "entry_health": list(previous.entry_health.items()),
                } if previous else None,
                "upgrades": sorted(run.upgrades),
                "tradeoffs": sorted(run.tradeoffs),
                "mods": list(run.mods.values()),
                "activations": [run.activations[key] for key in ARENA_IMPROVEMENTS],
                "best_defense": run.best_defense,
                "reroll_used": run.reroll_used,
                "escorts_completed": run.escorts_completed,
                "took_healing_reward": run.took_healing_reward,
                "killed_exposed_mini": run.killed_exposed_mini,
                "bet_offer": run.bet_offer,
                "bets_won": run.bets_won,
                "bets_failed": run.bets_failed,
                "risk_blocks": run.risk_blocks,
            },
        }

    @classmethod
    def from_json(cls, data, arena_count):
        if not isinstance(data, dict) or data.get("version") != 1:
            raise ValueError("Versão desconhecida da suspensão")
        wave = integer(data["wave"], EXTRACTION_INTERVAL, COUNTER_MAX)
        if wave % EXTRACTION_INTERVAL:
            raise ValueError("Onda fora do ponto de extração")
        rewards = tuple(choice(key, SENTINEL_REWARDS) for key in sequence(data["rewards"], len(SENTINEL_REWARDS)))
        owned = (*STARTER_WEAPONS, *rewards, DISC)
        slots = tuple(integer(key, 0, len(WEAPONS) - 1) for key in sequence(data["slots"], 2))
        if len(set(slots)) != 2 or len(set(rewards)) != len(rewards) or any(key not in owned for key in slots):
            raise ValueError("Equipamento da suspensão inválido")
        x, y, angle = data["position"]
        cooldown, dash_cooldown, overheat, dash_time, dx, dy = data["timers"]
        rev, values, cached = data["rng_state"]
        state = (integer(rev, 3, 3), tuple(sequence(values, 625)),
                 number(cached, -1000, 1000) if cached is not None else None)
        Random().setstate(state)
        shots = integer(data["shots"], 0, COUNTER_MAX)
        return cls(
            integer(data["arena"], 0, arena_count - 1), integer(data["seed"], 0, 2**64 - 1), wave,
            (*coordinates(x, y), number(angle, -7, 7)),
            integer(data["health"], 1, 100), integer(data["shells"], 0, 60), slots,
            integer(data["weapon"], 0, 1), rewards, integer(data["charge"], 0, OVERLOAD_MAX),
            choice(data["variant"], OVERLOAD_VARIANTS),
            (number(cooldown, 0, 5), number(dash_cooldown, 0, 5), number(overheat, 0, 5),
             number(dash_time, 0, 1), number(dx, -1, 1), number(dy, -1, 1)),
            integer(data["score"], 0, COUNTER_MAX), number(data["elapsed"], 0, COUNTER_MAX),
            integer(data["kills"], 0, COUNTER_MAX), shots, integer(data["hits"], 0, shots),
            integer(data["total"], 0, COUNTER_MAX),
            tuple((integer(x, 0, GridLevel.width - 1), integer(y, 0, GridLevel.height - 1))
                  for x, y in sequence(data["seen"], GridLevel.width * GridLevel.height)),
            tuple((choice(key, ("shells", "health")), *coordinates(x, y))
                  for key, x, y in sequence(data["pickups"], 96)),
            state, restore_run(data["run"], owned, wave),
        )


def restore_entry_health(rows, wave):
    result = {}
    for reached, hp in sequence(rows, wave):
        result[integer(reached, 1, wave)] = integer(hp, 1, 100)
    return result


def restore_run(data, owned, wave):
    mods = {}
    for key in sequence(data["mods"], len(owned)):
        mod = MODS[choice(key, MODS)]
        if mod.weapon not in owned or mod.weapon in mods:
            raise ValueError("Mods da suspensão inválidos")
        mods[mod.weapon] = key
    for key in ("took_healing_reward", "killed_exposed_mini"):
        if type(data[key]) is not bool:
            raise ValueError("Registro de contrato inválido")
    reroll_used = data.get("reroll_used", False)
    if type(reroll_used) is not bool:
        raise ValueError("Registro de sorteio inválido")
    history = []
    for acquired, label in sequence(data["history"], wave + wave // EXTRACTION_INTERVAL):
        if not isinstance(label, str) or not 1 <= len(label) <= 100:
            raise ValueError("Item do histórico inválido")
        history.append((integer(acquired, 1, wave), label))
    previous = data.get("previous_attempt")
    if previous is not None:
        reached = integer(previous["wave"], 1, COUNTER_MAX)
        previous = ArenaAttempt(reached, integer(previous["cleared"], 0, reached),
                                integer(previous["score"], 0, COUNTER_MAX),
                                restore_entry_health(previous["entry_health"], reached))
    return ArenaRun(
        previous_attempt=previous,
        entry_health=restore_entry_health(data.get("entry_health", []), wave),
        mods=mods,
        history=history,
        reroll_used=reroll_used,
        damage=Counter({key: number(value, 0, COUNTER_MAX)
                        for key, value in zip(DAMAGE_KEYS, sequence(data["damage"], len(DAMAGE_KEYS)))}),
        upgrades={choice(key, ARENA_IMPROVEMENTS) for key in sequence(data["upgrades"], len(ARENA_IMPROVEMENTS))},
        tradeoffs={choice(key, ARENA_TRADEOFFS) for key in sequence(data.get("tradeoffs", []), len(ARENA_TRADEOFFS))},
        activations=Counter({key: integer(value, 0, COUNTER_MAX) for key, value in zip(
            ARENA_IMPROVEMENTS, sequence(data["activations"], len(ARENA_IMPROVEMENTS)))}),
        best_defense=integer(data["best_defense"], 0, 100),
        escorts_completed=integer(data.get("escorts_completed", 0), 0, wave // EXTRACTION_INTERVAL),
        took_healing_reward=data["took_healing_reward"],
        killed_exposed_mini=data["killed_exposed_mini"],
        bet_offer=choice(data["bet_offer"], tuple(ARENA_BETS)),
        bets_won=integer(data["bets_won"], 0, wave // EXTRACTION_INTERVAL),
        bets_failed=integer(data["bets_failed"], 0, wave // EXTRACTION_INTERVAL),
        risk_blocks=integer(data.get("risk_blocks", 0), 0, wave // EXTRACTION_INTERVAL - 1),
    )


def load_suspension(path, arena_count):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return IncursionSuspension.from_json(data, arena_count)
    except (OSError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return None


def save_suspension(path, snapshot):
    return write_json(path, snapshot.to_json())
