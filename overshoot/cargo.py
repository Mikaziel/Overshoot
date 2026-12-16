"""Fases de carga com um vagão, trilhos e passagens de serviço."""

from dataclasses import dataclass
import math
from typing import Tuple

from .machinist import Machinist
from .world import Enemy, GridLevel, Pickup


Cell = Tuple[int, int]


@dataclass(frozen=True)
class RailTrip:
    route: Tuple[Cell, ...]
    gates: Tuple[Cell, ...]
    bypass: Tuple[Cell, ...]

    def steps(self):
        for (x, y), (end_x, end_y) in zip(self.route, self.route[1:]):
            dx, dy = end_x - x, end_y - y
            step_x, step_y = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
            for distance in range(1, abs(dx) + abs(dy) + 1):
                yield x + distance * step_x, y + distance * step_y


class RailLevel(GridLevel):
    split_route = ""
    step_seconds = .24
    ambush = None

    def __init__(self):
        super().__init__()
        self.build_layout()
        self.populate(placement for sector in self.guard_placements for placement in sector)
        spawned = iter(self.enemies)
        self.guards_by_stop = tuple(tuple(next(spawned) for _ in sector) for sector in self.guard_placements)
        self.set_track(self.trips)
        for x, y in self.gate_cells:
            self.grid[y][x] = "X"
        self.stop = 0
        self.cart_cell = self.stops[0]
        self.cart_target = None
        self.cart_elapsed = 0.0
        self.cart_step = 0
        self.cart_blocked = False
        self.pending_seals = set()
        self.ambush_open = False

    def set_track(self, trips):
        self.trips = trips
        self.stops = (self.trips[0].route[0], *(trip.route[-1] for trip in self.trips))
        self.rail_steps = tuple(tuple(trip.steps()) for trip in self.trips)
        self.track_cells = {self.stops[0], *(cell for steps in self.rail_steps for cell in steps)}
        route = (self.stops[0], *(point for trip in self.trips for point in trip.route[1:]))
        self.rails = self.build_rails(route)
        self.gate_cells = {cell for trip in self.trips for cell in trip.gates}

    @staticmethod
    def build_rails(route):
        rails = ([], [])
        for i, (x, y) in enumerate(route):
            prev_x, prev_y = route[max(i - 1, 0)]
            next_x, next_y = route[min(i + 1, len(route) - 1)]
            dx, dy = next_x - prev_x, next_y - prev_y
            step_x, step_y = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
            # Deslocar a quina pelos dois eixos mantém os trilhos unidos na curva.
            lead = -1.0 if i == 0 else 0.0
            for rail, offset in zip(rails, (-.37, .37)):
                rail.append((x + .5 - offset * step_y + lead * step_x,
                             y + .5 + offset * step_x + lead * step_y))
        return rails

    @property
    def delivered(self):
        return self.stop == len(self.trips)

    @property
    def blocking_enemies(self):
        return tuple(enemy for enemy in self.guards_by_stop[self.stop] if enemy.hp > 0)

    @property
    def can_extract(self):
        return self.delivered and not self.blocking_enemies

    def tile(self, x, y):
        if (x, y) == self.cart_cell:
            return "W"
        return super().tile(x, y)

    def dispatch(self):
        if self.cart_target is not None or self.delivered or self.blocking_enemies:
            return False
        self.cart_target = self.stop + 1
        self.cart_elapsed = 0
        self.cart_step = 0
        for x, y in self.trips[self.stop].gates:
            self.grid[y][x] = "0"
        return True

    def advance(self, dt, actors):
        changed = self.close_pending_seals(actors)
        if self.cart_target is None:
            return changed

        self.cart_elapsed += dt
        steps = self.rail_steps[self.stop]
        while self.cart_elapsed >= self.step_seconds and self.cart_target is not None:
            next_cell = steps[self.cart_step]
            if any(self.occupies_cell(actor, next_cell) for actor in actors):
                self.cart_elapsed = self.step_seconds
                self.cart_blocked = True
                break
            self.cart_blocked = False
            self.cart_elapsed -= self.step_seconds
            self.cart_cell = next_cell
            self.cart_step += 1
            self.open_ambush()
            changed = True
            if self.cart_step == len(steps):
                trip = self.trips[self.stop]
                self.stop = self.cart_target
                self.cart_target = None
                self.pending_seals.update(set(trip.gates).difference(trip.bypass))
                self.close_pending_seals(actors)
        return changed

    def open_ambush(self):
        if self.ambush is None or self.ambush_open:
            return
        trigger, gate, position = self.ambush
        if self.cart_cell != trigger:
            return
        self.ambush_open = True
        x, y = gate
        self.grid[y][x] = "0"
        enemy = Enemy("shield", *position, alert=True)
        self.enemies.append(enemy)
        guards = list(self.guards_by_stop)
        guards[self.cart_target] += (enemy,)
        self.guards_by_stop = tuple(guards)
        self.total_enemies += 1

    def close_pending_seals(self, actors):
        closed = set()
        for x, y in self.pending_seals:
            if any(self.occupies_cell(actor, (x, y)) for actor in actors):
                continue
            self.grid[y][x] = "X"
            closed.add((x, y))
        self.pending_seals.difference_update(closed)
        return bool(closed)

    def protected_cells(self):
        protected = super().protected_cells() | self.track_cells | self.gate_cells
        if self.ambush:
            protected.add(self.ambush[1])
        return protected


