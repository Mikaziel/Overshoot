"""Mapa e geometria de colisões, independentes da janela e do Pygame."""

from collections import deque
from dataclasses import dataclass, field
import math
from typing import Optional, Tuple

from .config import ENEMIES, MAX_DISTANCE, SCRAP_LIFT_SECONDS


@dataclass
class RayHit:
    distance: float
    texture_u: float
    tile: str
    side: int
    cell: Optional[Tuple[int, int]] = None


@dataclass
class Enemy:
    kind: str
    x: float
    y: float
    hp: float = 0
    cooldown: float = 0.8
    alert: bool = False
    flash: float = 0
    phase: float = 0
    attack: float = 0
    charge: float = 0
    charge_dx: float = 0
    charge_dy: float = 0
    web_cell: Optional[Tuple[int, int]] = None
    shield_angle: float = 0
    plate_time: float = 0
    link: Optional["Enemy"] = field(default=None, repr=False, compare=False)
    burrow_target: Optional[Tuple[float, float]] = None
    burrow_time: float = 0
    burrow_recovery: float = 0
    drain_timer: float = 0
    drain_recovery: float = 0
    rival: Optional["Enemy"] = field(default=None, repr=False, compare=False)
    rival_until: float = 0
    marked_until: float = 0
    max_hp: float = field(init=False)

    @property
    def lifting_plate(self):
        return self.kind == "scrapper" and self.plate_time < SCRAP_LIFT_SECONDS

    def shield_blocks(self, x, y):
        if self.kind not in ("shield", "scrapper") or self.lifting_plate:
            return False
        dx, dy = x - self.x, y - self.y
        return dx * math.cos(self.shield_angle) + dy * math.sin(self.shield_angle) > .55 * math.hypot(dx, dy)

    def turn_shield(self, dx, dy, dt):
        difference = (math.atan2(dy, dx) - self.shield_angle + math.pi) % math.tau - math.pi
        limit = 1.5 * dt
        self.shield_angle += max(-limit, min(limit, difference))

    def __post_init__(self):
        base = ENEMIES[self.kind]["hp"]
        self.hp = self.hp or base
        self.max_hp = max(self.hp, base)


@dataclass
class Barrier:
    owner: Enemy
    remaining: float = 5.0
    durability: int = 2


@dataclass
class Pickup:
    kind: str
    x: float
    y: float
    taken: bool = False


@dataclass
class Projectile:
    x: float
    y: float
    vx: float
    vy: float
    damage: int
    age: float = 0
    appearance: str = "acid"
    owner: Optional[Enemy] = field(default=None, repr=False, compare=False)


