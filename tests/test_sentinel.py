"""Verifica os ataques e a progressão do encontro com a Sentinela."""

import math
import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.config import OVERLOAD_MAX, PULSE
from overshoot.game import Game


class SentinelTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(headless=True, mute=True, seed=13)
        self.addCleanup(self.game.close)
        self.game.start(stage=1)
        self.level = self.game.level
        self.sentinel = self.level.sentinel

    def open_arena(self):
        game = self.game
        self.level.enemies.clear()
        game.kills = self.level.total_enemies - 1
        self.level.set_power("lights", [])
        game.has_key = True
        game.px, game.py, game.angle = 24.5, 13.5, math.pi / 2
        game.interact()
        game.keys.add(pygame.K_w)
        for _ in range(55):
            game.update(1 / 60)
        game.keys.clear()

    def test_campaign_gate_requires_card_and_clear_room_before_entry(self):
        game, level = self.game, self.level
        game.px, game.py, game.angle = 24.5, 13.5, math.pi / 2
        game.interact()
        self.assertFalse(level.gate_open)
        level.set_power("lights", [])
        game.interact()
        self.assertFalse(level.gate_open)
        game.has_key = True
        game.interact()
        self.assertFalse(level.gate_open)
        self.open_arena()
        self.assertTrue(level.sentinel_started)
        self.assertEqual(level.enemies, [self.sentinel])
        for cell in level.gate:
            self.assertEqual(level.tile(*cell), "L")
        game.px, game.py = level.exit
        game.interact()
        self.assertEqual(game.state, "play")
        self.assertEqual(game.interaction()[0], "locked_exit")

    def test_volley_fires_three_bursts_before_charge(self):
        self.open_arena()
        game, sentinel = self.game, self.sentinel
        game.projectiles.clear()
        sentinel.pattern, sentinel.timer, sentinel.next_attack = "patrol", 0, "volley"
        game.px, game.py = 24.5, 16.5
        sentinel.x, sentinel.y = 24.5, 20.25
        sentinel.update(game, 1 / 60)
        self.assertEqual(sentinel.pattern, "aim_volley")
        for _ in range(120):
            sentinel.update(game, 1 / 60)
            if sentinel.pattern == "recover":
                break
        self.assertEqual(len(game.projectiles), 9)
        self.assertTrue(all(p.appearance == "plasma" for p in game.projectiles))
        self.assertEqual(sentinel.next_attack, "charge")

    def test_dash_dodges_and_pulse_damages_the_exposed_core(self):
        self.open_arena()
        game, sentinel = self.game, self.sentinel
        sentinel.x, sentinel.y = 22.5, 16.15
        game.px, game.py, game.angle = 22.5, 17.2, math.pi / 2
        sentinel.pattern, sentinel.timer, sentinel.next_attack = "patrol", 0, "charge"
        shielded_hp = sentinel.hp
        game.damage_enemy(sentinel, 84, PULSE, 0)
        self.assertLess(shielded_hp - sentinel.hp, 10)

        sentinel.update(game, 1 / 60)
        self.assertEqual(sentinel.pattern, "aim_charge")
        game.keys.add(pygame.K_a)
        game.dash()
        starting_health = game.health
        for _ in range(100):
            game.update(1 / 60)
            if game.dash_time == 0:
                game.keys.clear()
            if sentinel.exposed:
                break

        self.assertTrue(sentinel.exposed)
        self.assertEqual(game.health, starting_health)
        self.assertTrue(self.level.can_stand(sentinel.x, sentinel.y, sentinel.stats["radius"]))
        self.assertGreater(game.px, 23.4)
        game.angle = math.atan2(sentinel.y - game.py, sentinel.x - game.px)
        game.overload_charge = OVERLOAD_MAX
        exposed_hp = sentinel.hp
        game.overload()
        self.assertAlmostEqual(exposed_hp - sentinel.hp, 105)
        game.render()

    def test_reinforcements_arrive_once_and_reactor_unlocks(self):
        self.open_arena()
        game, level, sentinel = self.game, self.level, self.sentinel
        starting_total = level.total_enemies
        sentinel.hp = 165
        sentinel.pattern = "patrol"
        sentinel.timer = .9
        sentinel.update(game, 1 / 60)
        sentinel.update(game, 1 / 60)
        self.assertTrue(sentinel.reinforced)
        self.assertEqual(level.total_enemies, starting_total + 2)
        self.assertEqual([enemy.kind for enemy in level.enemies], ["sentinel", "runner", "runner"])

        sentinel.pattern = "exposed"
        game.damage_enemy(sentinel, 200, PULSE, 0)
        game.finish_shot(False)
        for cell in level.gate:
            self.assertEqual(level.tile(*cell), "0")
        game.px, game.py = level.exit
        game.interact()
        self.assertEqual(game.state, "play")
        game.px, game.py = level.shutdown_console
        game.interact()
        self.assertIsNotNone(game.escape_time)
        self.assertTrue(level.enemies)
        game.px, game.py = level.exit
        game.interact()
        self.assertEqual(game.state, "win")


if __name__ == "__main__":
    unittest.main()