class CargoLevel(RailLevel):
    split_route = "cargo"
    name = "ESTACAO DE CARGA"
    spawn = (14.5, 21.0, -math.pi / 2)
    exit = (14.5, 2.6)
    trips = (
        RailTrip(((14, 19), (14, 13)), ((10, 15), (11, 15), (14, 15), (18, 15), (19, 15)),
                 ((18, 15), (19, 15))),
        RailTrip(((14, 13), (14, 7)), ((10, 9), (11, 9), (14, 9), (18, 9), (19, 9)),
                 ((10, 9), (11, 9))),
    )
    guard_placements = (
        (("runner", 9.5, 17.5), ("flanker", 20.5, 17.5)),
        (("spitter", 19.5, 13.5), ("flanker", 8.5, 12.5), ("flanker", 21.5, 10.5)),
        (("brute", 13.5, 6.5), ("weaver", 8.5, 5.5), ("flanker", 20.5, 5.5)),
    )

    def build_layout(self):
        self.carve(6, 4, 23, 22)
        self.carve(12, 2, 18, 5)
        for y in (15, 9):
            self.grid[y][6:23] = ["1"] * 17
        for x, y in ((8, 19), (20, 19), (9, 12), (17, 12), (20, 13),
                     (9, 6), (17, 6), (20, 7)):
            self.grid[y][x] = "2"
        self.pickups = [
            Pickup("health", 8.5, 20.5),
            Pickup("shells", 19.5, 20.5),
            Pickup("shells", 8.5, 11.5),
            Pickup("health", 21.5, 11.5),
            Pickup("shells", 12.5, 7.5),
        ]


