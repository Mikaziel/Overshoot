"""Mapas do reator e da arena de sobrevivência."""

from dataclasses import dataclass
from itertools import zip_longest
import math
from random import Random

from .config import ENEMIES
from .sentinel import MiniSentinel, Sentinel
from .world import Enemy, GridLevel, Pickup


class ReactorLevel(GridLevel):
    name = "SUBNIVEL 03"
    spawn = (14.5, 20.5, -math.pi / 2)
    exit = (10.75, 20.5)
    shutdown_console = (24.5, 22.38)
    reward_chest = (26.25, 21.5)
    escape_doors = ((9, (20, 19)), (15, (20, 17)))
    escape_spawns = (("runner", 26.8, 21.6), ("runner", 24.6, 19.1),
                     ("runner", 22.2, 16.4), ("spitter", 15.5, 18.4))
    gate = ((24, 14), (25, 14))
    arena_entry = (24.5, 16.15, math.pi / 2)
    pillars = ((22, 18), (26, 18))
    reinforcement_positions = ((23.6, 21.3), (25.4, 21.3),
                               (21.7, 20.8), (27.25, 20.8),
                               (22.5, 16.5), (26.5, 16.5))
    power_station = (12.5, 19.0)
    mod_station = (24.5, 10.5)
    lift = ((14, 13), (15, 13))

    def __init__(self):
        super().__init__()
        self.power = None
        self.sentinel = Sentinel(24.5, 20.25)
        self.sentinel_started = False
        self.pending_doors = {}
        for room in ((9, 17, 20, 22), (2, 5, 6, 21), (5, 18, 10, 20),
                     (5, 6, 10, 8), (9, 5, 20, 10), (14, 9, 16, 18),
                     (19, 6, 24, 9), (22, 5, 27, 14), (24, 13, 26, 16),
                     (21, 15, 28, 23)):
            self.carve(*room)
        for x, y in ((11, 7), (18, 8), (4, 11), (4, 15), (23, 8), (26, 10)):
            self.grid[y][x] = "2"
        for x, y in self.pillars:
            self.grid[y][x] = "C"
        for x, y in self.gate:
            self.grid[y][x] = "D"
        for x, y in self.lift:
            self.grid[y][x] = "L"
        self.pickups = [
            Pickup("key", 16.5, 6.5),
            Pickup("health", 3.5, 14.5),
            Pickup("health", 25.5, 12.5),
            Pickup("shells", 13.5, 20.5),
            Pickup("shells", 12.5, 6.5),
            Pickup("shells", 24.5, 6.5),
            Pickup("shells", 27.2, 16.5),
            Pickup("health", 21.8, 16.5),
        ]
        self.populate((
            ("runner", 4.5, 17.5), ("spitter", 3.5, 11.5), ("runner", 5.5, 7.5),
            ("weaver", 10.5, 6.5), ("brute", 13.5, 7.5), ("runner", 18.5, 6.5),
            ("spitter", 22.5, 7.5), ("weaver", 25.5, 9.5), ("brute", 24.5, 12.5),
            ("runner", 15.5, 12.5), ("runner", 15.5, 15.5),
        ))

        self.total_enemies += 1

    def enter_sentinel_room(self, x, y):
        if (self.sentinel_started or not self.gate_open or self.enemies
                or not (21 < x < 28 and 15.65 < y < 23)):
            return False
        self.sentinel_started = True
        self.enemies.append(self.sentinel)
        for tx, ty in self.gate:
            self.grid[ty][tx] = "L"
        return True

    def deploy_reinforcements(self, px, py):
        spots = [point for point in self.reinforcement_positions
                 if math.hypot(point[0] - px, point[1] - py) >= 1.8
                 and math.hypot(point[0] - self.sentinel.x, point[1] - self.sentinel.y) >= 1.0]
        if len(spots) < 2:
            return False
        for x, y in spots[:2]:
            self.enemies.append(Enemy("runner", x, y, alert=True))
        self.total_enemies += 2
        return True

    def begin_escape(self, px, py):
        self.pending_doors = {cell: seconds for seconds, cell in self.escape_doors}
        for x, y in set(self.pending_doors) | set(self.lift):
            self.grid[y][x] = "0"
        for kind, x, y in self.escape_spawns:
            if math.hypot(x - px, y - py) < 1.5:
                continue
            if any(math.hypot(x - e.x, y - e.y) < .8 for e in self.enemies):
                continue
            self.enemies.append(Enemy(kind, x, y, alert=True))
            self.total_enemies += 1

    def update_escape_doors(self, elapsed, actors):
        closed = False
        for cell, closes_at in list(self.pending_doors.items()):
            if elapsed < closes_at or any(self.occupies_cell(actor, cell) for actor in actors):
                continue
            x, y = cell
            self.grid[y][x] = "X"
            del self.pending_doors[cell]
            closed = True
        return closed

    def set_power(self, route, actors):
        if route == "lights" and any(self.occupies_cell(actor, cell)
                                     for actor in actors for cell in self.lift):
            return False
        self.power = route
        for x, y in self.lift:
            self.grid[y][x] = "0" if route == "lift" else "L"
        return True

    def protected_cells(self):
        return (super().protected_cells() | set(self.lift)
                | {cell for _, cell in self.escape_doors}
                | {tuple(map(math.floor, point)) for point in (self.shutdown_console, self.reward_chest)})


