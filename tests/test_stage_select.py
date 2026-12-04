"""Exercita a lista de fases e o isolamento das partidas avulsas."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.cargo import CargoLevel, SortingLevel, YardLevel
from overshoot.config import MAGNETIC, PISTOL
from overshoot.cooling import CoolingLevel
from overshoot.game import Game, MENU_STAGES, PAUSE_BACK_BUTTON, STAGE_ROWS
from overshoot.stages import ReactorLevel
from overshoot.world import Enemy, Level, ReturnLevel


class StageSelectTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.game = Game(headless=True, mute=True, seed=25,
                         score_path=Path(folder.name) / "incursion.json")
        self.addCleanup(self.game.close)

    def press(self, key):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        self.game.events()

    def click(self, rect):
        with patch.object(self.game, "virtual_mouse", return_value=rect.center):
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
            self.game.events()

    def test_return_stage_can_collect_and_fire_the_launcher_without_a_campaign(self):
        game = self.game
        self.press(pygame.K_f)
        self.press(pygame.K_6)
        level = game.level
        game.px, game.py = level.clue
        self.press(pygame.K_e)
        game.px, game.py = level.magnetic_case
        self.press(pygame.K_e)
        self.press(pygame.K_2)
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.active_weapon, MAGNETIC)
        game.update(.2)
        game.shoot()
        self.assertEqual(len(game.magnetic_charges), 1)
        game.render()
        game.cooldown = 0
        game.shoot()
        self.assertFalse(game.magnetic_charges)
        self.assertFalse(game.campaign_path.exists())

    def test_bench_charge_needs_two_clicks_and_cannot_damage_through_a_wall(self):
        game = self.game
        self.press(pygame.K_f)
        self.press(pygame.K_b)
        self.assertEqual((game.mode, game.active_weapon), ("bench", MAGNETIC))
        near, _, behind, _ = game.level.enemies
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
        game.events()
        game.update(.01)
        charge, = game.magnetic_charges
        self.assertIsNotNone(charge)
        game.update(.5)
        self.assertEqual(game.magnetic_charges, [charge])
        self.assertEqual(near.hp, near.max_hp)
        game.render()
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
        game.events()
        game.update(.01)
        self.assertFalse(game.magnetic_charges)
        self.assertLess(near.hp, near.max_hp)
        self.assertEqual(behind.hp, behind.max_hp)
        self.assertEqual((game.shots_fired, game.shots_hit), (1, 1))
        self.assertGreater(game.bench_damage, 0)
        self.press(pygame.K_2)
        self.press(pygame.K_e)
        self.press(pygame.K_r)
        self.assertEqual((game.active_weapon, game.weapon_mod(PISTOL)), (PISTOL, "ricochet"))
        self.assertEqual((game.bench_damage, game.shots_fired), (0, 0))
        self.press(pygame.K_i)
        game.render()
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_BACKSPACE)
        self.press(pygame.K_s)
        self.assertEqual(game.state, "stage_menu")
        self.assertFalse(game.campaign_path.exists())

    def test_double_charge_can_hit_two_groups_and_detonate_early(self):
        game = self.game
        self.press(pygame.K_f)
        self.press(pygame.K_b)
        self.press(pygame.K_v)
        self.assertEqual(game.weapon_mod(MAGNETIC), "double_charge")
        for x in (12.5, 16.5):
            game.px = x
            game.cooldown = 0
            with patch.object(game.level, "raycast") as raycast:
                raycast.return_value.distance = 2
                game.shoot()
        self.assertEqual(len(game.magnetic_charges), 2)
        self.press(pygame.K_v)
        self.assertEqual(game.weapon_mod(MAGNETIC), "double_charge")

        enemies = [Enemy("runner", x, y) for x, y in game.magnetic_charges]
        game.level.enemies = enemies
        game.cooldown = 0
        game.shoot()
        self.assertFalse(game.magnetic_charges)
        self.assertTrue(all(enemy.hp < enemy.max_hp for enemy in enemies))
        self.assertEqual((game.shots_fired, game.shots_hit), (2, 2))

        game.cooldown = 0
        with patch.object(game.level, "raycast") as raycast:
            raycast.return_value.distance = 2
            game.shoot()
        self.assertEqual(len(game.magnetic_charges), 1)
        game.cooldown = 0
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3))
        game.events()
        self.assertFalse(game.magnetic_charges)

    def test_all_stages_open_in_campaign_order_from_a_fresh_game(self):
        game = self.game
        self.press(pygame.K_f)
        self.assertEqual(game.state, "stage_menu")
        game.render()
        for index, level in enumerate((Level, ReactorLevel, CargoLevel, YardLevel, SortingLevel, ReturnLevel, CoolingLevel)):
            with self.subTest(level=level.name):
                self.press(pygame.K_1 + index)
                self.assertEqual((game.state, game.mode, game.stage), ("play", "stage", index))
                self.assertIsInstance(game.level, level)
                self.assertEqual((game.px, game.py, game.angle), level.spawn)
                self.press(pygame.K_ESCAPE)
                self.press(pygame.K_BACKSPACE)
                self.press(pygame.K_s)
                self.assertEqual(game.state, "stage_menu")
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "menu")
        self.assertFalse(game.campaign_path.exists())

    def test_mouse_and_arrow_selection_pause_and_retry(self):
        game = self.game
        self.click(MENU_STAGES)
        self.press(pygame.K_UP)
        self.press(pygame.K_RETURN)
        self.assertEqual((game.state, game.stage), ("play", 6))
        self.press(pygame.K_ESCAPE)
        self.click(PAUSE_BACK_BUTTON)
        self.assertEqual(game.state, "exit_confirm")
        self.press(pygame.K_s)
        self.assertEqual((game.state, game.selected_stage), ("stage_menu", 6))

        self.click(STAGE_ROWS[2])
        game.hurt(1000)
        self.press(pygame.K_r)
        self.assertEqual((game.state, game.mode, game.stage), ("play", "stage", 2))
        self.assertEqual(game.health, 100)
        game.hurt(1000)
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "stage_menu")

    def test_single_stages_neither_advance_nor_replace_campaign_checkpoint(self):
        game = self.game
        game.start()
        game.health = 67
        game.finish("win")
        checkpoint = game.checkpoint
        paths = (game.campaign_path, game.contract_path)
        saved = [path.read_bytes() for path in paths]
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_f)

        self.press(pygame.K_2)
        game.start_escape()
        game.finish("win")
        game.render()
        self.press(pygame.K_RETURN)
        self.assertEqual(game.state, "stage_menu")
        self.press(pygame.K_4)
        game.finish("win")
        self.press(pygame.K_RETURN)
        self.assertEqual(game.state, "stage_menu")
        self.assertEqual(game.checkpoint, checkpoint)
        self.assertEqual([path.read_bytes() for path in paths], saved)

        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_RETURN)
        self.assertEqual((game.state, game.mode, game.stage, game.health), ("play", "campaign", 1, 67))


if __name__ == "__main__":
    unittest.main()