class YardLevel(RailLevel):
    width = 35
    workshop_switch = (18.5, 14.5)
    workshop_locker = (32.5, 19.5)
    workshop_doors = ((26, 16), (26, 20))
    split_route = "yard"
    name = "PATIO DE MANOBRAS"
    spawn = (4.5, 21.0, -math.pi / 2)
    exit = (9.5, 2.6)
    step_seconds = .32
    ambush = ((4, 16), (2, 16), (1.5, 16.5))
    trips = (
        RailTrip(((4, 19), (4, 16), (17, 16)),
                 ((13, 14), (13, 16), (13, 19), (13, 20)), ((13, 19), (13, 20))),
        RailTrip(((17, 16), (20, 16), (20, 9)),
                 ((15, 12), (16, 12), (20, 12), (23, 12)), ((15, 12), (16, 12))),
        RailTrip(((20, 9), (23, 9), (23, 7), (9, 7)),
                 ((13, 5), (13, 7), (13, 9), (13, 10)), ((13, 9), (13, 10))),
        RailTrip(((9, 7), (6, 7), (6, 3)),
                 ((4, 4), (5, 4), (6, 4), (10, 4), (11, 4)), ((10, 4), (11, 4))),
    )
    guard_placements = (
        (("runner", 8.5, 15.5), ("spitter", 11.5, 17.5)),
        (("flanker", 22.5, 20.5), ("brute", 24.5, 16.5)),
        (("weaver", 15.5, 10.5), ("spitter", 18.5, 5.5), ("flanker", 25.5, 5.5)),
        (("flanker", 10.5, 8.5), ("brute", 5.5, 5.5)),
        (("runner", 11.5, 3.5),),
    )

    def build_layout(self):
        self.workshop_selected = False
        self.workshop_looted = False
        self.carve(27, 14, 34, 22)
        for x, y in self.workshop_doors:
            self.grid[y][x] = "X"
        self.grid[18][30] = self.grid[17][32] = "2"
        self.carve(2, 2, 26, 22)
        self.carve(1, 15, 2, 18)
        self.grid[16][2] = "X"
        for y in range(2, 22):
            self.grid[y][13] = "1"
        self.grid[12][2:26] = ["1"] * 24
        self.grid[4][2:13] = ["1"] * 11
        for x, y in ((6, 18), (7, 18), (10, 14), (11, 14), (15, 18), (16, 18), (23, 18),
                     (16, 14), (24, 15), (17, 10), (21, 5), (22, 5), (24, 10), (11, 6),
                     (4, 8), (8, 9), (9, 9), (3, 5), (8, 3)):
            self.grid[y][x] = "2"
        self.pickups = [
            Pickup("shells", 3.5, 19.5),
            Pickup("health", 11.5, 19.5),
            Pickup("shells", 17.5, 20.5),
            Pickup("health", 24.5, 14.5),
            Pickup("shells", 16.5, 8.5),
            Pickup("health", 20.5, 4.5),
            Pickup("shells", 10.5, 10.5),
            Pickup("health", 3.5, 6.5),
        ]


    @property
    def can_divert(self):
        return self.stop == 1 and self.cart_target is None and not self.workshop_selected

    def divert_to_workshop(self):
        if not self.can_divert:
            return
        original = self.trips[1]
        outward = RailTrip(((17, 16), (29, 16), (29, 20)), self.workshop_doors, self.workshop_doors)
        inward = RailTrip(((29, 20), (20, 20), (20, 9)), original.gates, original.bypass)
        self.set_track((self.trips[0], outward, inward, *self.trips[2:]))
        guards = (Enemy("spitter", 32.5, 15.5), Enemy("scrapper", 31.5, 20.5))
        self.enemies.extend(guards)
        self.guards_by_stop = (*self.guards_by_stop[:2], guards, *self.guards_by_stop[2:])
        self.total_enemies += len(guards)
        self.workshop_selected = True
        self.split_route = "yard-workshop"

    def open_workshop_locker(self):
        if self.workshop_looted or not self.workshop_selected or self.stop < 2:
            return
        if any(enemy.hp > 0 for enemy in self.guards_by_stop[2]):
            return
        self.workshop_looted = True
        self.pickups.extend((Pickup("health", 32.5, 20.5), Pickup("shells", 31.5, 19.5)))

    def protected_cells(self):
        return super().protected_cells() | set(self.workshop_doors) | {(18, 14), (32, 19)}