WAVE_SIZES = (3, 4, 5, 6, 7)
MINI_SENTINEL_WAVE = 10
WAVE_ALERTS = {
    "normal": "ILUMINAÇÃO NORMAL",
    "emergency": "LUZ DE EMERGÊNCIA",
    "flank": "ATAQUE PELOS DOIS LADOS",
    "defense": "DEFENDA O TERMINAL",
    "escort": "ESCOLTE A CÉLULA",
    "mini_sentinel": "MINISSENTINELA",
}


@dataclass(frozen=True)
class ArenaWave:
    condition: str
    roster: tuple[str, ...]
    objective: str = ""

    @property
    def alert(self):
        return WAVE_ALERTS[self.objective or self.condition]


def wave_size(wave):
    if wave <= len(WAVE_SIZES):
        return WAVE_SIZES[wave - 1]
    extra = wave - len(WAVE_SIZES)
    return min(9, WAVE_SIZES[-1] + (extra + 1) // 2)


class ArenaLevel(GridLevel):
    name = "ARENA 07"
    description = "Sala aberta com pilares e linhas de tiro longas."
    record_suffix = ""
    defense_terminal = (14.5, 14.5)
    escort_destination = (14, 6)
    spawn = (14.5, 20.5, -math.pi / 2)
    spawn_points = ((6.5, 7.5), (22.5, 7.5), (13.5, 6.5), (7.5, 15.5),
                    (21.5, 15.5), (17.5, 6.5), (22.5, 19.5),
                    (6.5, 19.5), (12.5, 8.5), (19.5, 9.5), (14.5, 17.5), (14.5, 10.5))

    def __init__(self, rng=None):
        super().__init__()
        self.build_layout()
        self.wave_rng = rng if rng is not None else Random()
        self.wave_blocks = []
        self.mini_sentinel = None

    def draw_wave_block(self):
        start = len(self.wave_blocks) * len(WAVE_SIZES) + 1
        boss_block = start + len(WAVE_SIZES) - 1 == MINI_SENTINEL_WAVE
        events = ["normal", "emergency", "flank"]
        if not boss_block:
            events.append("normal")
        self.wave_rng.shuffle(events)
        if self.wave_blocks:
            previous = [wave.condition for wave in self.wave_blocks[-1][1:1 + len(events)]]
            if events == previous:
                events = events[1:] + events[:1]
        defense = events.index("normal") + 1
        escort = events.index("normal", defense) + 1 if start > MINI_SENTINEL_WAVE else None
        if boss_block:
            events.append("normal")
        objectives = {defense: "defense", escort: "escort"}
        return tuple(self.draw_wave(start + index, event, objectives.get(index, ""))
                     for index, event in enumerate(("normal", *events)))

    def draw_wave(self, wave, condition, objective):
        if wave == MINI_SENTINEL_WAVE:
            return ArenaWave(condition, ("mini_sentinel", "runner", "spitter"), "mini_sentinel")
        if objective == "defense":
            attackers = ("runner",) * (2 if wave <= len(WAVE_SIZES) else 3)
            guards = ("spitter", "spitter", "weaver", "weaver", "flanker", "flanker")
            return ArenaWave(condition, attackers + tuple(
                self.wave_rng.sample(guards, wave_size(wave) - len(attackers))), "defense")
        roster = ("flanker", "flanker") if condition == "flank" else ("runner", "spitter")
        if wave == 1:
            pool = ("runner", "spitter")
        elif condition == "emergency":
            pool = ("runner", "runner", "runner", "spitter", "spitter", "weaver", "weaver")
        else:
            pool = ("runner", "runner", "spitter", "spitter", "weaver")
            if wave >= 4:
                pool += ("brute",) if wave <= len(WAVE_SIZES) else ("brute", "brute", "flanker")
        enemies = roster + tuple(self.wave_rng.sample(pool, wave_size(wave) - len(roster)))
        return ArenaWave(condition, enemies, objective)

    def wave_plan(self, wave):
        block, offset = divmod(wave - 1, len(WAVE_SIZES))
        while len(self.wave_blocks) <= block:
            self.wave_blocks.append(self.draw_wave_block())
        return self.wave_blocks[block][offset]

    def escort_route(self):
        start = tuple(map(int, self.spawn[:2]))
        field = self.flow_field(*self.escort_destination, blocked=getattr(self, "pending_gates", ()))
        route = [start]
        while route[-1] != self.escort_destination:
            x, y = route[-1]
            step = next(cell for cell in ((x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1))
                        if field.get(cell) == field[(x, y)] - 1)
            route.append(step)
        return tuple(route)

    def build_layout(self):
        self.carve(5, 5, 24, 22)
        for x, y in ((9, 8), (9, 9), (19, 8), (19, 10), (11, 13), (11, 14),
                     (17, 13), (17, 14), (8, 18), (20, 18)):
            self.grid[y][x] = "2"

    def protected_cells(self):
        return super().protected_cells() | {tuple(map(int, self.defense_terminal))}

    def spawn_wave(self, wave, px, py):
        # Garanta distância do jogador antes de ordenar os pontos pelo objetivo da onda.
        spots = [(math.hypot(x - px, y - py), x, y) for x, y in self.spawn_points]
        safe_spots = [(x, y) for distance, x, y in sorted(spots, reverse=True) if distance >= 2.0]
        plan = self.wave_plan(wave)
        if plan.objective == "defense":
            def distance_to_terminal(point):
                distance = math.dist(point, self.defense_terminal)
                return distance < 2.5, distance

            safe_spots.sort(key=distance_to_terminal)
        elif plan.condition == "flank":
            center = self.spawn[0]
            west = [point for point in safe_spots if point[0] <= center - 5]
            east = [point for point in safe_spots if point[0] >= center + 5]
            middle = [point for point in safe_spots if abs(point[0] - center) < 5]
            safe_spots = [point for pair in zip_longest(west, east) for point in pair
                          if point is not None] + middle
        extra = max(0, wave - len(WAVE_SIZES))
        strength = 1 + min(.90, extra * .075)
        spawned = [MiniSentinel(x, y) if kind == "mini_sentinel" else
                   Enemy(kind, x, y, hp=ENEMIES[kind]["hp"] * strength, alert=True)
                   for kind, (x, y) in zip(plan.roster, safe_spots)]
        self.mini_sentinel = spawned[0] if plan.objective == "mini_sentinel" else None
        self.enemies.extend(spawned)
        self.total_enemies += len(spawned)


class WarehouseArena(ArenaLevel):
    name = "ARMAZEM"
    description = "Conteineres, docas e rotas pelas laterais."
    record_suffix = "-warehouse"
    defense_terminal = (14.5, 16.5)
    spawn_points = ((5.5, 6.5), (23.5, 6.5), (10.5, 3.5), (18.5, 3.5),
                    (13.5, 6.5), (16.5, 6.5), (3.5, 10.5), (25.5, 11.5),
                    (7.5, 12.5), (21.5, 12.5), (5.5, 19.5), (23.5, 19.5),
                    (14.5, 16.5), (9.5, 20.5), (19.5, 20.5))

    def build_layout(self):
        self.carve(4, 4, 25, 22)
        self.carve(2, 9, 5, 15)
        self.carve(24, 8, 27, 15)
        self.carve(9, 2, 20, 5)
        for x0, y0, x1, y1 in ((8, 7, 11, 11), (18, 7, 21, 11), (13, 9, 16, 15),
                               (6, 14, 10, 17), (19, 14, 23, 17),
                               (11, 17, 13, 19), (16, 17, 18, 19)):
            for y in range(y0, y1):
                self.grid[y][x0:x1] = ["H"] * (x1 - x0)


class SwitchingArena(ArenaLevel):
    name = "CÂMARA DE COMUTAÇÃO"
    description = "Comportas alternam o corredor central e as rotas laterais."
    record_suffix = "-switching"
    defense_terminal = (14.5, 12.5)
    spawn = (14.5, 19.5, -math.pi / 2)
    spawn_points = ((6.5, 5.5), (22.5, 5.5), (14.5, 5.5), (9.5, 7.5),
                    (20.5, 7.5), (6.5, 12.5), (22.5, 12.5), (11.5, 11.5),
                    (17.5, 12.5), (6.5, 17.5), (22.5, 17.5), (11.5, 18.5),
                    (17.5, 18.5), (5.5, 19.5), (23.5, 19.5))
    center_gates = frozenset((x, y) for y in (9, 14) for x in (13, 14, 15))
    side_gates = frozenset(((7, 9), (8, 9), (20, 9), (21, 9),
                            (10, 14), (11, 14), (17, 14), (18, 14)))

    @staticmethod
    def layout_hint(wave):
        block = (wave - 1) // len(WAVE_SIZES)
        return "CORREDORES LATERAIS" if block % 2 else "CORREDOR CENTRAL"

    def build_layout(self):
        self.carve(4, 4, 25, 21)
        for y in (9, 14):
            self.grid[y][6:23] = ["H"] * 17
        for x, y in ((8, 6), (19, 6), (8, 11), (19, 11), (8, 17), (20, 17)):
            self.grid[y][x] = "2"
        self.set_layout(1, ())

    def set_layout(self, wave, actors):
        side_route = (wave - 1) // len(WAVE_SIZES) % 2
        opened, closed = ((self.side_gates, self.center_gates) if side_route
                          else (self.center_gates, self.side_gates))
        for x, y in opened:
            self.grid[y][x] = "0"
        self.pending_gates = closed
        self.close_gates(actors)
        for x, y in self.pending_gates:
            self.grid[y][x] = "0"

    def close_gates(self, actors):
        settled = {cell for cell in self.pending_gates
                   if not any(self.occupies_cell(actor, cell) for actor in actors)}
        for x, y in settled:
            self.grid[y][x] = "L"
        self.pending_gates = self.pending_gates - settled
        return bool(settled)

    def protected_cells(self):
        return super().protected_cells() | self.center_gates | self.side_gates


class BenchLevel(GridLevel):
    name = "BANCADA DE TESTES"
    spawn = (14.5, 18.5, -math.pi / 2)

    def __init__(self):
        super().__init__()
        self.carve(7, 7, 22, 21)
        self.grid[10][12:17] = ["H"] * 5
        for x, y in ((10, 13), (19, 14)):
            self.grid[y][x] = "2"
        self.reset_targets()

    def reset_targets(self):
        self.populate((("brute", 14.5, 12.4), ("weaver", 15.9, 12.7), ("runner", 14.5, 9.5),
                       ("brute", 11.5, 16.1)))
