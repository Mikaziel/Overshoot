"""Verifica a renovação do painel e os novos objetivos da campanha."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.config import PULSE, PULSE_RIFLE, SHOTGUN
from overshoot.contracts import CONTRACTS, LEGACY_CONTRACT_BOARDS, ContractProgress
from overshoot.game import CONTRACT_REFRESH, Game
from overshoot.records import load_contract_progress, save_contracts


class ContractBoardTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.score_path = Path(folder.name) / "incursion.json"
        self.game = Game(headless=True, mute=True, seed=22, score_path=self.score_path)
        self.addCleanup(lambda: self.game.close())

    def reopen(self):
        self.game.close()
        self.game = Game(headless=True, mute=True, seed=22, score_path=self.score_path)
        return self.game

    def press(self, key):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        self.game.events()

    def click_refresh(self):
        with patch.object(self.game, "virtual_mouse", return_value=CONTRACT_REFRESH.center):
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
            self.game.events()

    def write_legacy_progress(self, board, badges):
        data = {"board": board, "badges": sorted(badges)}
        self.game.contract_path.write_text(json.dumps(data), encoding="utf-8")

    def open_board(self, *contracts):
        save_contracts(self.game.contract_path, ContractProgress(active=contracts))
        return self.reopen()

    def test_old_badges_unlock_next_board_and_survive_reopening(self):
        original = LEGACY_CONTRACT_BOARDS[0]
        self.game.contract_path.write_text(json.dumps(original), encoding="utf-8")
        game = self.reopen()
        self.assertEqual(game.active_contracts, original)
        self.assertTrue(game.can_refresh_contracts)
        self.press(pygame.K_c)
        self.assertEqual(game.state, "contracts")
        game.render()

        with patch("overshoot.game.save_contracts", return_value=False):
            self.click_refresh()
        self.assertEqual(game.contract_progress.board, 0)
        self.assertTrue(game.contract_notice)
        self.click_refresh()
        self.assertTrue(set(game.active_contracts).isdisjoint(original))
        self.assertFalse(game.contract_notice)
        self.press(pygame.K_r)
        self.assertEqual(game.contract_progress.board, 1)
        self.assertFalse(game.contract_progress.completed)
        progress = game.contract_progress
        self.assertEqual(load_contract_progress(game.contract_path), progress)

        game = self.reopen()
        self.assertEqual(game.contract_progress, progress)
        self.assertEqual(game.contract_badges, set(original))
        self.assertFalse(game.can_refresh_contracts)

    def test_second_board_tracks_secret_precision_and_cargo_time(self):
        self.write_legacy_progress(1, LEGACY_CONTRACT_BOARDS[0])
        game = self.reopen()
        game.start()
        game.px, game.py, game.angle = 9.5, 20.5, 0
        game.interact()
        self.assertTrue(game.level.secret_open)
        self.assertEqual(game.score, 500 + CONTRACTS["secret"].points)
        game.shots_fired, game.shots_hit = 9, 9
        game.finish("win")
        self.assertNotIn("precision", game.contract_badges)
        game.start()
        game.shots_fired, game.shots_hit = 20, 13
        game.finish("win")
        self.assertIn("precision", game.contract_badges)

        game.start("stage", stage=2)
        game.finish("win")
        self.assertNotIn("cargo_speed", game.contract_badges)
        game.start(stage=2)
        game.elapsed = 75.1
        game.finish("win")
        self.assertNotIn("cargo_speed", game.contract_badges)
        game.start(stage=2)
        game.elapsed = 75
        game.finish("win")
        self.assertIn("cargo_speed", game.contract_badges)
        self.assertTrue(game.can_refresh_contracts)
        game.back_to_menu()
        self.press(pygame.K_c)
        self.press(pygame.K_r)
        self.assertEqual(game.contract_progress.board, 2)
        self.assertTrue(set(game.active_contracts).isdisjoint(LEGACY_CONTRACT_BOARDS[1]))

    def test_final_board_tracks_boss_escape_and_equipped_weapon(self):
        badges = set(LEGACY_CONTRACT_BOARDS[0] + LEGACY_CONTRACT_BOARDS[1])
        self.write_legacy_progress(2, badges)
        game = self.reopen()
        game.start(stage=1)
        game.level.set_power("lights", [])
        boss = game.level.sentinel
        boss.pattern = "exposed"
        game.damage_enemy(boss, boss.hp, PULSE, 0)
        game.finish_shot(False)
        self.assertIn("exposed_core", game.contract_badges)

        game.escape_time, game.health = 7, 79
        game.finish("win")
        self.assertNotIn("escape_health", game.contract_badges)
        game.start(stage=1)
        game.escape_time, game.health = 7, 80
        game.finish("win")
        self.assertIn("escape_health", game.contract_badges)

        game.start(stage=3)
        game.sentinel_reward, game.reward_claimed = PULSE_RIFLE, True
        game.finish("win")
        self.assertNotIn("sentinel_arsenal", game.contract_badges)
        game.start(stage=3)
        game.sentinel_reward, game.reward_claimed = PULSE_RIFLE, True
        game.weapon_slots = [PULSE_RIFLE, SHOTGUN]
        game.finish("win")
        self.assertEqual(game.contract_badges, badges | set(LEGACY_CONTRACT_BOARDS[2]))
        self.assertTrue(game.can_refresh_contracts)
        game.back_to_menu()
        self.press(pygame.K_c)
        self.press(pygame.K_r)
        game.render()
        self.assertEqual(game.contract_progress.board, 3)
        self.assertFalse(game.contract_progress.completed)

    def test_completed_legacy_final_board_unlocks_unlimited_renewals(self):
        original = {key for board in LEGACY_CONTRACT_BOARDS for key in board}
        self.write_legacy_progress(2, original)
        game = self.reopen()
        self.assertTrue(game.can_refresh_contracts)
        for board in range(3, 11):
            previous = set(game.active_contracts)
            game.back_to_menu()
            self.press(pygame.K_c)
            self.click_refresh()
            active = set(game.active_contracts)
            self.assertEqual(len(active), 3)
            self.assertTrue(active.issubset(CONTRACTS))
            self.assertTrue(active.isdisjoint(previous))
            self.assertEqual(game.contract_progress.board, board)
            self.assertFalse(game.contract_progress.completed)
            game.start()
            for key in game.active_contracts:
                self.assertFalse(game.can_refresh_contracts)
                game.award_contract(key)
            self.assertTrue(game.can_refresh_contracts)
            self.assertEqual(load_contract_progress(game.contract_path), game.contract_progress)

    def test_repeated_contract_is_pending_separately_from_checkpoint_score(self):
        game = self.game
        game.start()
        game.award_contract("triple")
        game.save_checkpoint("sublevel")
        pending = ContractProgress(9, ("triple", "yard_speed", "sector_mod"), badges=game.contract_badges)
        save_contracts(game.contract_path, pending)
        game = self.reopen()
        self.assertEqual(game.contract_progress, pending)
        self.assertIn("triple", game.contract_badges)
        self.assertNotIn("triple", game.contract_progress.completed)
        game.resume_checkpoint()
        score = game.score
        self.assertIn("triple", game.completed_contracts)
        game.award_contract("triple")
        self.assertEqual(game.score, score)
        self.assertEqual(game.contract_progress.completed, {"triple"})
        self.assertEqual(self.reopen().contract_progress.completed, {"triple"})

    def test_new_sector_contracts_use_the_campaign_finish_and_mod_choice(self):
        game = self.open_board("sector_speed", "sector_health", "sector_mod")
        game.start("stage")
        game.open_choice("mod")
        game.choose(0)
        game.finish("win")
        self.assertFalse(game.contract_progress.completed)
        game.start()
        game.elapsed, game.health = 120.1, 84
        game.finish("win")
        self.assertFalse(game.contract_progress.completed)
        game.start()
        game.open_choice("mod")
        game.choose(0)
        self.assertEqual(game.contract_progress.completed, {"sector_mod"})
        game.elapsed, game.health = 120, 85
        game.finish("win")
        self.assertTrue(game.can_refresh_contracts)

    def test_new_sublevel_contracts_use_boss_circuit_chest_and_evacuation(self):
        game = self.open_board("sentinel_lift", "sentinel_chest", "escape_hunt")
        game.start(stage=1)
        game.level.set_power("lift", [])
        boss = game.level.sentinel
        game.level.enemies = [boss]
        boss.pattern = "exposed"
        game.damage_enemy(boss, boss.hp, PULSE, 0)
        game.finish_shot(False)
        self.assertEqual(game.contract_progress.completed, {"sentinel_lift"})
        game.px, game.py = game.level.reward_chest
        game.interact()
        self.assertTrue(game.reward_claimed)
        game.close_inventory()
        game.start_escape()
        self.assertEqual(game.escape_kills, 0)
        first, second = game.level.enemies[:2]
        game.damage_enemy(first, first.hp, PULSE, 0)
        game.award_stage_contracts()
        self.assertNotIn("escape_hunt", game.contract_progress.completed)
        game.damage_enemy(second, second.hp, PULSE, 0)
        game.finish("win")
        self.assertTrue(game.can_refresh_contracts)

    def test_new_rail_contracts_use_medkits_time_and_accuracy(self):
        game = self.open_board("cargo_no_medkits", "yard_speed", "yard_precision")
        game.start(stage=2)
        game.medkits_used = 1
        game.finish("win")
        self.assertFalse(game.contract_progress.completed)
        game.start(stage=2)
        game.finish("win")
        self.assertEqual(game.contract_progress.completed, {"cargo_no_medkits"})
        game.start(stage=3)
        game.elapsed = 150.1
        game.shots_fired, game.shots_hit = 20, 12
        game.finish("win")
        self.assertEqual(game.contract_progress.completed, {"cargo_no_medkits"})
        game.start(stage=3)
        game.elapsed = 150
        game.shots_fired, game.shots_hit = 20, 13
        game.finish("win")
        self.assertTrue(game.can_refresh_contracts)


if __name__ == "__main__":
    unittest.main()
