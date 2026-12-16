"""Objetivos, apostas e dados da partida atual de Incursão."""

from collections import Counter
from dataclasses import dataclass, field
from typing import NamedTuple, Optional


DEFENSE_SECONDS = 25
TERMINAL_INTEGRITY = 100
TERMINAL_HIT_DAMAGE = 6
ESCORT_SPEED = 2.0
ESCORT_PLAYER_RANGE = 2.4
ESCORT_BLOCK_RANGE = 1.65


class IncursionContract(NamedTuple):
    key: str
    arena: int
    name: str
    goal: str
    waves: int
    condition: str = ""


INCURSION_CONTRACTS = (
    IncursionContract("sector_extract", 0, "PRIMEIRA EXTRAÇÃO", "Extraia a partir da onda 5.", 5),
    IncursionContract("sector_defense", 0, "DEFESA FIRME", "Extraia após uma defesa com 70%+ de integridade.",
                      5, "defense"),
    IncursionContract("warehouse_no_healing", 1, "SEM RESERVA", "Extraia na onda 10 sem escolher cura.",
                      10, "no_healing"),
    IncursionContract("warehouse_core", 1, "CURTO-CIRCUITO", "Derrube a Minissentinela exposta e extraia.",
                      10, "core"),
    IncursionContract("switching_extract", 2, "OUTRO CAMINHO", "Extraia a partir da onda 5.", 5),
    IncursionContract("switching_bet", 2, "APOSTA PAGA", "Vença uma aposta e extraia da onda 10 em diante.",
                      10, "bet"),
    IncursionContract("sector_escort", 0, "CARGA SEGURA", "Conclua uma escolta e extraia.", 15, "escort"),
    IncursionContract("sector_arsenal", 0, "KIT MODIFICADO", "Extraia com mods em duas armas.", 5, "mods"),
    IncursionContract("warehouse_extract", 1, "ROTA DO ARMAZÉM", "Extraia a partir da onda 5.", 5),
    IncursionContract("warehouse_escort", 1, "CARGA ENTRE DOCAS", "Conclua uma escolta e extraia.", 15, "escort"),
    IncursionContract("switching_escort", 2, "CARGA COMUTADA", "Conclua uma escolta e extraia.", 15, "escort"),
    IncursionContract("switching_defense", 2, "DEFESA DA CÂMARA",
                      "Extraia após uma defesa com 70%+ de integridade.", 5, "defense"),
)
CONTRACT_BY_KEY = {contract.key: contract for contract in INCURSION_CONTRACTS}


class IncursionBoard(NamedTuple):
    active: tuple[str, ...] = tuple(contract.key for contract in INCURSION_CONTRACTS[:6])
    completed: frozenset[str] = frozenset()
    medals: frozenset[str] = frozenset()

    @property
    def can_refresh(self):
        return self.completed.issuperset(self.active)


@dataclass
class CellEscort:
    route: tuple
    progress: float = 0.0
    status: str = "APROXIME-SE DA CÉLULA"

    @property
    def delivered(self):
        return self.progress >= len(self.route) - 1

    @property
    def position(self):
        index = int(self.progress)
        x, y = self.route[index]
        nx, ny = self.route[min(index + 1, len(self.route) - 1)]
        blend = self.progress - index
        return x + .5 + (nx - x) * blend, y + .5 + (ny - y) * blend



