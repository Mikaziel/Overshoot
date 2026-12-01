"""Verifica o fluxo do Treino de Encontros e o isolamento do progresso."""

from pathlib import Path
import os
from tempfile import TemporaryDirectory
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.config import ESCAPE_SECONDS, OVERLOAD_MAX
from overshoot.game import Game
from overshoot.records import save_record
from overshoot.training import TrainingRecord, TrainingSetup, load_training_records


class TrainingTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.scores = Path(folder.name) / "incursion.json"
        self.game = Game(headless=True, mute=True, seed=18, score_path=self.scores)
        self.addCleanup(self.game.close)

    def press(self, key):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        self.game.events()

    def finish_sentinel(self, elapsed, prior_shots=0):
        game = self.game
        game.start_training()
        game.elapsed = elapsed
        game.shots_fired = prior_shots
        game.level.sentinel.pattern = "exposed"
        game.level.sentinel.hp = 2
        game.shoot()

    def test_keyboard_opens_evacuation_and_restarts_with_same_gear(self):
        game = self.game
        self.press(pygame.K_t)
        self.assertEqual(game.state, "training_menu")
        self.press(pygame.K_2)
        self.press(pygame.K_k)
        self.press(pygame.K_v)
        self.assertEqual(game.training_setup, TrainingSetup("evacuation", "charged", "onda"))
        game.render()
        self.press(pygame.K_RETURN)
        self.assertEqual((game.mode, game.state, game.health, game.shells), ("training", "play", 75, 10))
        self.assertEqual(game.overload_charge, OVERLOAD_MAX)
        self.assertEqual(game.overload_variant, "onda")
        self.assertEqual(game.escape_time, ESCAPE_SECONDS)
        self.assertTrue(game.level.pending_doors)
        game.update_escape(16)
        self.assertFalse(game.level.pending_doors)
        game.health, game.shells = 1, 0
        self.press(pygame.K_r)
        self.assertEqual((game.health, game.shells, game.escape_time), (75, 10, ESCAPE_SECONDS))
        self.assertTrue(game.level.pending_doors)
        self.assertIsNone(game.training_result)

    def test_sentinel_victory_counts_final_shot_and_saves_best(self):
        game = self.game
        self.finish_sentinel(12.375, prior_shots=3)
        key = game.training_setup.key
        self.assertEqual((game.state, game.training_result), ("win", TrainingRecord(12375, 25)))
        self.assertTrue(game.training_personal_best)
        game.render()

        self.finish_sentinel(13)
        self.assertFalse(game.training_personal_best)
        self.finish_sentinel(12.375)
        self.assertTrue(game.training_personal_best)
        self.assertEqual(load_training_records(game.training_path), {key: TrainingRecord(12375, 100)})

        game.training_setup = game.training_setup._replace(kit="charged")
        self.finish_sentinel(16)
        self.assertEqual(len(load_training_records(game.training_path)), 2)
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "training_menu")

    def test_evacuation_records_success_with_other_game_data_intact(self):
        game = self.game
        game.start()
        game.finish("win")
        save_record(self.scores, (7, 1200))
        paths = (game.campaign_path, game.contract_path, self.scores)
        before = [path.read_bytes() for path in paths]

        game.training_setup = TrainingSetup("evacuation", "light", "rebote")
        game.start_training()
        game.update_escape(5.25)
        game.px, game.py = game.level.exit
        game.update(0)
        self.assertEqual(game.state, "win")
        self.assertEqual(game.training_result, TrainingRecord(5250, 0))
        game.render()
        self.assertEqual([path.read_bytes() for path in paths], before)

        game.start_training()
        game.update_escape(ESCAPE_SECONDS)
        self.assertEqual(game.state, "dead")
        self.assertFalse(game.training_personal_best)
        self.assertEqual(load_training_records(game.training_path),
                         {game.training_setup.key: TrainingRecord(5250, 0)})
        self.assertEqual([path.read_bytes() for path in paths], before)


if __name__ == "__main__":
    unittest.main()
