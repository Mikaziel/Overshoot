"""Mapas do reator e da arena de sobrevivência."""

import math

from .world import Enemy, GridLevel, Pickup


class ReactorLevel(GridLevel):
    name = "SUBNIVEL 03"
    spawn = (14.5, 20.5, -math.pi / 2)
    exit = (15.5, 2.4)
    gate = ((15, 3),)
    power_station = (12.5, 19.0)
    mod_station = (24.5, 10.5)
    lift = ((14, 13), (15, 13))

    def __init__(self):
        super().__init__()
        self.power = None
        for room in ((9, 17, 20, 22), (2, 5, 6, 21), (5, 18, 10, 20),
                     (5, 6, 10, 8), (9, 5, 20, 10), (14, 9, 16, 18),
                     (19, 6, 24, 9), (22, 5, 27, 14), (15, 2, 16, 6)):
            self.carve(*room)
        for x, y in ((11, 7), (18, 8), (4, 11), (4, 15), (23, 8), (26, 10)):
            self.grid[y][x] = "2"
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
        ]
        self.populate((
            ("runner", 4.5, 17.5), ("spitter", 3.5, 11.5), ("runner", 5.5, 7.5),
            ("weaver", 10.5, 6.5), ("brute", 13.5, 7.5), ("runner", 18.5, 6.5),
            ("spitter", 22.5, 7.5), ("weaver", 25.5, 9.5), ("brute", 24.5, 12.5),
            ("runner", 15.5, 12.5), ("runner", 15.5, 15.5),
        ))

    def set_power(self, route, actors):
        if route == "lights":
            for x, y, radius in actors:
                for tx, ty in self.lift:
                    if (x + radius > tx and x - radius < tx + 1
                            and y + radius > ty and y - radius < ty + 1):
                        return False
        self.power = route
        for x, y in self.lift:
            self.grid[y][x] = "0" if route == "lift" else "L"
        return True

    def protected_cells(self):
        return super().protected_cells() | set(self.lift)


WAVES = (
    ("runner", "runner", "spitter"),
    ("runner", "spitter", "runner", "brute"),
    ("weaver", "runner", "spitter", "brute", "runner"),
    ("spitter", "weaver", "runner", "brute", "spitter", "runner"),
    ("brute", "weaver", "spitter", "runner", "brute", "spitter", "runner"),
)


class ArenaLevel(GridLevel):
    name = "ARENA 07"
    spawn = (14.5, 20.5, -math.pi / 2)
    spawn_points = ((6.5, 7.5), (22.5, 7.5), (13.5, 6.5), (7.5, 15.5),
                    (21.5, 15.5), (17.5, 6.5), (22.5, 19.5),
                    (6.5, 19.5), (12.5, 8.5), (19.5, 9.5))

    def __init__(self):
        super().__init__()
        self.carve(5, 5, 24, 22)
        for x, y in ((9, 8), (9, 9), (19, 8), (19, 10), (11, 13), (11, 14),
                     (17, 13), (17, 14), (8, 18), (20, 18)):
            self.grid[y][x] = "2"
        self.total_enemies = sum(map(len, WAVES))

    def spawn_wave(self, wave, px, py):
        # Distância do jogador impede que criaturas apareçam em cima dele.
        spots = sorted(self.spawn_points, key=lambda p: -math.hypot(p[0] - px, p[1] - py))
        for kind, (x, y) in zip(WAVES[wave - 1], spots):
            self.enemies.append(Enemy(kind, x, y, alert=True))
