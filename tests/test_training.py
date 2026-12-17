"""Verifica os encontros do Treino e seu isolamento da campanha."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.config import CYAN, ENEMIES, MAGNETIC, PISTOL
from overshoot.game import Game, MENU_TRAINING, TRAINING_RANDOM, TRAINING_ROWS, TRAINING_START
from overshoot.training import TRAINING_GROUP_LIMIT, TRAINING_SPECIAL, TRAINING_TARGETS


class TrainingTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.game = Game(headless=True, mute=True, seed=12, score_path=Path(folder.name) / "incursion.json")
        self.addCleanup(self.game.close)

    def press(self, key):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        self.game.events()

    def click(self, rect):
        with patch.object(self.game, "virtual_mouse", return_value=rect.center):
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
            self.game.events()

    def test_duo_lab_observes_both_sides_then_deploys_and_restarts(self):
        game = self.game
        self.press(pygame.K_t)
        self.press(pygame.K_l)
        self.assertTrue(game.lab_observing)
        brute, spitter = game.level.enemies
        self.assertIs(brute.rival, spitter)
        for _ in range(130):
            game.update(.04)
        self.assertLess(brute.hp + spitter.hp, brute.max_hp + spitter.max_hp)
        self.assertEqual((game.health, game.shots_fired), (100, 0))
        self.press(pygame.K_g)
        self.assertTrue(all(e.rival is None for e in game.level.enemies))
        self.press(pygame.K_1)
        self.assertEqual(game.lab_pair, ["spitter", "spitter"])
        game.render()
        self.press(pygame.K_e)
        self.assertFalse(game.lab_observing)
        self.press(pygame.K_r)
        self.assertTrue(game.lab_observing)
        self.press(pygame.K_f)
        self.assertEqual(game.state, "training_menu")

    def test_main_menu_can_select_and_run_every_creature(self):
        game = self.game
        self.assertEqual(set(TRAINING_TARGETS[1:]), set(ENEMIES))
        self.click(MENU_TRAINING)
        self.assertEqual(game.state, "training_menu")
        game.render()
        for index, target in enumerate(TRAINING_TARGETS):
            with self.subTest(target=target):
                self.click(TRAINING_ROWS[index])
                self.click(TRAINING_START)
                self.assertEqual((game.mode, game.state, game.bench_target), ("bench", "play", target))
                if target is not None:
                    self.assertIn(target, {enemy.kind for enemy in game.level.enemies})
                self.assertTrue(game.level.can_stand(game.px, game.py, .2))
                for _ in range(90):
                    game.update(1 / 60)
                game.render()
                self.press(pygame.K_f)
                self.assertEqual(game.state, "training_menu")

    def test_cancel_and_retry_keep_the_pick_and_equipment(self):
        game = self.game
        self.press(pygame.K_t)
        self.press(pygame.K_RETURN)
        self.press(pygame.K_2)
        self.press(pygame.K_v)
        self.assertEqual(game.weapon_mod(PISTOL), "ricochet")
        level = game.level
        self.press(pygame.K_f)
        self.press(pygame.K_RIGHT)
        self.press(pygame.K_ESCAPE)
        self.assertIs(game.level, level)
        self.press(pygame.K_f)
        self.press(pygame.K_RIGHT)
        self.press(pygame.K_RETURN)
        self.assertEqual(game.bench_target, "runner")
        self.assertEqual(game.weapon_slots, [MAGNETIC, PISTOL])
        self.assertEqual(game.weapon_mod(PISTOL), "ricochet")
        game.hurt(1000)
        self.press(pygame.K_r)
        self.assertEqual((game.state, game.bench_target, game.health), ("play", "runner", 100))
        self.assertEqual(game.weapon_mod(PISTOL), "ricochet")

    def test_random_group_can_be_previewed_edited_and_started(self):
        game = self.game
        self.click(MENU_TRAINING)
        self.click(TRAINING_RANDOM)
        self.assertIsNotNone(game.training_group)
        sizes = set()
        for _ in range(60):
            self.press(pygame.K_r)
            group = game.training_group
            sizes.add(len(group))
            self.assertEqual(game.state, "training_menu")
            self.assertTrue(set(group) <= ENEMIES.keys())
            self.assertEqual(len(group), len(set(group)))
            self.assertLessEqual(sum(kind in TRAINING_SPECIAL for kind in group), 1)
        self.assertEqual(sizes, set(range(2, TRAINING_GROUP_LIMIT + 1)))
        first = group[0]
        self.press(pygame.K_SPACE)
        self.assertNotIn(first, group)
        self.press(pygame.K_SPACE)
        game.render()
        self.press(pygame.K_RETURN)
        self.assertEqual(game.bench_target, tuple(group))
        self.assertCountEqual([enemy.kind for enemy in game.level.enemies], group)

    def test_group_selection_retry_and_completion(self):
        game = self.game
        self.click(MENU_TRAINING)
        self.press(pygame.K_g)
        self.click(TRAINING_ROWS[TRAINING_TARGETS.index("spitter")])
        self.press(pygame.K_RETURN)
        self.assertEqual(game.state, "training_menu")
        self.click(TRAINING_ROWS[TRAINING_TARGETS.index("shield")])
        game.render()
        self.press(pygame.K_RETURN)
        self.assertEqual(game.bench_target, ("spitter", "shield"))
        self.assertEqual([enemy.kind for enemy in game.level.enemies], ["spitter", "shield"])
        for enemy in game.level.enemies:
            self.assertIn((int(enemy.x), int(enemy.y)), game.flow)
        game.render()
        self.press(pygame.K_f)
        self.assertEqual(game.training_group, ["spitter", "shield"])
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_r)
        self.assertEqual(len(game.level.enemies), 2)
        shield = game.level.enemies[1]
        game.px, game.py = shield.x - 1, shield.y
        for enemy in game.level.enemies[:]:
            game.damage_enemy(enemy, enemy.hp, CYAN, 0)
            game.finish_shot(False)
        self.assertEqual(game.state, "win")
        self.assertFalse(game.campaign_path.exists())

    def test_results_compare_finished_attempts_against_the_same_creatures(self):
        game = self.game
        group = ("runner", "spitter")
        game.start("bench", bench_target=group)
        game.elapsed, game.shots_hit, game.shots_fired = 61.25, 3, 4
        game.hurt(1000)
        with patch.object(game.art, "text", wraps=game.art.text) as draw:
            game.render()
        labels = [call.args[1] for call in draw.call_args_list]
        self.assertIn("ATUAL · DERROTA   01:01,25   75% DE PRECISÃO", labels)
        self.assertIn("PRIMEIRA TENTATIVA NESTE ENCONTRO", labels)

        self.press(pygame.K_r)
        self.assertIsNone(game.training_comparison)
        game.elapsed = 90
        self.press(pygame.K_r)
        game.start("bench", bench_target="runner")
        game.hurt(1000)
        self.assertIsNone(game.training_comparison[1])

        game.start("bench", bench_target=tuple(reversed(group)))
        game.elapsed = 9.5
        game.level.enemies.clear()
        game.finish_shot(False)
        with patch.object(game.art, "text", wraps=game.art.text) as draw:
            game.render()
        labels = [call.args[1] for call in draw.call_args_list]
        self.assertIn("ATUAL · VITÓRIA   00:09,50   0% DE PRECISÃO", labels)
        self.assertIn("ANTERIOR · DERROTA   01:01,25   75% DE PRECISÃO", labels)
        game.finish_shot(False)
        self.press(pygame.K_r)
        game.hurt(1000)
        previous = game.training_comparison[1]
        self.assertEqual((previous.outcome, previous.centiseconds, previous.accuracy), ("win", 950, 0))

    def test_scrapper_exposes_its_back_and_pauses_to_replace_the_plate(self):
        game = self.game
        game.start("bench", bench_target="scrapper")
        enemy, = game.level.enemies
        game.px, game.py = enemy.x + 1.2, enemy.y
        enemy.shield_angle = 0
        start = enemy.x, enemy.y
        game.update_enemies(.2)
        self.assertEqual((enemy.x, enemy.y), start)
        self.assertEqual(game.damage_enemy(enemy, 20, CYAN, 0), 25)
        game.update_enemies(1.16)
        self.assertFalse(enemy.lifting_plate)
        self.assertEqual(game.damage_enemy(enemy, 20, CYAN, 0), 0)
        game.px = enemy.x - 1
        self.assertEqual(game.damage_enemy(enemy, 20, CYAN, 0), 20)
        game.update_enemies(3.2)
        self.assertTrue(enemy.lifting_plate)
        game.render()
        game.damage_enemy(enemy, enemy.hp, CYAN, 0)
        game.finish_shot(True)
        self.assertEqual(game.state, "win")
        game.render()

    def test_mixed_boss_keeps_its_native_mechanic(self):
        game = self.game
        self.click(MENU_TRAINING)
        self.press(pygame.K_g)
        self.click(TRAINING_ROWS[TRAINING_TARGETS.index("guardian")])
        self.click(TRAINING_ROWS[TRAINING_TARGETS.index("sentinel")])
        self.click(TRAINING_ROWS[TRAINING_TARGETS.index("runner")])
        self.press(pygame.K_RETURN)
        self.assertEqual(game.bench_target, ("guardian", "runner"))
        boss = game.level.guardian
        game.px, game.py = game.level.active_vent
        game.update_enemies(1.01)
        self.press(pygame.K_e)
        self.assertTrue(boss.exposed)
        game.damage_enemy(boss, boss.hp, CYAN, 0)
        game.finish_shot(False)
        self.assertEqual(game.state, "play")
        self.assertEqual([enemy.kind for enemy in game.level.enemies], ["runner"])

    def test_guardian_uses_its_vent_without_unlocking_the_campaign_reward(self):
        game = self.game
        game.start("bench", bench_target="guardian")
        boss = game.level.guardian
        game.px, game.py = game.level.active_vent
        game.update_enemies(1.01)
        self.assertTrue(boss.pressurized)
        self.press(pygame.K_e)
        self.assertTrue(boss.exposed)
        game.damage_enemy(boss, boss.hp, CYAN, 0)
        game.finish_shot(False)
        self.assertEqual(game.state, "win")
        game.render()
        self.assertFalse(game.cooling_reward)
        self.assertFalse(game.cooling_reward_path.exists())
        self.assertFalse(game.campaign_path.exists())
        self.press(pygame.K_f)
        self.assertEqual(game.state, "training_menu")

    def test_saboteur_can_interrupt_and_terminal_can_be_reactivated(self):
        game = self.game
        game.start("bench", bench_target="saboteur")
        self.assertEqual(game.level.data_status, "upload")
        for _ in range(300):
            game.update(1 / 60)
        self.assertEqual(game.level.data_status, "interrupted")
        self.press(pygame.K_e)
        self.assertEqual(game.level.data_status, "upload")
