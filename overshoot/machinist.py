"""Ataques e janela de vulnerabilidade do Maquinista."""

import math

from .config import ENEMIES, PULSE
from .world import Enemy, Projectile


class Machinist(Enemy):
    def __init__(self, x, y):
        super().__init__("machinist", x, y, alert=True)
        self.pattern = "patrol"
        self.timer = 1.0
        self.aim = (x, y)

    @property
    def exposed(self):
        return self.pattern == "exposed"

    def update(self, game, dt):
        self.timer = max(0, self.timer - dt)
        if self.timer > 0:
            return
        if self.pattern == "aim_volley":
            dx, dy = self.aim[0] - self.x, self.aim[1] - self.y
            distance = math.hypot(dx, dy)
            if distance > .01:
                game.projectiles.append(Projectile(self.x, self.y, dx / distance * 5.1,
                                                   dy / distance * 5.1, ENEMIES[self.kind]["damage"],
                                                   appearance="machinist", owner=self))
                game.sound_at("pulse", .45, self.x, self.y)
            self.pattern, self.timer = "patrol", 2.35
        elif self.exposed:
            self.pattern, self.timer = "patrol", .65
        elif game.level.line_of_sight(self.x, self.y, game.px, game.py):
            self.aim = game.px, game.py
            self.pattern, self.timer = "aim_volley", 1.0
            game.sound_at("sentinel_aim", .5, self.x, self.y)

    def receive_pulse(self, game, x, y):
        if self.hp <= 0 or self.exposed:
            return False
        if not any(math.hypot(x - rx, y - ry) < .64 for rx, ry in game.level.receivers):
            return False
        self.pattern, self.timer = "exposed", 4.1
        game.spark(x, y, PULSE, 18)
        game.audio.play("sentinel_crash", .55)
        game.notify("NÚCLEO EXPOSTO! Ataque agora.", 2.5)
        return True