class GridLevel:
    name = ""
    width, height = 29, 24
    exit = None
    gate = ()
    secret = None
    mod_station = None
    power_station = None

    def __init__(self):
        self.grid = [["1" for _ in range(self.width)] for _ in range(self.height)]
        self.secret_open = False
        self.gate_open = False
        self.barriers = {}
        self.enemies = []
        self.pickups = []
        self.total_enemies = 0

    def populate(self, placements):
        self.enemies = [Enemy(kind, x, y, phase=i * 1.7)
                        for i, (kind, x, y) in enumerate(placements)]
        self.total_enemies = len(self.enemies)

    def update_barriers(self, dt):
        changed = False
        for cell, barrier in list(self.barriers.items()):
            barrier.remaining -= dt
            if barrier.remaining <= 0:
                del self.barriers[cell]
                changed = True
        return changed

    def protected_cells(self):
        points = [self.spawn[:2], self.exit, self.mod_station, self.power_station]
        points.extend((item.x, item.y) for item in self.pickups if not item.taken)
        return {tuple(map(math.floor, point)) for point in points if point is not None} | set(self.gate)

    def open_secret(self):
        if self.secret is None or self.secret_open:
            return
        self.grid[self.secret[1]][self.secret[0]] = "0"
        self.secret_open = True


    def carve(self, x0, y0, x1, y1):
        for y in range(y0, y1):
            for x in range(x0, x1):
                self.grid[y][x] = "0"

    def tile(self, x, y):
        if 0 <= x < self.width and 0 <= y < self.height:
            return "B" if (x, y) in self.barriers else self.grid[y][x]
        return "1"

    def solid(self, x, y):
        return self.tile(math.floor(x), math.floor(y)) != "0"

    @staticmethod
    def occupies_cell(actor, cell):
        x, y, radius = actor
        tx, ty = cell
        return (x + radius > tx and x - radius < tx + 1
                and y + radius > ty and y - radius < ty + 1)

    def can_stand(self, x, y, radius):
        return self.blocking_tile(x, y, radius) is None

    def blocking_tile(self, x, y, radius):
        for ty in range(math.floor(y - radius), math.floor(y + radius) + 1):
            for tx in range(math.floor(x - radius), math.floor(x + radius) + 1):
                tile = self.tile(tx, ty)
                if tile == "0":
                    continue
                nx = max(tx, min(x, tx + 1))
                ny = max(ty, min(y, ty + 1))
                if (x - nx) ** 2 + (y - ny) ** 2 < radius ** 2:
                    return tile
        return None

    def move(self, x, y, dx, dy, radius):
        # Subpassos impedem que o dash ou uma queda de FPS atravessem paredes.
        steps = max(1, math.ceil(max(abs(dx), abs(dy)) / 0.08))
        for _ in range(steps):
            if self.can_stand(x + dx / steps, y, radius):
                x += dx / steps
            if self.can_stand(x, y + dy / steps, radius):
                y += dy / steps
        return x, y

    def raycast(self, x, y, dx, dy, max_distance=MAX_DISTANCE):
        """DDA: a distância é o parâmetro do raio, sem correção olho de peixe."""
        tx, ty = math.floor(x), math.floor(y)
        if self.tile(tx, ty) != "0":
            return RayHit(0.001, 0, self.tile(tx, ty), 0)
        delta_x = abs(1 / dx) if abs(dx) > 1e-12 else float("inf")
        delta_y = abs(1 / dy) if abs(dy) > 1e-12 else float("inf")
        step_x, step_y = (1 if dx >= 0 else -1), (1 if dy >= 0 else -1)
        side_x = ((tx + 1 - x) if dx >= 0 else (x - tx)) * delta_x if math.isfinite(delta_x) else float("inf")
        side_y = ((ty + 1 - y) if dy >= 0 else (y - ty)) * delta_y if math.isfinite(delta_y) else float("inf")
        for _ in range(128):
            if side_x < side_y:
                distance = side_x
                side_x += delta_x
                tx += step_x
                side = 0
            else:
                distance = side_y
                side_y += delta_y
                ty += step_y
                side = 1
            if distance > max_distance:
                return RayHit(max_distance, 0, "1", side)
            tile = self.tile(tx, ty)
            if tile != "0":
                u = ((y + distance * dy) if side == 0 else (x + distance * dx)) % 1
                if (side == 0 and dx > 0) or (side == 1 and dy < 0):
                    u = 1 - u
                return RayHit(max(distance, 0.001), u, tile, side, (tx, ty))
        return RayHit(max_distance, 0, "1", 0)

    def line_of_sight(self, x, y, target_x, target_y):
        dx, dy = target_x - x, target_y - y
        distance = math.hypot(dx, dy)
        if distance < 0.001:
            return True
        return self.raycast(x, y, dx / distance, dy / distance).distance >= distance - 0.02

    def flow_field(self, x, y, *, blocked=()):
        """Distâncias em blocos usadas pelos inimigos para contornar obstáculos."""
        start = (math.floor(x), math.floor(y))
        field = {start: 0}
        queue = deque([start])
        while queue:
            tx, ty = queue.popleft()
            for cell in ((tx - 1, ty), (tx + 1, ty), (tx, ty - 1), (tx, ty + 1)):
                if cell not in field and cell not in blocked and self.tile(*cell) == "0":
                    field[cell] = field[(tx, ty)] + 1
                    queue.append(cell)
        return field

    def waypoint(self, enemy, field, target_x, target_y):
        if self.line_of_sight(enemy.x, enemy.y, target_x, target_y):
            return target_x, target_y
        cell = (math.floor(enemy.x), math.floor(enemy.y))
        best, value = cell, field.get(cell, 10000)
        for neighbor in ((cell[0] - 1, cell[1]), (cell[0] + 1, cell[1]),
                         (cell[0], cell[1] - 1), (cell[0], cell[1] + 1)):
            if field.get(neighbor, 10000) < value:
                best, value = neighbor, field[neighbor]
        return best[0] + 0.5, best[1] + 0.5

    def open_gate(self):
        for x, y in self.gate:
            self.grid[y][x] = "0"
        self.gate_open = True


