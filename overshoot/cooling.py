"""Rotas inundadas da Central de Refrigeração."""

import math

from .world import GridLevel, Pickup


DRAIN_RANGE = 6.0
DRAIN_TICK = .35
DRAIN_AMOUNT = 10


class CoolingLevel(GridLevel):
    name = "CENTRAL DE REFRIGERAÇÃO"
    spawn = (14.5, 21.5, -math.pi / 2)
    exit = (14.5, 2.7)
    valves = ((8.5, 17.5), (20.5, 10.5))
    flooded_gates = (
        ((9, 15), (10, 15), (14, 15), (15, 15)),
        ((14, 8), (15, 8), (19, 8), (20, 8)),
    )

    def __init__(self):
        super().__init__()
        self.drained = 0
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
        return self.active_valve is None and not self.enemies

    def drain_section(self):
        for x, y in self.flooded_gates[self.drained]:
            self.grid[y][x] = "0"
        self.drained += 1

    def protected_cells(self):
        return (super().protected_cells() | {tuple(map(int, point)) for point in self.valves}
                | {cell for section in self.flooded_gates for cell in section})