class SortingLevel(RailLevel):
    name = "TERMINAL DE TRIAGEM"
    spawn = (14.5, 21.0, -math.pi / 2)
    exit = (25.5, 10.5)
    arena_gate = ((17, 5), (17, 6), (17, 7))
    boss_entry = (18.5, 6.5, 0.0)
    receivers = ((21.5, 3.5), (21.5, 9.5))
    data_origin = (4.5, 6.5)
    data_terminal = (9.5, 6.5)
    maintenance_door = (6, 3)
    saboteur_entry = (13.5, 6.5)
    switch = (17.5, 20.5)
    routes = ("short", "long")
    branch_trips = {
        "short": (
            RailTrip(((14, 19), (14, 13)), tuple((x, 16) for x in range(12, 17)), ((12, 16),)),
            RailTrip(((14, 13), (14, 6)), tuple((x, 10) for x in range(12, 17)), ((16, 10),)),
        ),
        "long": (
            RailTrip(((14, 19), (6, 19), (6, 13)), tuple((x, 16) for x in range(3, 10)), ((4, 16),)),
            RailTrip(((6, 13), (6, 6), (14, 6)), tuple((x, 10) for x in range(3, 10)), ((8, 10),)),
        ),
    }
    branch_guards = {
        "short": ((("runner", 12.5, 20.5),),
                  (("shield", 15.5, 14.5), ("flanker", 13.5, 12.5)),
                  (("amplifier", 12.5, 5.5), ("spitter", 15.5, 5.5))),
        "long": ((("runner", 7.5, 20.5),),
                 (("amplifier", 5.5, 13.5), ("flanker", 8.5, 12.5)),
                 (("brute", 15.5, 5.5), ("spitter", 13.5, 4.5))),
    }

    @property
    def split_route(self):
        return f"sorting-{self.branch}" if self.branch else ""

    def __init__(self, branch=None):
        self.branch = branch
        self.trips = self.branch_trips[branch or "short"]
        self.guard_placements = self.branch_guards[branch] if branch else ((), (), ())
        super().__init__()
        self.machinist = Machinist(24.5, 6.5)
        self.boss_started = False
        self.arena_open = False
        self.total_enemies += 1
        self.data_position = self.data_origin
        self.carrying_data = False
        self.data_status = "search"
        self.data_remaining = 0
        self.saboteur_started = False

    def build_layout(self):
        self.carve(3, 4, 17, 8)
        self.carve(4, 1, 9, 3)
        x, y = self.maintenance_door
        self.grid[y][x] = "X"
        self.carve(18, 2, 27, 12)
        for x, y in self.arena_gate:
            self.grid[y][x] = "X"
        self.carve(3, 18, 24, 22)
        self.carve(12, 7, 17, 19)
        self.carve(3, 7, 10, 19)
        for x, y in ((4, 14), (9, 12), (7, 8), (25, 4), (25, 8)):
            self.grid[y][x] = "2"
        for branch in self.routes:
            if branch != self.branch:
                for x, y in self.branch_trips[branch][0].gates:
                    self.grid[y][x] = "X"
        if self.branch == "long":
            self.pickups = [Pickup("health", 4.5, 13.5), Pickup("shells", 5.5, 11.5)]

    def dispatch(self):
        return self.branch is not None and super().dispatch()


    @property
    def can_extract(self):
        return super().can_extract and self.machinist.hp <= 0

    def open_boss_arena(self):
        self.arena_open = True
        for x, y in self.arena_gate:
            self.grid[y][x] = "0"

    def start_boss(self):
        self.boss_started = True
        self.enemies.append(self.machinist)

    def restore_boss_arena(self):
        self.stop = len(self.trips)
        self.cart_cell = self.stops[-1]
        self.enemies.clear()
        self.guards_by_stop = tuple(() for _ in self.stops)
        for trip in self.trips:
            for x, y in trip.bypass:
                self.grid[y][x] = "0"
        self.open_boss_arena()
        self.start_boss()

    def start_data_transfer(self):
        self.carrying_data = False
        self.data_position = None
        self.data_status = "upload"
        self.data_remaining = 6
        if not self.saboteur_started:
            self.saboteur_started = True
            self.enemies.append(Enemy("saboteur", *self.saboteur_entry, alert=True))
            self.total_enemies += 1

    def open_maintenance(self, supplies=True):
        self.data_position = None
        self.data_status = "done"
        x, y = self.maintenance_door
        self.grid[y][x] = "0"
        if supplies:
            self.pickups.extend((Pickup("health", 5.5, 2.5),
                                 Pickup("shells", 6.5, 1.5), Pickup("shells", 7.5, 2.5)))

    def protected_cells(self):
        data_cells = {tuple(map(int, point)) for point in (self.data_terminal, self.saboteur_entry)}
        return super().protected_cells() | set(self.arena_gate) | data_cells | {self.maintenance_door}