class Level(GridLevel):
    name = "SETOR 07"
    spawn = (5.5, 20.5, -math.pi / 2)
    exit = (24.5, 2.5)
    gate = ((24, 4),)
    secret = (10, 20)
    mod_station = (12.5, 21.5)

    def __init__(self):
        super().__init__()
        # Salas desenhadas à mão: desembarque, contenção, laboratório e reator.
        for room in ((2, 17, 9, 22), (4, 12, 7, 19), (2, 7, 13, 14),
                     (11, 10, 22, 13), (18, 5, 27, 14), (10, 4, 21, 7),
                     (7, 1, 15, 7), (11, 16, 25, 22), (11, 12, 14, 18),
                     (21, 12, 24, 18), (21, 1, 27, 4), (24, 3, 25, 6)):
            self.carve(*room)
        # Colunas fornecem cobertura sem bloquear a navegação.
        for x, y in ((7, 10), (8, 10), (19, 8), (19, 9), (23, 10),
                     (16, 18), (16, 19), (21, 19), (10, 3)):
            self.grid[y][x] = "2"
        for x, y in self.gate:
            self.grid[y][x] = "D"
        # Atalho oculto entre a sala inicial e o depósito de munição.
        self.grid[20][9] = "0"
        self.grid[20][10] = "S"
        self.populate((
            ("runner", 5.5, 13.5), ("runner", 9.5, 8.5),
            ("spitter", 3.5, 8.5), ("spitter", 12.5, 11.5),
            ("runner", 11.5, 5.5), ("brute", 12.5, 2.5),
            ("runner", 13.5, 20.5), ("spitter", 23.5, 20.5),
            ("brute", 19.5, 11.5), ("spitter", 16.5, 11.5),
            ("runner", 21.5, 6.5), ("brute", 25.5, 6.5),
        ))
        self.pickups = [Pickup(kind, x, y) for kind, x, y in (
            ("shells", 6.5, 18.5), ("health", 3.5, 18.5),
            ("key", 3.5, 9.5), ("shells", 10.5, 12.5),
            ("health", 8.5, 2.5), ("shells", 13.5, 3.5),
            ("shells", 12.5, 20.5), ("health", 24.5, 18.5),
            ("shells", 25.5, 8.5), ("health", 20.5, 5.5),
        )]

    def open_secret(self):
        if self.secret_open:
            return
        super().open_secret()
        self.pickups.extend([Pickup("shells", 11.5, 20.5), Pickup("health", 11.5, 21.5)])


class ReturnLevel(Level):
    name = "VOLTA AO SETOR 07"
    spawn = (24.5, 2.5, math.pi / 2)
    exit = (5.5, 20.5)
    clue = (21.5, 5.5)
    workshop_doors = ((20, 2), (18, 3))
    magnetic_case = (17.5, 1.5)

    def __init__(self):
        super().__init__()
        self.open_gate()
        self.clue_read = False
        for x in range(4, 7):
            self.grid[14][x] = "X"
        self.carve(8, 18, 12, 19)
        self.carve(16, 1, 20, 3)
        self.grid[0][16:20] = ["H"] * 4
        for x, y in self.workshop_doors:
            self.grid[y][x] = "D"
        self.populate((("digger", 23.5, 7.5), ("spitter", 19.5, 6.5),
                       ("amplifier", 12.5, 10.5), ("runner", 15.5, 11.5),
                       ("digger", 13.5, 17.5), ("shield", 11.5, 20.5),
                       ("runner", 5.5, 20.5)))
        self.pickups = [Pickup("shells", 22.5, 5.5), Pickup("health", 14.5, 11.5),
                        Pickup("shells", 12.5, 17.5)]

    def read_clue(self):
        self.clue_read = True
        for x, y in self.workshop_doors:
            self.grid[y][x] = "0"

    def protected_cells(self):
        return (super().protected_cells() | {tuple(map(int, self.clue)), self.secret,
                                             tuple(map(int, self.magnetic_case)), *self.workshop_doors})


def ray_circle(x, y, dx, dy, cx, cy, radius):
    """Primeira interseção positiva de um raio normalizado e um círculo."""
    ox, oy = cx - x, cy - y
    along = ox * dx + oy * dy
    perpendicular_sq = ox * ox + oy * oy - along * along
    if perpendicular_sq > radius * radius:
        return None
    half = math.sqrt(max(0, radius * radius - perpendicular_sq))
    near, far = along - half, along + half
    return near if near >= 0 else (0.0 if far >= 0 else None)
