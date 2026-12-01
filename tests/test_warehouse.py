"""Verifica a seleção de arena, os corredores e os recordes por mapa."""

import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.config import (DASH_RECHARGE, FAST_DASH_RECHARGE, OVERLOAD_PER_HIT,
                              UPGRADED_OVERLOAD_PER_HIT)
from overshoot.game import Game, MENU_ARENA
from overshoot.records import load_record, save_record
from overshoot.stages import ArenaLevel, WarehouseArena, wave_roster


class WarehouseTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.scores = Path(folder.name) / "incursion.json"
        self.warehouse_scores = Path(folder.name) / "incursion-warehouse.json"
        save_record(self.scores, (6, 4600))
        self.game = Game(headless=True, mute=True, seed=19, score_path=self.scores)
        self.addCleanup(lambda: self.game.close())

    def press(self, key):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        self.game.events()

    def click(self, point):
        with patch.object(self.game, "virtual_mouse", return_value=point):
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
            self.game.events()

    def test_selector_can_open_and_restart_either_arena(self):
        game = self.game
        self.press(pygame.K_i)
        self.assertEqual((game.state, game.choice), ("choice", "arena_map"))
        game.render()
        self.press(pygame.K_2)
        self.assertIsInstance(game.level, WarehouseArena)
        self.assertEqual((game.state, game.wave), ("play", 1))
        game.render()

        game.finish("dead")
        self.press(pygame.K_r)
        self.assertIsInstance(game.level, WarehouseArena)
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_BACKSPACE)
        self.assertEqual((game.state, game.choice), ("choice", "arena_map"))
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "menu")
        self.click(MENU_ARENA.center)
        self.click(game.choice_rect(0).center)
        self.assertIs(type(game.level), ArenaLevel)

    def test_warehouse_record_is_saved_without_changing_arena_07(self):
        game = self.game
        game.start("arena", arena=1)
        self.assertEqual(game.best_run, (0, 0))
        game.waves_cleared, game.score = 2, 990
        game.finish("dead")
        self.assertEqual(load_record(self.warehouse_scores), (2, 990))
        self.assertEqual(load_record(self.scores), (6, 4600))

        game.close()
        self.game = game = Game(headless=True, mute=True, score_path=self.scores)
        game.start("arena", arena=1)
        self.assertEqual(game.best_run, (2, 990))
        game.start("arena")
        self.assertEqual(game.best_run, (6, 4600))

    def test_warehouse_entrances_are_reachable_and_can_host_every_wave(self):
        level = WarehouseArena()
        floor = {(x, y) for y in range(level.height) for x in range(level.width)
                 if level.tile(x, y) == "0"}
        self.assertEqual(floor, set(level.flow_field(*level.spawn[:2])))
        for point in level.spawn_points:
            self.assertTrue(level.can_stand(*point, .29))
            for wave in (1, 5, 6, 12):
                level.enemies.clear()
                level.spawn_wave(wave, *point)
                self.assertEqual(len(level.enemies), len(wave_roster(wave)))
                for enemy in level.enemies:
                    self.assertGreaterEqual(math.dist(point, (enemy.x, enemy.y)), 2)

    def test_special_waves_apply_in_both_arenas_and_lighting_resets(self):
        game = self.game
        for index in (0, 1):
            with self.subTest(arena=index):
                game.start("arena", arena=index)
                for wave in range(1, 5):
                    game.level.enemies.clear()
                    game.update(0)
                    self.assertEqual(game.choice, "reward")
                    game.render()
                    game.choose(0)
                    self.assertEqual(game.emergency_lighting, wave == 2)
                    if wave == 3:
                        west, east = game.level.enemies[:2]
                        self.assertEqual((west.kind, east.kind), ("flanker", "flanker"))
                        self.assertLess(west.x, game.level.spawn[0])
                        self.assertGreater(east.x, game.level.spawn[0])

    def test_dash_and_capacitor_apply_for_one_run(self):
        game = self.game
        game.start("arena", arena=1)
        game.level.enemies.clear()
        game.update(0)
        game.choose(2)
        self.assertEqual(game.choice, "upgrade")
        game.render()
        self.press(pygame.K_ESCAPE)
        self.assertEqual((game.choice, game.wave), ("reward", 1))
        game.choose(2)
        game.choose(game.available_arena_upgrades().index("dash"))
        game.dash()
        self.assertEqual(game.dash_cooldown, FAST_DASH_RECHARGE)
        self.assertNotIn("dash", game.available_arena_upgrades())

        game.level.enemies.clear()
        game.update(0)
        game.choose(2)
        game.choose(game.available_arena_upgrades().index("capacitor"))
        game.finish_shot(True, charge=True)
        self.assertEqual(game.overload_charge, UPGRADED_OVERLOAD_PER_HIT)
        self.assertNotIn("capacitor", game.available_arena_upgrades())

        game.start("arena")
        self.assertEqual((game.dash_recharge, game.overload_per_hit),
                         (DASH_RECHARGE, OVERLOAD_PER_HIT))


if __name__ == "__main__":
    unittest.main()
