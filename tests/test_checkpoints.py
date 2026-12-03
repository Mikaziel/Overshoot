"""Exercita o salvamento em disco nos marcos da campanha."""

import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.checkpoints import load_checkpoint
from overshoot.config import ESCAPE_SECONDS, PULSE
from overshoot.game import Game
from overshoot.world import Enemy


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.scores = Path(folder.name) / "incursion.json"
        self.game = Game(headless=True, mute=True, seed=23, score_path=self.scores)
        self.addCleanup(lambda: self.game.close())

    def reopen(self):
        self.game.close()
        self.game = Game(headless=True, mute=True, seed=23, score_path=self.scores)
        return self.game

    def enter_arena(self):
        game = self.game
        game.start(stage=1)
        game.level.set_power("lift", [])
        game.level.enemies.clear()
        game.kills = game.level.total_enemies - 1
        game.has_key = True
        game.level.open_gate()
        game.px, game.py, game.angle = game.level.arena_entry
        game.health, game.shells, game.weapon = 61, 17, 1
        game.overload_variant, game.mod = "onda", "impact"
        game.level.pickups[1].taken = True
        game.discovered.add((2, 5))
        game.update(1 / 60)
        return game

    def test_sublevel_checkpoint_loads_from_menu_after_game_reopens(self):
        game = self.game
        game.start()
        game.health, game.shells, game.weapon = 32, 3, 1
        game.overload_variant, game.mod = "rebote", "ricochet"
        game.overload_charge = 64
        game.finish("win")
        expected = game.checkpoint
        self.assertEqual(expected.point, "sublevel")
        self.assertEqual(load_checkpoint(game.campaign_path), expected)

        legacy = json.loads(game.campaign_path.read_text(encoding="utf-8"))
        del legacy["magnetic_claimed"]
        game.campaign_path.write_text(json.dumps(legacy), encoding="utf-8")
        game = self.reopen()
        self.assertEqual(game.checkpoint, expected)
        game.render()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        game.events()
        self.assertEqual((game.state, game.stage), ("play", 1))
        self.assertEqual((game.health, game.shells, game.weapon), (45, 8, 1))
        self.assertEqual((game.overload_variant, game.mod, game.overload_charge), ("rebote", "ricochet", 64))
        self.assertIn("no_medkits", game.completed_contracts)
        self.assertEqual(game.score, expected.score)
        self.assertEqual(game.kills, 0)

    def test_arena_retry_restores_inventory_power_map_and_boss(self):
        game = self.enter_arena()
        before = game.checkpoint
        self.assertEqual(before.point, "sentinel")
        self.assertEqual(load_checkpoint(game.campaign_path), before)

        game.shells, game.overload_charge = 1, 100
        game.health = 10
        game.level.sentinel.hp = 2
        game.hurt(50)
        game.render()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
        game.events()
        self.assertEqual((game.state, game.health, game.shells), ("play", 61, 17))
        self.assertEqual(game.level.power, "lift")
        self.assertEqual(game.level.sentinel.hp, game.level.sentinel.stats["hp"])
        self.assertTrue(all(game.level.tile(*cell) == "L" for cell in game.level.gate))
        self.assertEqual(game.level.enemies, [game.level.sentinel])
        self.assertNotIn((3.5, 14.5), [(item.x, item.y) for item in game.level.pickups])
        self.assertIn((2, 5), game.discovered)

    def test_evacuation_checkpoint_reopens_with_clock_reset_and_boss_defeated(self):
        game = self.enter_arena()
        sentinel = game.level.sentinel
        game.level.enemies.append(Enemy("runner", 22.5, 16.5, hp=27))
        game.level.total_enemies += 1
        sentinel.pattern = "exposed"
        game.damage_enemy(sentinel, 1000, PULSE, 0)
        game.finish_shot(False)
        self.assertEqual(game.checkpoint.point, "evacuation")
        self.assertEqual(load_checkpoint(game.campaign_path), game.checkpoint)

        game.px, game.py = game.level.shutdown_console
        game.angle = math.pi / 2
        game.health = 58
        game.interact()
        self.assertEqual(game.escape_time, ESCAPE_SECONDS)
        game.update_escape(16.0)
        self.assertFalse(game.level.pending_doors)
        game.hurt(1000)
        self.assertEqual(game.state, "dead")

        game = self.reopen()
        game.confirm_menu()
        self.assertEqual(game.health, 58)
        self.assertEqual((game.px, game.py), game.level.shutdown_console)
        self.assertIsNone(game.escape_time)
        self.assertEqual(game.level.sentinel.hp, 0)
        self.assertEqual([enemy.hp for enemy in game.level.enemies], [27])
        game.interact()
        self.assertEqual(game.escape_time, ESCAPE_SECONDS)
        self.assertTrue(game.level.pending_doors)
        game.px, game.py = game.level.exit
        game.update(1 / 60)
        self.assertEqual(game.state, "win")
        self.assertEqual(load_checkpoint(game.campaign_path).point, "cargo")
        self.assertIn("escape", game.contract_badges)

    def test_arena_and_cancelled_reset_preserve_save(self):
        game = self.game
        game.start()
        game.finish("win")
        expected = game.checkpoint
        game.back_to_menu()
        game.start("arena")
        game.finish("dead")
        game.back_to_menu()
        self.assertEqual(load_checkpoint(game.campaign_path), expected)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_n))
        game.events()
        self.assertEqual((game.state, game.choice), ("choice", "new_campaign"))
        game.render()
        game.choose(0)
        self.assertEqual(game.state, "menu")
        self.assertEqual(game.checkpoint, expected)
        game.select_new_campaign()
        game.choose(1)
        self.assertEqual((game.state, game.stage), ("play", 0))
        self.assertIsNone(load_checkpoint(game.campaign_path))
        self.assertIn("no_medkits", game.contract_badges)

    def test_corrupt_or_incompatible_save_leaves_campaign_playable(self):
        for data in ('{"version":', '{"version":2}', '{"version":1,"point":"unknown"}'):
            with self.subTest(data=data):
                self.game.campaign_path.write_text(data, encoding="utf-8")
                game = self.reopen()
                self.assertIsNone(game.checkpoint)
                game.confirm_menu()
                self.assertEqual((game.state, game.stage), ("play", 0))


if __name__ == "__main__":
    unittest.main()
