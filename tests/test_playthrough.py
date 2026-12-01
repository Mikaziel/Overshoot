"""Uma partida completa com um controlador de teste de mira perfeita.

Valida progressão e navegação; não mede a dificuldade para jogadores humanos.
"""

import math
import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.game import Game
from overshoot.world import Enemy


class PlaythroughTest(unittest.TestCase):
    def test_complete_incursion_using_movement_shooting_and_interaction(self):
        game = Game(headless=True, mute=True, seed=19)
        try:
            game.start()
            for _ in range(60 * 180):
                game.keys.clear()
                game.fire_held = False
                visible = [e for e in game.level.enemies
                           if game.level.line_of_sight(game.px, game.py, e.x, e.y)]
                enemy = min(visible, key=lambda e: math.hypot(e.x - game.px, e.y - game.py)) if visible else None
                if enemy and math.hypot(enemy.x - game.px, enemy.y - game.py) < 10:
                    distance = math.hypot(enemy.x - game.px, enemy.y - game.py)
                    game.angle = math.atan2(enemy.y - game.py, enemy.x - game.px)
                    game.switch_weapon(1 if distance < 3 and game.shells else 0)
                    game.fire_held = True
                    if distance < 1.6:
                        game.keys.add(pygame.K_s)
                else:
                    if not game.has_key:
                        key = next(p for p in game.level.pickups if p.kind == "key")
                        target = (key.x, key.y)
                    elif game.level.enemies:
                        enemy = min(game.level.enemies, key=lambda e: math.hypot(e.x - game.px, e.y - game.py))
                        target = (enemy.x, enemy.y)
                    elif not game.level.gate_open:
                        target = (24.5, 5.5)
                        if math.hypot(game.px - 24.5, game.py - 5.5) < .3:
                            game.angle = -math.pi / 2
                            game.interact()
                    else:
                        target = game.level.exit
                    field = game.level.flow_field(*target)
                    cursor = Enemy("runner", game.px, game.py)
                    point = game.level.waypoint(cursor, field, *target)
                    dx, dy = point[0] - game.px, point[1] - game.py
                    if math.hypot(dx, dy) > .04:
                        game.angle = math.atan2(dy, dx)
                        game.keys.add(pygame.K_w)
                game.update(1 / 60)
                if game.state != "play":
                    break
            self.assertEqual(game.state, "win")
            self.assertEqual(game.kills, 12)
            self.assertTrue(game.has_key)
            self.assertTrue(game.level.gate_open)
            self.assertGreater(game.shots_fired, 0)
            self.assertGreater(game.score, 0)
        finally:
            game.close()


if __name__ == "__main__":
    unittest.main()
