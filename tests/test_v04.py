"""Verificações da evacuação, das variantes e da continuação da Incursão."""

import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.config import ESCAPE_SECONDS, OVERLOAD_MAX, PULSE
from overshoot.contracts import CONTRACTS
from overshoot.game import ARENA_SUPPLIES, Game
from overshoot.records import load_contracts, load_record
from overshoot.stages import WAVE_SIZES
from overshoot.world import Enemy, Pickup


class V04Tests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.scores = Path(folder.name) / "incursion.json"
        self.game = Game(headless=True, mute=True, seed=17, score_path=self.scores)
        self.addCleanup(self.game.close)

    def clear_wave(self):
        game = self.game
        for enemy in game.level.enemies:
            if enemy.kind == "mini_sentinel":
                enemy.pattern = "exposed"
            game.damage_enemy(enemy, enemy.hp, PULSE, 0)
        game.finish_shot(False)
        if game.terminal_defense is not None:
            game.elapsed = game.terminal_defense.until
        if game.cell_escort is not None:
            game.cell_escort.progress = len(game.cell_escort.route) - 1
        game.update(1 / 60)

    def take_supply(self):
        game = self.game
        game.choose(next(index for index, key in enumerate(game.reward_offers)
                         if key in ARENA_SUPPLIES))

    def prepare_escape(self, route):
        game = self.game
        game.start(stage=1)
        game.level.set_power(route, [])
        game.level.enemies.clear()
        game.level.open_gate()
        game.level.sentinel_started = True
        game.level.sentinel.hp = 0
        game.has_key = True
        game.kills = game.level.total_enemies
        game.px, game.py = game.level.shutdown_console
        game.interact()

    def test_escape_doors_close_without_trapping_player_or_cutting_primary_route(self):
        game = self.game
        for route in ("lights", "lift"):
            with self.subTest(route=route):
                self.prepare_escape(route)
                level = game.level
                exit_cell = tuple(map(math.floor, level.exit))
                entry = level.shutdown_console
                direct = level.flow_field(*entry)[exit_cell]
                self.assertTrue(level.pending_doors)
                self.assertTrue(level.enemies)
                _, shortcut = level.escape_doors[0]
                x, y = shortcut
                game.px, game.py = x + .5, y + .5
                game.update_escape(16)
                self.assertEqual(level.tile(x, y), "0")
                game.px, game.py = entry
                game.update_escape(.05)
                self.assertEqual(level.tile(x, y), "X")
                self.assertGreater(level.flow_field(*entry)[exit_cell], direct)
                self.assertFalse(level.pending_doors)
                game.render()

    def test_countdown_pauses_and_expiration_prevents_extraction(self):
        game = self.game
        self.prepare_escape("lights")
        game.pause()
        game.update(1)
        self.assertEqual(game.escape_time, ESCAPE_SECONDS)
        game.pause()
        game.escape_time = .01
        game.update(.02)
        self.assertEqual(game.state, "dead")
        self.assertNotIn("escape", game.contract_badges)
        game.render()

    def test_fast_extraction_records_contract_even_with_enemies_alive(self):
        game = self.game
        self.prepare_escape("lift")
        self.assertTrue(game.level.enemies)
        game.px, game.py = game.level.exit
        game.update(1 / 60)
        self.assertEqual(game.state, "win")
        self.assertIn("escape", game.completed_contracts)
        self.assertIn("escape", load_contracts(game.contract_path))

    def test_loadout_selects_wave_and_respects_walls(self):
        game = self.game
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_v))
        game.events()
        self.assertEqual((game.state, game.choice), ("choice", "loadout"))
        game.render()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2))
        game.events()
        game.confirm_menu()
        self.assertEqual(game.overload_variant, "onda")

        game.px, game.py, game.angle = 7.5, 18.5, 0
        behind = Enemy("brute", 6.0, 18.5)
        covered = Enemy("runner", 11.0, 18.5)
        game.level.enemies = [behind, covered]
        game.overload_charge = OVERLOAD_MAX
        game.overload()
        self.assertLess(behind.hp, 190)
        self.assertLess(behind.x, 5.5)
        self.assertEqual(covered.hp, 48)
        self.assertEqual(game.shots_hit, 1)
        game.render()

    def test_rebote_bends_at_metal_to_hit_one_target(self):
        game = self.game
        game.loadout = "rebote"
        game.start()
        game.px, game.py, game.angle = 5.5, 19.5, math.atan2(1, 2)
        game.level.grid[20][7] = "2"
        target = Enemy("runner", 6.5, 20.49)
        other = Enemy("runner", 4.5, 21.49)
        game.level.enemies = [target, other]
        game.overload_charge = OVERLOAD_MAX
        game.overload()
        self.assertEqual(game.level.enemies, [other])
        self.assertEqual(game.kills, 1)

    def test_triple_contract_awards_once_per_campaign(self):
        game = self.game
        game.start()
        game.px, game.py, game.angle = 3.5, 20.5, 0
        for repetition in range(2):
            game.level.enemies = [Enemy("runner", x, game.py) for x in (4.5, 5.5, 7.5)]
            game.overload_charge, game.overheat = OVERLOAD_MAX, 0
            game.overload()
            expected = (repetition + 1) * 300 + CONTRACTS["triple"].points
            self.assertEqual(game.score, expected)
        self.assertEqual(load_contracts(game.contract_path), {"triple"})
        game.back_to_menu()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_c))
        game.events()
        self.assertEqual(game.state, "contracts")
        game.render()

    def test_medkit_use_prevents_no_medkits_contract(self):
        game = self.game
        game.start()
        game.health = 70
        game.level.pickups = [Pickup("health", game.px, game.py)]
        game.collect_pickups()
        game.finish("win")
        self.assertNotIn("no_medkits", game.completed_contracts)
        game.start()
        game.finish("win")
        self.assertIn("no_medkits", game.completed_contracts)

    def test_extra_wave_continues_with_reward_and_saves_higher_record(self):
        game = self.game
        game.start("arena")
        for _ in range(1, len(WAVE_SIZES)):
            self.clear_wave()
            self.take_supply()
        self.clear_wave()
        self.assertEqual((game.state, game.choice), ("choice", "endless"))
        game.render()
        initial_total = game.level.total_enemies
        game.choose(1)
        self.assertEqual(game.choice, "reward")
        self.take_supply()
        self.assertEqual(game.wave, len(WAVE_SIZES) + 1)
        self.assertGreater(len(game.level.enemies), WAVE_SIZES[-1])
        self.assertEqual(game.level.total_enemies, initial_total + len(game.level.enemies))
        for wave in range(6, 15):
            self.assertEqual(game.wave, wave)
            self.clear_wave()
            if wave == 10:
                self.assertEqual(game.choice, "endless")
                game.choose(1)
            self.assertEqual(game.choice, "reward")
            self.take_supply()
        self.assertEqual(game.wave, 15)
        self.clear_wave()
        self.assertEqual(game.choice, "endless")
        game.choose(0)
        self.assertEqual(game.state, "win")
        self.assertEqual(load_record(self.scores), (15, game.score))


if __name__ == "__main__":
    unittest.main()
