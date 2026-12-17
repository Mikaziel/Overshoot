"""Disco que atravessa alvos uma vez por sentido e procura o jogador na volta."""

from dataclasses import dataclass, field
import math

from .config import DISC, ENEMIES, PULSE, WEAPONS


@dataclass
class ReturningDisc:
    x: float
    y: float
    dx: float
    dy: float
    travelled: float = 0
    age: float = 0
    returning: bool = False
    outbound_hits: set = field(default_factory=set)
    inbound_hits: set = field(default_factory=set)

    def advance(self, game, dt):
        spec = WEAPONS[DISC]
        self.age += dt
        if self.age > 5:
            return False
        distance = dt * spec["speed"]
        steps = max(1, math.ceil(distance / .10))
        step = distance / steps
        for _ in range(steps):
            if self.returning:
                if math.hypot(game.px - self.x, game.py - self.y) <= .21:
                    return False
                if game.level.line_of_sight(self.x, self.y, game.px, game.py):
                    tx, ty = game.px, game.py
                else:
                    tx, ty = game.level.waypoint(self, game.flow, game.px, game.py)
                dx, dy = tx - self.x, ty - self.y
                length = max(.001, math.hypot(dx, dy))
                self.dx, self.dy = dx / length, dy / length
            nx, ny = self.x + self.dx * step, self.y + self.dy * step
            if game.level.solid(nx, ny):
                if self.returning:
                    return False
                self.returning = True
                continue
            self.x, self.y = nx, ny
            hits = self.inbound_hits if self.returning else self.outbound_hits
            for enemy in tuple(game.level.enemies):
                key = id(enemy)
                if key in hits or enemy.hp <= 0 or math.hypot(nx - enemy.x, ny - enemy.y) > ENEMIES[enemy.kind]["radius"] + .16:
                    continue
                if not game.level.line_of_sight(nx, ny, enemy.x, enemy.y):
                    continue
                multiplier = game.arena_run.weapon_multiplier(DISC, game.elapsed) if game.arena_run else 1
                damage = game.damage_enemy(enemy, spec["damage"] * multiplier, PULSE, 4, source=DISC,
                                           origin=(nx - self.dx * .2, ny - self.dy * .2))
                if damage > 0:
                    first = not self.outbound_hits and not self.inbound_hits
                    if self.returning and key in self.outbound_hits:
                        game.award_contract("disc_loop")
                    hits.add(key)
                    game.finish_shot(first, charge=first)
                    game.arena_weapon_landed(DISC, damage, multiplier)
            self.travelled += step
            if self.travelled >= spec["range"]:
                self.returning = True
        return True
