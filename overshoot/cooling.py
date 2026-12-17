"""Rotas inundadas da Central de Refrigeração."""

import math

from .world import Enemy, GridLevel, Pickup


DRAIN_RANGE = 6.0
DRAIN_TICK = .35
DRAIN_AMOUNT = 10


class CoolingLevel(GridLevel):
    name = "CENTRAL DE REFRIGERAÇÃO"
    spawn = (14.5, 21.5, -math.pi / 2)
    exit = (14.5, 2.7)
    valves = ((8.5, 17.5), (20.5, 10.5))
    boss_entry = (14.5, 7.4, -math.pi / 2)
    vents = ((8.5, 4.5), (21.5, 4.5))
    flooded_gates = (
        ((9, 15), (10, 15), (14, 15), (15, 15)),
        ((14, 8), (15, 8), (19, 8), (20, 8)),
    )

    def __init__(self):
        super().__init__()
        self.drained = 0
        self.guardian = None
        self.carve(6, 2, 23, 23)
        for y in (8, 15):
            self.grid[y][6:23] = ["2"] * 17
        for row in self.flooded_gates:
            for x, y in row:
                self.grid[y][x] = "F"
        for x, y in ((11, 19), (18, 19), (10, 12), (17, 11), (11, 4), (17, 5)):
            self.grid[y][x] = "H"
        self.populate((
            ("runner", 13.5, 17.5), ("drainer", 9.5, 19.5), ("spitter", 20.5, 18.5),
            ("runner", 10.5, 13.5), ("drainer", 20.5, 12.5), ("shield", 16.5, 10.5),
            ("spitter", 11.5, 5.5), ("drainer", 15.5, 4.0), ("brute", 20.5, 4.5),
        ))
        self.pickups = [
            Pickup("shells", 18.5, 21.5), Pickup("health", 7.5, 12.5),
            Pickup("shells", 18.5, 10.5), Pickup("health", 21.5, 5.5),
        ]

    @property
    def active_valve(self):
        return self.valves[self.drained] if self.drained < len(self.valves) else None

    @property
    def can_extract(self):
        return self.guardian is not None and self.guardian.hp <= 0 and not self.enemies

    @property
    def active_vent(self):
        if self.guardian is None or self.guardian.hp <= 0:
            return None
        return self.vents[self.guardian.vent_side]

    def enter_guardian_room(self, py):
        if self.guardian is not None or self.active_valve is not None or self.enemies or py >= 8:
            return False
        self.guardian = CoolingGuardian(14.5, 4.2)
        self.enemies.append(self.guardian)
        self.total_enemies += 1
        return True

    def restore_guardian_room(self):
        while self.active_valve is not None:
            self.drain_section()
        self.enemies.clear()
        self.enter_guardian_room(self.boss_entry[1])

    def drain_section(self):
        for x, y in self.flooded_gates[self.drained]:
            self.grid[y][x] = "0"
        self.drained += 1

    def protected_cells(self):
        return (super().protected_cells() | {tuple(map(int, point)) for point in (*self.valves, *self.vents)}
                | {cell for section in self.flooded_gates for cell in section})


class CoolingGuardian(Enemy):
    pressure_width = .85
    exposure_seconds = 4.0

    def __init__(self, x, y):
        super().__init__("guardian", x, y, alert=True)
        self.pattern = "patrol"
        self.timer = 1.0
        self.lane = x
        self.vent_side = 0
        self.pressure_hit = False

    @property
    def exposed(self):
        return self.pattern == "exposed"

    @property
    def pressurized(self):
        return self.pattern in ("aim_pressure", "pressure")

    def vent(self):
        if not self.pressurized:
            return False
        self.pattern, self.timer = "exposed", self.exposure_seconds
        self.vent_side = 1 - self.vent_side
        return True

    def update(self, game, dt):
        self.timer = max(0, self.timer - dt)
        in_chamber = 2 < game.py < 8
        if self.pattern == "patrol" and self.timer == 0 and in_chamber:
            self.lane = game.px
            self.pattern, self.timer = "aim_pressure", 2.1
            self.pressure_hit = False
            game.sound_at("sentinel_aim", .5, self.x, self.y)
            game.notify("PRESSÃO SUBINDO | ABRA A VÁLVULA MARCADA", 2)
        elif self.pattern == "aim_pressure" and self.timer == 0:
            self.pattern, self.timer = "pressure", 1.25
            game.sound_at("pulse", .5, self.lane, 5)
        elif self.pattern == "pressure":
            if in_chamber and not self.pressure_hit and abs(game.px - self.lane) < self.pressure_width:
                self.pressure_hit = True
                game.hurt(24, "PRESSÃO", (self.lane, self.y))
            if self.timer == 0:
                self.pattern, self.timer = "patrol", 1.15
        elif self.exposed and self.timer == 0:
            self.pattern, self.timer = "patrol", 1.3