BET_POINTS = 350
RISK_HEALTH_MULTIPLIER = 1.25
RISK_CACHE_POINTS = 900
RISK_CACHE_SHELLS = 12
RISK_CACHE_HEALTH = 24
RISK_CACHE_LABEL = "RESERVA DA ROTA DE RISCO"
BET_TIME_LIMIT = 28
ARENA_BETS = {
    "no_overload": ("SEM SOBRECARGA", "Conclua a próxima onda sem usar [Q]."),
    "no_damage": ("SEM DANO", "Conclua a próxima onda sem perder vida."),
    "speed": ("CONTRA O RELÓGIO", f"Conclua a próxima onda em até {BET_TIME_LIMIT} s."),
}
ARENA_IMPROVEMENTS = ("dash", "capacitor", "dash_pulse", "impact_swap")
ARENA_TRADEOFFS = ("light_dash", "shell_relay", "heavy_fire")
LIGHT_DASH_FACTOR = .75
RELAY_SHELLS = 4
HEAVY_FIRE_DAMAGE = 1.2
HEAVY_FIRE_INTERVAL = 1.25
DASH_PULSE_SECONDS = .9
DASH_PULSE_CHARGE = 12
SWAP_CHAIN_SECONDS = 2.5
SWAP_BONUS_SECONDS = 1.5
SWAP_MULTIPLIER = 1.25


@dataclass
class TerminalDefense:
    until: float
    integrity: int = TERMINAL_INTEGRITY
    secured: bool = False
    flow: dict = field(default_factory=dict)


@dataclass
class ArenaBet:
    kind: str
    wave: int
    started_at: float = 0
    failed: bool = False

    def valid_at(self, elapsed):
        return not self.failed and (self.kind != "speed" or elapsed - self.started_at <= BET_TIME_LIMIT)


class ArenaAttempt(NamedTuple):
    wave: int
    cleared: int
    score: int
    entry_health: dict[int, int]


@dataclass
class ArenaRun:
    damage: Counter = field(default_factory=Counter)
    upgrades: set = field(default_factory=set)
    tradeoffs: set = field(default_factory=set)
    activations: Counter = field(default_factory=Counter)
    history: list = field(default_factory=list)
    entry_health: dict[int, int] = field(default_factory=dict)
    previous_attempt: Optional[ArenaAttempt] = None
    mods: dict[int, str] = field(default_factory=dict)
    defense: Optional[TerminalDefense] = None
    escort: Optional[CellEscort] = None
    escorts_completed: int = 0
    best_defense: int = 0
    reroll_used: bool = False
    took_healing_reward: bool = False
    killed_exposed_mini: bool = False
    new_medals: tuple[str, ...] = ()
    medal_save_failed: bool = False
    bet_offer: Optional[str] = None
    bet: Optional[ArenaBet] = None
    bet_outcome: Optional[bool] = None
    bets_won: int = 0
    bets_failed: int = 0
    risk_end: Optional[int] = None
    risk_blocks: int = 0
    dash_until: float = -1
    swap_until: float = -1
    swap_weapon: Optional[int] = None
    last_hit_weapon: Optional[int] = None
    last_hit_at: float = -999

    def earned_medals(self, arena, waves):
        conditions = {
            "": True,
            "defense": self.best_defense >= 70,
            "no_healing": not self.took_healing_reward and waves == 10,
            "core": self.killed_exposed_mini,
            "bet": self.bets_won > 0,
            "escort": self.escorts_completed > 0,
            "mods": len(self.mods) >= 2,
        }
        return tuple(contract.key for contract in INCURSION_CONTRACTS
                     if contract.arena == arena and waves >= contract.waves and conditions[contract.condition])

    def start_wave(self, elapsed):
        self.dash_until = self.swap_until = -1
        self.swap_weapon = self.last_hit_weapon = None
        self.bet_offer = self.bet_outcome = None
        if self.bet is not None:
            self.bet.started_at = elapsed

    def switch_weapon(self, previous, weapon, elapsed):
        self.swap_weapon = None
        if ("impact_swap" in self.upgrades and self.last_hit_weapon == previous
                and elapsed - self.last_hit_at <= SWAP_CHAIN_SECONDS):
            self.swap_weapon = weapon
            self.swap_until = elapsed + SWAP_BONUS_SECONDS

    def weapon_multiplier(self, weapon, elapsed):
        if self.swap_weapon == weapon and elapsed <= self.swap_until:
            return SWAP_MULTIPLIER
        return 1
