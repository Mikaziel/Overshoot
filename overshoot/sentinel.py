"""Padrões de combate da Sentinela e da variante de Incursão."""

import math

from .config import ENEMIES, ORANGE, PULSE
from .world import Enemy, Projectile


class Sentinel(Enemy):
    kind = "sentinel"
    stats = ENEMIES[kind]
    first_attack = "volley"
    exposure_time = 3.25
    charge_speed = 5.5
    charge_time = 1.35
    attack_range = math.inf
    burst_count = 3
    volley_damage = 8
    crash_tiles = ("C",)
    can_call_reinforcements = True

    def __init__(self, x, y):
        super().__init__(self.kind, x, y, alert=True)
        self.pattern = "patrol"
        self.timer = .9
        self.next_attack = self.first_attack
        self.direction = (0.0, -1.0)
        self.bursts_left = 0
        self.charge_hit = False
        self.reinforced = False
        self.shield_feedback = 0.0

    @property
    def exposed(self):
        return self.pattern == "exposed"

    def update(self, game, dt):
        self.shield_feedback = max(0.0, self.shield_feedback - dt)
        if self.pattern == "charge":
            self.advance_charge(game, dt)
            return

        self.timer = max(0.0, self.timer - dt)
        if self.pattern in ("exposed", "recover"):
            if self.timer == 0:
                self.pattern, self.timer = "patrol", .45
            return
        # Os reforços entram entre ataques, para preservar a abertura do núcleo.
        if (self.can_call_reinforcements and not self.reinforced
                and self.pattern == "patrol" and self.hp <= self.stats["hp"] * .52):
            if game.level.deploy_reinforcements(game.px, game.py):
                self.reinforced = True
                game.notify("REFORCOS NA ARENA. Um pulso pode atingir varios alvos.", 3)
                game.audio.play("ready", .35)
        if self.pattern == "aim_charge":
            if self.timer == 0:
                self.pattern, self.timer = "charge", self.charge_time
                self.charge_hit = False
                game.sound_at("dash", .56, self.x, self.y)
            return
        if self.pattern == "aim_volley":
            if self.timer == 0:
                self.fire_burst(game)
            return

        dx, dy = game.px - self.x, game.py - self.y
        distance = math.hypot(dx, dy)
        visible = game.level.line_of_sight(self.x, self.y, game.px, game.py)
        if self.timer == 0 and visible and .01 < distance <= self.attack_range:
            if self.next_attack == "volley":
                self.pattern, self.timer = "aim_volley", .68
                self.bursts_left = self.burst_count
                self.next_attack = "charge"
                game.sound_at("sentinel_aim", .46, self.x, self.y)
            else:
                # A direção fica fixa desde o aviso, então desviar para o lado funciona.
                self.direction = (dx / distance, dy / distance)
                self.pattern, self.timer = "aim_charge", .78
                self.next_attack = "volley"
                game.sound_at("sentinel_aim", .61, self.x, self.y)
        elif not visible or distance > 3.2:
            tx, ty = game.level.waypoint(self, game.flow, game.px, game.py)
            dx, dy = tx - self.x, ty - self.y
            distance = math.hypot(dx, dy)
            if distance > .02:
                step = min(distance, dt * self.stats["speed"])
                self.x, self.y = game.level.move(self.x, self.y, dx / distance * step,
                                                 dy / distance * step, self.stats["radius"])

    def fire_burst(self, game):
        angle = math.atan2(game.py - self.y, game.px - self.x)
        for offset in (-.20, 0, .20):
            direction = angle + offset
            game.projectiles.append(Projectile(self.x, self.y, math.cos(direction) * 4.5,
                                                math.sin(direction) * 4.5, self.volley_damage, appearance="plasma", owner=self))
        game.sound_at("sentinel_volley", .43, self.x, self.y)
        self.bursts_left -= 1
        if self.bursts_left:
            self.timer = .28
        else:
            self.pattern, self.timer = "recover", .55

    def advance_charge(self, game, dt):
        distance = min(dt, self.timer) * self.charge_speed
        self.timer = max(0.0, self.timer - dt)
        dx, dy = self.direction
        steps = max(1, math.ceil(distance / .08))
        step = distance / steps
        for _ in range(steps):
            x, y = self.x + dx * step, self.y + dy * step
            hit = game.level.blocking_tile(x, y, self.stats["radius"])
            if hit in self.crash_tiles:
                self.pattern, self.timer = "exposed", self.exposure_time
                game.spark(x, y, PULSE, 22)
                game.audio.play("sentinel_crash", .65)
                game.notify("NUCLEO EXPOSTO! Atire ou use a Sobrecarga [Q].", 2.6)
                return
            if hit is not None:
                self.pattern, self.timer = "recover", .85
                game.spark(self.x, self.y, ORANGE, 9)
                game.audio.play("sentinel_crash", .34)
                return
            self.x, self.y = x, y
            if not self.charge_hit and math.hypot(game.px - x, game.py - y) < .69:
                self.charge_hit = True
                game.hurt(self.stats["damage"], self.kind, (self.x, self.y))
                if game.state != "play":
                    return
        if self.timer == 0:
            self.pattern, self.timer = "recover", .65


class MiniSentinel(Sentinel):
    kind = "mini_sentinel"
    stats = ENEMIES[kind]
    first_attack = "charge"
    exposure_time = 4.0
    attack_range = 6.2
    burst_count = 1
    volley_damage = 6
    crash_tiles = ("2", "C", "H")
    can_call_reinforcements = False
