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
from overshoot.contracts import CONTRACT_BOARDS, CONTRACTS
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

    def test_old_badges_unlock_next_board_and_survive_reopening(self):
        self.game.contract_path.write_text(json.dumps(list(CONTRACT_BOARDS[0])), encoding="utf-8")
        game = self.reopen()
        self.assertEqual(game.active_contracts, CONTRACT_BOARDS[0])
        self.assertTrue(game.can_refresh_contracts)
        self.press(pygame.K_c)
        self.assertEqual(game.state, "contracts")
        game.render()

        with patch("overshoot.game.save_contracts", return_value=False):
            self.click_refresh()
        self.assertEqual(game.contract_board, 0)
        self.assertTrue(game.contract_notice)
        self.click_refresh()
        self.assertEqual(game.active_contracts, CONTRACT_BOARDS[1])
        self.assertFalse(game.contract_notice)
        self.press(pygame.K_r)
        self.assertEqual(game.contract_board, 1)
        self.assertEqual(load_contract_progress(game.contract_path), (1, set(CONTRACT_BOARDS[0])))

        game = self.reopen()
        self.assertEqual(game.active_contracts, CONTRACT_BOARDS[1])
        self.assertEqual(game.contract_badges, set(CONTRACT_BOARDS[0]))
        self.assertFalse(game.can_refresh_contracts)

    def test_second_board_tracks_secret_precision_and_cargo_time(self):
        save_contracts(self.game.contract_path, CONTRACT_BOARDS[0], board=1)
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
        self.assertEqual(game.active_contracts, CONTRACT_BOARDS[2])

    def test_final_board_tracks_boss_escape_and_equipped_weapon(self):
        badges = set(CONTRACT_BOARDS[0] + CONTRACT_BOARDS[1])
        save_contracts(self.game.contract_path, badges, board=2)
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
        self.assertEqual(game.contract_badges, set(CONTRACTS))
        self.assertFalse(game.can_refresh_contracts)
        game.back_to_menu()
        self.press(pygame.K_c)
        self.press(pygame.K_r)
        game.render()
        self.assertEqual(load_contract_progress(game.contract_path), (2, set(CONTRACTS)))


if __name__ == "__main__":
    unittest.main()
