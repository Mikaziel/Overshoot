"""Exercita a lista de fases e o isolamento das partidas avulsas."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.cargo import CargoLevel, SortingLevel, YardLevel
from overshoot.checkpoints import load_checkpoint
from overshoot.command import COMMAND_ENDING_TITLES, CommandLevel
from overshoot.config import CYAN, MAGNETIC, PISTOL, VIOLET
from overshoot.cooling import CoolingLevel
from overshoot.game import Game, MENU_STAGES, PAUSE_BACK_BUTTON, STAGE_ROWS
from overshoot.records import load_stage_times, load_stage_trail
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
        stages = (Level, ReactorLevel, CargoLevel, YardLevel, SortingLevel, ReturnLevel, CoolingLevel, CommandLevel)
        for index, level in enumerate(stages):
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
        self.assertEqual((game.state, game.stage), ("play", 7))
        self.press(pygame.K_ESCAPE)
        self.click(PAUSE_BACK_BUTTON)
        self.assertEqual(game.state, "exit_confirm")
        self.press(pygame.K_s)
        self.assertEqual((game.state, game.selected_stage), ("stage_menu", 7))

        self.click(STAGE_ROWS[2])
        game.hurt(1000)
        self.press(pygame.K_r)
        self.assertEqual((game.state, game.mode, game.stage), ("play", "stage", 2))
        self.assertEqual(game.health, 100)
        game.hurt(1000)
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "stage_menu")

    def test_stage_menu_remembers_fastest_finish_per_stage(self):
        game = self.game
        self.press(pygame.K_f)
        self.press(pygame.K_1)
        game.elapsed = 62.33
        game.pause()
        game.update(90)
        self.press(pygame.K_ESCAPE)
        game.level.enemies.clear()
        game.kills = game.level.total_enemies
        game.level.open_gate()
        game.px, game.py = game.level.exit
        game.update(.01)
        self.assertEqual(game.state, "win")
        self.assertEqual(game.stage_time_notice, "NOVO RECORDE 01:02,34")
        self.assertIsNone(game.stage_time_delta)
        self.press(pygame.K_RETURN)
        for stage in range(1, len(STAGE_ROWS)):
            self.press(pygame.K_1 + stage)
            game.elapsed = stage + .25
            game.finish("win")
            self.press(pygame.K_RETURN)
        bests = game.stage_times.copy()
        self.assertEqual(len(bests), len(STAGE_ROWS))
        self.assertEqual(bests["sector"], 6234)
        self.assertEqual(bests["command"], 725)
        self.assertFalse(game.campaign_path.exists())

        restored = Game(headless=True, mute=True, score_path=game.score_path)
        self.addCleanup(restored.close)
        restored.open_submenu("stage_menu")
        with patch.object(restored.art, "text", wraps=restored.art.text) as draw:
            restored.render()
        labels = [call.args[1] for call in draw.call_args_list]
        self.assertEqual(restored.stage_times, bests)
        self.assertIn("MELHOR 01:02,34", labels)
        self.assertIn("MELHOR 00:07,25", labels)
        self.assertIn("FINAIS 0/2", labels)
        for elapsed, expected, comparison in ((78.0, "MELHOR TEMPO 01:02,34", "15,66 s MAIS LENTO"),
                                              (62.34, "MELHOR TEMPO 01:02,34", "EMPATOU COM O RECORDE"),
                                              (58.25, "NOVO RECORDE 00:58,25", "4,09 s MAIS RÁPIDO")):
            restored.play_selected_stage(0)
            restored.elapsed = elapsed
            restored.finish("win")
            self.assertEqual(restored.stage_time_notice, expected)
            with patch.object(restored.art, "text", wraps=restored.art.text) as draw:
                restored.render()
            self.assertIn(comparison, [call.args[1] for call in draw.call_args_list])
        game.play_selected_stage(0)
        game.elapsed = 60
        game.finish("win")
        self.assertEqual(game.stage_time_notice, "MELHOR TEMPO 00:58,25")
        self.assertEqual(game.stage_time_delta, 175)
        self.assertEqual(load_stage_times(game.stage_times_path), dict(bests, sector=5825))

    def test_record_trail_counts_return_trips_and_shows_only_on_full_map(self):
        game = self.game
        game.play_selected_stage(0)
        game.angle = 0
        for key in (pygame.K_w, pygame.K_s, pygame.K_w, pygame.K_s):
            game.keys = {key}
            for _ in range(6):
                game.update(.05)
        edge = ((5, 20), (6, 20))
        self.assertEqual(game.current_trail, {edge: 3})
        game.finish("win")
        game.play_selected_stage(0)
        self.assertEqual(game.current_trail, {})
        self.assertEqual(game.stage_trails["sector"], {edge: 3})
        self.press(pygame.K_TAB)
        with patch.object(pygame.draw, "line", wraps=pygame.draw.line) as line:
            game.render()
        line.assert_any_call(game.screen, VIOLET, (176, 189), (183, 189), 3)
        with patch.object(pygame.draw, "line", wraps=pygame.draw.line) as line:
            game.draw_minimap()
        self.assertFalse(any(call.args[1] == VIOLET for call in line.call_args_list))
        game.play_selected_stage(3)
        self.assertFalse(game.stage_trails["yard"])

    def test_legacy_record_gets_a_trail_only_when_beaten_and_pair_survives_restart(self):
        game = self.game
        with closing(sqlite3.connect(game.stage_times_path)) as db, db:
            db.execute("CREATE TABLE stage_times (stage TEXT PRIMARY KEY, best INTEGER NOT NULL)")
            db.execute("INSERT INTO stage_times VALUES ('sector', 2000)")
        game.open_submenu("stage_menu")
        a, b = ((5, 20), (6, 20)), ((6, 20), (7, 20))
        for seconds, trail, expected in ((22, {b: 1}, {}), (20, {b: 2}, {}), (16, {a: 3}, {a: 3}),
                                         (16, {b: 1}, {a: 3}), (18, {b: 1}, {a: 3}), (15, {b: 2}, {b: 2})):
            game.play_selected_stage(0)
            game.elapsed, game.current_trail = seconds, trail
            game.finish("win")
            self.assertEqual(load_stage_trail(game.stage_times_path, "sector", 32, 24), expected)
        restored = Game(headless=True, mute=True, score_path=game.score_path)
        self.addCleanup(restored.close)
        restored.open_submenu("stage_menu")
        restored.play_selected_stage(0)
        self.assertEqual((restored.stage_times["sector"], restored.stage_trails["sector"]), (1500, {b: 2}))

    def test_death_other_modes_and_save_failure_do_not_set_a_stage_record(self):
        game = self.game
        game.play_selected_stage(0)
        game.elapsed = 4
        game.hurt(1000)
        for mode in ("campaign", "bench", "arena"):
            game.start(mode)
            game.elapsed = 8
            game.finish("win")
        self.assertFalse(game.stage_times_path.exists())
        game.play_selected_stage(0)
        game.elapsed = 10
        game.stage_times_path.mkdir()
        game.finish("win")
        self.assertEqual(game.stage_time_notice, "FALHA AO SALVAR O TEMPO")
        self.assertEqual(game.stage_times, {})
        self.press(pygame.K_RETURN)
        with patch.object(game.art, "text", wraps=game.art.text) as draw:
            game.render()
        self.assertEqual([call.args[1] for call in draw.call_args_list].count("SEM TEMPO"), len(STAGE_ROWS))

    def test_final_phase_requires_the_selected_route_and_objective(self):
        game = self.game
        def check_menu(earned):
            with patch.object(game.art, "text", wraps=game.art.text) as draw:
                game.draw_stage_menu()
            labels = [call.args[1] for call in draw.call_args_list]
            self.assertIn(f"FINAIS {len(earned)}/2", labels)
            self.assertIn("  /  ".join(COMMAND_ENDING_TITLES[key] if key in earned else "???"
                                      for key in CommandLevel.routes), labels)

        earned = set()
        check_menu(earned)
        for key, route, other in ((pygame.K_1, "data", "power"), (pygame.K_1, "data", "power"),
                                  (pygame.K_2, "power", "data")):
            with self.subTest(route=route):
                game.play_selected_stage(7)
                level = game.level
                game.px, game.py = level.console
                self.press(pygame.K_e)
                self.assertEqual(game.state, "play")
                self.assertIsNone(level.route)
                self.clear_command_room()

                self.press(pygame.K_e)
                self.assertEqual(game.choice, "command_route")
                game.render()
                self.press(pygame.K_ESCAPE)
                self.assertIsNone(level.route)
                self.press(pygame.K_e)
                self.press(key)
                self.assertEqual(level.route, route)
                self.assertEqual(game.command_endings, earned)
                self.assertEqual(game.emergency_lighting, route == "power")
                reach = level.flow_field(game.px, game.py)
                self.assertIn(tuple(map(int, level.exit)), reach)
                self.assertNotIn(tuple(map(int, level.exits[other])), reach)
                self.assertTrue(all((int(enemy.x), int(enemy.y)) in reach for enemy in level.enemies))
                game.render()
                game.draw_map()

                game.px, game.py = level.exit
                self.press(pygame.K_e)
                self.assertEqual(game.state, "play")
                self.clear_command_room()
                if route == "data":
                    self.press(pygame.K_e)
                    self.assertEqual(game.state, "play")
                    game.px, game.py = level.archive
                    self.press(pygame.K_e)
                    self.assertTrue(level.data_recovered)

                game.px, game.py = level.exit
                self.press(pygame.K_e)
                self.assertEqual(game.state, "win")
                self.assertEqual(game.kills, level.total_enemies)
                game.render()
                self.assertFalse(game.campaign_path.exists())
                earned.add(route)
                self.assertEqual(game.command_endings, earned)
                check_menu(earned)
        restored = Game(headless=True, mute=True, score_path=game.score_path)
        self.addCleanup(restored.close)
        self.assertEqual(restored.command_endings, {"data", "power"})

    def test_ending_write_failure_does_not_count_as_a_saved_ending(self):
        game = self.game
        game.play_selected_stage(7)
        game.level.choose_route("power")
        game.level.enemies.clear()
        game.px, game.py = game.level.exit
        with patch("overshoot.game.write_json", return_value=False):
            self.press(pygame.K_e)
        self.assertTrue(game.ending_write_failed)
        self.assertEqual(game.command_endings, set())
        game.render()

    def clear_command_room(self):
        game = self.game
        position = game.px, game.py
        for enemy in game.level.enemies[:]:
            game.px, game.py = enemy.x - 1, enemy.y
            game.damage_enemy(enemy, enemy.hp, CYAN, 0)
        game.px, game.py = position
        game.finish_shot(False)

    def test_final_campaign_checkpoint_preserves_equipment_and_closes_campaign(self):
        game = self.game
        game.start(stage=6)
        game.magnetic_claimed = game.cooling_reward = True
        game.weapon_slots[0] = MAGNETIC
        game.magnetic_mod = "double_charge"
        game.finish("win")
        self.assertEqual(load_checkpoint(game.campaign_path).point, "command")
        game.render()
        game.back_to_menu()
        game.checkpoint = load_checkpoint(game.campaign_path)
        game.confirm_menu()
        self.assertEqual((game.mode, game.stage, game.active_weapon), ("campaign", 7, MAGNETIC))
        self.assertEqual(game.weapon_mod(MAGNETIC), "double_charge")

        game.px, game.py = game.level.console
        self.clear_command_room()
        self.press(pygame.K_e)
        self.press(pygame.K_2)
        game.hurt(1000)
        self.assertFalse(game.command_endings)
        game.retry()
        self.assertIsNone(game.level.route)
        self.assertEqual(game.stage, 7)

        game.px, game.py = game.level.console
        self.clear_command_room()
        self.press(pygame.K_e)
        self.press(pygame.K_2)
        self.clear_command_room()
        game.px, game.py = game.level.exit
        self.press(pygame.K_e)
        self.assertEqual(game.state, "win")
        self.assertIsNone(load_checkpoint(game.campaign_path))
        self.assertEqual(game.command_endings, {"power"})
        self.assertTrue(game.ending_paths["power"].exists())
        game.render()
        game.confirm_menu()
        self.assertEqual(game.state, "menu")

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
