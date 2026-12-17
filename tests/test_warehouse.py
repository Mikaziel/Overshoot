"""Verifica a seleção de arena, os corredores e os recordes por mapa."""

import json
import math
import os
from random import Random
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.config import (DASH_RECHARGE, ENEMIES, EXTRACTION_INTERVAL, FAST_DASH_RECHARGE,
                              OVERLOAD_MAX, OVERLOAD_PER_HIT, PISTOL, PULSE_RIFLE, RAM_GAUNTLET,
                              SENTINEL_REWARDS, SHOTGUN, STARTER_WEAPONS, UPGRADED_OVERLOAD_PER_HIT, WEAPONS)
from overshoot.game import (ARENA_REPORT_BUTTON, ARENA_SUPPLIES, Game, INVENTORY_NEXT_WAVE, INVENTORY_ROWS,
                            EXIT_CONFIRM_BUTTON, INVENTORY_SLOTS, MENU_ARENA, PAUSE_BACK_BUTTON)
from overshoot.incursion import (BET_POINTS, BET_TIME_LIMIT, DASH_PULSE_CHARGE,
                                DEFENSE_SECONDS, TERMINAL_HIT_DAMAGE)
from overshoot.game import ARENA_REMATCH_BUTTON, INC_CONTRACT_ROWS, REWARD_REROLL_BUTTON
from overshoot.records import load_incursion_board, load_incursion_medals, load_record, save_record
from overshoot.stages import MINI_SENTINEL_WAVE, ArenaLevel, SwitchingArena, WarehouseArena, wave_size
from overshoot.world import Enemy, Projectile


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

    def clear_wave(self):
        game = self.game
        game.level.enemies.clear()
        if game.terminal_defense is not None:
            game.elapsed = game.terminal_defense.until
        if game.cell_escort is not None:
            game.cell_escort.progress = len(game.cell_escort.route) - 1
        game.update(0)

    def test_report_compares_entry_health_at_last_shared_wave_after_resume(self):
        game = self.game
        game.start("arena", arena=1)
        self.clear_wave()
        game.health = 61
        game.apply_arena_reward("shells")
        game.score = 413
        game.hurt(1000)
        self.press(pygame.K_v)
        self.clear_wave()
        game.health = 87
        game.apply_arena_reward("shells")
        self.reach_extraction(5)
        self.press(pygame.K_s)
        game.close()
        self.game = game = Game(headless=True, mute=True, score_path=self.scores)
        self.press(pygame.K_i)
        self.press(pygame.K_r)
        self.press(pygame.K_1)
        self.press(pygame.K_b)
        self.assertEqual(game.arena_report_tab, 2)
        with patch.object(game.art, "text", wraps=game.art.text) as draw:
            game.render()
        cells = {call.args[2]: call.args[1] for call in draw.call_args_list}
        self.assertEqual((cells[(43, 175)], cells[(303, 175)], cells[(430, 175)]),
                         ("Vida ao entrar na onda 2", "61", "87"))
        self.assertEqual((cells[(303, 121)], cells[(430, 121)], cells[(303, 148)]), ("1", "5", "413"))
        self.press(pygame.K_2)
        self.assertEqual(game.arena_report_tab, 1)
        self.press(pygame.K_3)
        self.assertEqual(game.arena_report_tab, 2)
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_v)
        self.assertEqual(game.arena_run.previous_attempt.cleared, 5)
        game.hurt(1000)
        self.press(pygame.K_RETURN)
        self.assertIsNone(game.arena_run.previous_attempt)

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
        self.assertEqual(game.state, "exit_confirm")
        self.press(pygame.K_s)
        self.assertEqual((game.state, game.choice), ("choice", "arena_map"))
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "menu")
        self.click(MENU_ARENA.center)
        self.click(game.choice_rect(0).center)
        self.assertIs(type(game.level), ArenaLevel)

    def test_death_report_keeps_five_seconds_of_damage_and_dash_then_allows_rematch(self):
        game = self.game
        game.start("arena")
        game.angle = 0
        game.hurt(1, "runner", (game.px, game.py - 1))
        game.elapsed = 6
        game.dash()
        game.elapsed = 7
        game.hurt(200, "brute", (game.px - 1, game.py))
        self.assertEqual(game.state, "dead")
        self.press(pygame.K_h)
        self.assertEqual(game.state, "death_report")
        self.assertEqual(game.death_events(), [(7, "BRUTAMONTE", 99, "TRÁS"), (6, "DASH", 0, "FRENTE")])
        game.render()
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_v)
        self.assertEqual((game.state, game.wave, game.death_events()), ("play", 1, []))

    def test_rematch_after_defeat_repeats_the_waves_with_fresh_equipment(self):
        game = self.game
        for arena in range(3):
            with self.subTest(arena=arena):
                game.start("arena", arena=arena)
                seed = game.arena_seed
                plans = [game.level.wave_plan(n) for n in range(1, 21)]
                first_roster = [(e.kind, e.x, e.y) for e in game.level.enemies]
                self.clear_wave()
                self.press(pygame.K_r)
                game.choose(next(i for i, key in enumerate(game.reward_offers) if key in ARENA_SUPPLIES))
                game.arena_sentinel_weapons.append(RAM_GAUNTLET)
                game.weapon_slots[0] = RAM_GAUNTLET
                game.arena_run.mods[SHOTGUN] = "impact"
                game.score, game.shells = 500, 1
                game.hurt(1000)
                self.assertEqual(game.state, "dead")
                game.render()
                self.press(pygame.K_v)
                self.assertEqual((game.state, game.selected_arena, game.arena_seed, game.wave), ("play", arena, seed, 1))
                self.assertEqual([game.level.wave_plan(n) for n in range(1, 21)], plans)
                self.assertEqual([(e.kind, e.x, e.y) for e in game.level.enemies], first_roster)
                self.assertEqual((game.waves_cleared, game.elapsed, game.score, game.kills), (0, 0, 0, 0))
                self.assertEqual((game.health, game.shells, game.weapon_slots), (100, 12, list(STARTER_WEAPONS)))
                self.assertFalse(game.arena_sentinel_weapons or game.arena_run.mods or game.arena_run.reroll_used)
                game.hurt(1000)
                self.press(pygame.K_RETURN)
                self.assertEqual((game.state, game.selected_arena, game.wave), ("play", arena, 1))
                self.assertNotEqual(game.arena_seed, seed)

    def test_rematch_after_suspension_and_extraction_uses_original_arena(self):
        game = self.game
        game.start("arena", arena=2)
        seed = game.arena_seed
        plans = [game.level.wave_plan(n) for n in range(1, 16)]
        self.reach_extraction(5)
        self.press(pygame.K_s)
        game.close()
        self.game = game = Game(headless=True, mute=True, seed=73, score_path=self.scores)
        self.press(pygame.K_i)
        self.press(pygame.K_r)
        self.press(pygame.K_1)
        self.assertEqual(game.state, "win")
        record = game.best_run
        self.assertIn("switching_extract", game.incursion_medals)
        self.click(ARENA_REPORT_BUTTON.center)
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "win")
        self.click(ARENA_REMATCH_BUTTON.center)
        self.assertEqual((game.state, game.wave, game.selected_arena, game.arena_seed), ("play", 1, 2, seed))
        self.assertEqual([game.level.wave_plan(n) for n in range(1, 16)], plans)
        self.assertEqual(game.best_run, record)
        self.assertIn("switching_extract", game.incursion_medals)
        self.assertFalse(game.fire_pressed or game.fire_held)

    def test_clicking_arenas_twice_needs_confirmation_and_cancel_keeps_the_run(self):
        game = self.game
        game.start("arena", arena=1)
        self.reach_extraction(5)
        game.choose(1)
        game.choose(next(i for i, key in enumerate(game.reward_offers) if key in ARENA_SUPPLIES))
        game.health, game.score = 67, 430
        run, level, state = game.arena_run, game.level, game.rng.getstate()
        self.press(pygame.K_ESCAPE)
        self.click(PAUSE_BACK_BUTTON.center)
        self.click(PAUSE_BACK_BUTTON.center)
        self.assertEqual(game.state, "exit_confirm")
        game.render()
        before = game.elapsed
        game.update(2)
        self.press(pygame.K_RETURN)
        self.assertEqual(game.state, "pause")
        self.press(pygame.K_ESCAPE)
        self.assertEqual((game.state, game.wave, game.health, game.score, game.elapsed),
                         ("play", 6, 67, 430, before))
        self.assertIs(game.arena_run, run)
        self.assertIs(game.level, level)
        self.assertEqual(game.rng.getstate(), state)
        self.press(pygame.K_ESCAPE)
        self.click(PAUSE_BACK_BUTTON.center)
        self.click(EXIT_CONFIRM_BUTTON.center)
        self.assertEqual((game.state, game.choice), ("choice", "arena_map"))

    def test_window_close_confirmation_preserves_extraction_screen(self):
        game = self.game
        game.start("arena")
        self.reach_extraction(5)
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        game.events()
        self.assertTrue(game.running)
        self.assertEqual(game.state, "exit_confirm")
        self.press(pygame.K_ESCAPE)
        self.assertEqual((game.state, game.choice, game.wave), ("choice", "endless", 5))
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        game.events()
        self.press(pygame.K_s)
        self.assertFalse(game.running)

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
                self.assertEqual(len(level.enemies), wave_size(wave))
                for enemy in level.enemies:
                    self.assertGreaterEqual(math.dist(point, (enemy.x, enemy.y)), 2)

    def test_switching_arena_connects_both_layouts_and_waits_for_player_to_exit_gate(self):
        game = self.game
        self.press(pygame.K_i)
        self.press(pygame.K_3)
        level = game.level
        self.assertIsInstance(level, SwitchingArena)
        self.assertFalse(level.solid(14.5, 9.5))
        self.assertTrue(level.solid(7.5, 9.5))
        game.wave = 5
        game.px, game.py = 14.5, 9.5
        game.level.enemies.clear()
        game.start_wave()
        self.assertTrue(level.can_stand(game.px, game.py, .2))
        self.assertFalse(level.solid(7.5, 9.5))
        self.assertTrue(level.solid(14.5, 14.5))
        game.py = 10.5
        game.update(0)
        self.assertTrue(level.solid(14.5, 9.5))
        flow = level.flow_field(*level.spawn[:2])
        for point in (*level.spawn_points, level.defense_terminal):
            self.assertIn(tuple(map(int, point)), flow)
        game.render()

    def test_tradeoffs_change_both_sides_and_remove_the_chosen_offer(self):
        game = self.game
        game.start("arena")
        game.reward_offers = ("health", "light_dash", "shell_relay")
        game.open_choice("reward")
        game.render()
        game.choose(1)
        self.assertAlmostEqual(game.dash_recharge, DASH_RECHARGE * .75)
        game.gain_overload(20)
        self.assertEqual(game.overload_charge, 15)
        self.assertNotIn("light_dash", game.available_arena_upgrades())
        self.assertIn("dash", game.available_arena_upgrades())

        game.apply_arena_reward("shell_relay")
        self.assertEqual(game.shells, 16)
        game.health = 60
        game.apply_arena_reward("health")
        self.assertEqual((game.health, game.shells), (77, 20))

        game.apply_arena_reward("heavy_fire")
        enemy = next(iter(game.level.enemies))
        self.assertAlmostEqual(game.damage_enemy(enemy, 10, (0, 0, 0), 0, source=PISTOL), 12)
        game.shoot()
        self.assertAlmostEqual(game.cooldown, WEAPONS[PISTOL]["interval"] * 1.25)

    def test_suspend_and_resume_preserve_the_run_and_future_draws(self):
        game = self.game
        game.start("arena", arena=2)
        self.reach_extraction(5)
        game.health, game.shells = 62, 19
        game.arena_sentinel_weapons = [RAM_GAUNTLET]
        game.weapon_slots = [RAM_GAUNTLET, SHOTGUN]
        game.arena_run.mods[SHOTGUN] = "concentrated"
        game.arena_run.upgrades.add("dash")
        game.arena_run.tradeoffs.add("light_dash")
        game.arena_run.damage[SHOTGUN] = 81
        game.arena_run.history.append((4, "MOD · DISPARO CONCENTRADO"))
        game.overload_charge, game.overload_variant = 74, "guarda"
        game.score = 500
        game.arena_run.bet_offer = "speed"
        expected_plan = game.level.wave_plan(6)
        expected_rng = game.rng.getstate()
        saved_path = game.incursion_suspend_path
        self.press(pygame.K_s)
        self.assertTrue(saved_path.is_file())
        self.assertEqual(game.choice, "arena_map")
        game.render()
        game.close()

        self.game = game = Game(headless=True, mute=True, seed=71, score_path=self.scores)
        self.press(pygame.K_i)
        before = saved_path.read_bytes()
        with patch.object(game.art, "text", wraps=game.art.text) as draw:
            game.render()
        labels = [call.args[1] for call in draw.call_args_list]
        self.assertIn("[R] RETOMAR · ONDA 5 CONCLUÍDA", labels)
        self.assertIn(f"{SwitchingArena.name}  |  VIDA 62", labels)
        self.assertIn(f"1 · {WEAPONS[RAM_GAUNTLET]['name']}    2 · {WEAPONS[SHOTGUN]['name']}", labels)
        self.assertEqual(saved_path.read_bytes(), before)
        self.press(pygame.K_r)
        self.assertFalse(saved_path.exists())
        self.assertEqual((game.state, game.choice, game.selected_arena, game.wave), ("choice", "endless", 2, 5))
        self.assertEqual((game.health, game.shells, game.score), (62, 19, 500))
        self.assertEqual((game.weapon_mod(SHOTGUN), game.dash_recharge), ("concentrated", FAST_DASH_RECHARGE * .75))
        self.assertEqual((game.overload_charge, game.overload_variant), (74, "guarda"))
        self.assertEqual(game.arena_run.damage[SHOTGUN], 81)
        self.assertEqual(game.level.wave_plan(6), expected_plan)
        self.assertEqual(game.rng.getstate(), expected_rng)
        self.press(pygame.K_3)
        self.assertEqual((game.choice, game.arena_run.bet.kind), ("reward", "speed"))
        game.choose(next(i for i, key in enumerate(game.reward_offers) if key in ARENA_SUPPLIES))
        self.assertEqual((game.wave, game.level.wave_plan(6), game.state), (6, expected_plan, "play"))

    def test_suspend_keeps_the_existing_save_until_replacement_is_confirmed(self):
        game = self.game
        game.start("arena")
        self.reach_extraction(5)
        self.press(pygame.K_s)
        old = game.incursion_suspend_path.read_bytes()
        game.start("arena", arena=1)
        self.reach_extraction(5)
        self.press(pygame.K_s)
        self.assertEqual((game.choice, game.confirm_suspend_replace), ("endless", True))
        self.assertEqual(game.incursion_suspend_path.read_bytes(), old)
        self.press(pygame.K_s)
        self.assertEqual(game.suspended_incursion.arena, 1)
        self.assertNotEqual(game.incursion_suspend_path.read_bytes(), old)

    def test_incursion_medals_save_only_on_extraction_and_stay_separate(self):
        game = self.game
        self.press(pygame.K_i)
        game.render()
        self.press(pygame.K_c)
        self.assertEqual(game.state, "incursion_contracts")
        game.render()
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_3)
        self.reach_extraction(5)
        game.finish("dead")
        self.assertFalse(game.incursion_medals)
        game.start("arena", arena=2)
        self.reach_extraction(5)
        game.choose(0)
        self.assertEqual(game.arena_run.new_medals, ("switching_extract",))
        self.assertEqual(load_record(game.arena_score_paths[2]), (5, game.score))
        self.assertEqual(load_incursion_medals(game.incursion_medal_path), {"switching_extract"})
        self.assertEqual(load_record(self.scores), (6, 4600))
        game.start("arena", arena=2)
        self.assertEqual(game.incursion_medals, {"switching_extract"})
        self.assertFalse(game.arena_run.new_medals)

    def test_escort_requires_a_clear_path_and_delivery_in_all_arenas(self):
        game = self.game
        for arena in range(3):
            with self.subTest(arena=arena):
                game.start("arena", arena=arena)
                wave = next(wave for wave in range(11, 16) if game.level.wave_plan(wave).objective == "escort")
                game.level.enemies.clear()
                game.wave, game.waves_cleared = wave - 1, wave - 1
                game.start_wave()
                escort = game.cell_escort
                x, y = escort.position
                game.px, game.py = game.level.escort_destination
                game.update_cell_escort(.5)
                self.assertEqual(escort.progress, 0)
                game.px, game.py = x, y
                game.level.enemies = [Enemy("runner", x + .5, y)]
                game.update_cell_escort(.5)
                self.assertEqual((escort.progress, escort.status), (0, "CÉLULA BLOQUEADA"))
                game.level.enemies.clear()
                game.update(0)
                self.assertEqual(game.state, "play")
                game.render()
                game.draw_map()
                for _ in range(150):
                    game.px, game.py = escort.position
                    game.update(.15)
                    if game.state != "play":
                        break
                self.assertTrue(escort.delivered)
                self.assertEqual((game.waves_cleared, game.arena_run.escorts_completed), (wave, 1))
                self.assertFalse(game.check_wave_end())
        game.level.set_layout(16, ())
        route = game.level.escort_route()
        self.assertTrue(all(game.level.tile(*cell) == "0" for cell in route))

    def test_pinned_contract_tracks_pause_resume_and_extraction(self):
        game = self.game
        self.press(pygame.K_i)
        self.press(pygame.K_c)
        self.click(INC_CONTRACT_ROWS[1].center)
        self.assertEqual(game.pinned_contract, "sector_defense")
        self.press(pygame.K_2)
        self.assertIsNone(game.pinned_contract)
        self.press(pygame.K_1)
        game.close()
        self.game = game = Game(headless=True, mute=True, score_path=self.scores)
        self.assertEqual(game.pinned_contract, "sector_extract")
        self.press(pygame.K_i)
        self.press(pygame.K_1)
        self.press(pygame.K_ESCAPE)

        def labels():
            with patch.object(game.art, "text", wraps=game.art.text) as draw:
                game.render()
            return [call.args[1] for call in draw.call_args_list]

        self.assertIn("PRIMEIRA EXTRAÇÃO  |  ONDAS 0/5", labels())
        self.press(pygame.K_ESCAPE)
        self.reach_extraction(5)
        self.assertIn("PRIMEIRA EXTRAÇÃO  |  EXTRAIA AGORA PARA CONCLUIR", labels())
        self.assertFalse(game.incursion_medals)
        self.press(pygame.K_s)
        self.press(pygame.K_r)
        self.assertIn("PRIMEIRA EXTRAÇÃO  |  EXTRAIA AGORA PARA CONCLUIR", labels())
        self.click(game.choice_rect(0).center)
        self.assertIn("sector_extract", game.incursion_medals)
        self.assertIsNone(game.pinned_contract)
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_c)
        self.press(pygame.K_1)
        self.assertIsNone(game.pinned_contract)
        self.assertIn("CONTRATO JÁ CONCLUÍDO", labels())

    def test_pin_respects_arena_exact_wave_and_healing_condition(self):
        game = self.game
        game.toggle_incursion_pin(2)
        self.assertEqual(game.pinned_contract, "warehouse_no_healing")

        def status():
            with patch.object(game.art, "text") as draw:
                game.draw_pinned_contract(87, extracting=True)
            return draw.call_args.args[1]

        game.start("arena", arena=2)
        self.assertIn("ARENA DO CONTRATO · ARMAZEM", status())
        game.start("arena", arena=1)
        game.wave = game.waves_cleared = 5
        self.assertIn("ONDAS 5/10 · CURA NÃO USADA", status())
        game.wave = game.waves_cleared = 10
        self.assertIn("EXTRAIA AGORA", status())
        game.arena_run.took_healing_reward = True
        self.assertIn("INDISPONÍVEL", status())
        game.arena_run.took_healing_reward = False
        game.wave = game.waves_cleared = 15
        self.assertIn("INDISPONÍVEL", status())

    def test_contract_refresh_requires_completion_and_keeps_old_medals(self):
        game = self.game
        active = game.incursion_board.active
        self.press(pygame.K_i)
        self.press(pygame.K_c)
        self.press(pygame.K_r)
        self.assertEqual(game.incursion_board.active, active)
        self.assertFalse(game.incursion_medal_path.exists())
        game.incursion_medal_path.write_text(json.dumps(active), encoding="utf-8")
        game.incursion_board = load_incursion_board(game.incursion_medal_path)
        self.assertEqual(game.incursion_board.medals, set(active))
        self.assertTrue(game.incursion_board.can_refresh)
        self.press(pygame.K_r)
        game.render()
        board = load_incursion_board(game.incursion_medal_path)
        self.assertEqual(board, game.incursion_board)
        self.assertNotEqual(set(board.active), set(active))
        self.assertEqual(board.medals, set(active))
        self.assertFalse(board.can_refresh)
        self.assertFalse(board.completed)

    def test_each_block_is_random_and_the_plan_is_stable(self):
        arena = ArenaLevel(Random(19))
        other = ArenaLevel(Random(21))
        plans = [arena.wave_plan(wave) for wave in range(1, 16)]
        self.assertNotEqual(plans, [other.wave_plan(wave) for wave in range(1, 16)])
        self.assertEqual(plans, [arena.wave_plan(wave) for wave in range(1, 16)])
        previous = None
        for start in range(0, len(plans), 5):
            conditions = [plan.condition for plan in plans[start:start + 5]]
            self.assertEqual(conditions[0], "normal")
            self.assertCountEqual(conditions, ["normal", "normal", "normal", "emergency", "flank"])
            self.assertNotEqual(conditions, previous)
            self.assertEqual(sum(plan.objective == "defense" for plan in plans[start:start + 5]), 1)
            previous = conditions
        self.assertEqual([wave for wave, plan in enumerate(plans, 1) if plan.objective == "mini_sentinel"],
                         [MINI_SENTINEL_WAVE])

    def test_special_waves_apply_in_both_arenas_and_lighting_resets(self):
        game = self.game
        for index in (0, 1):
            with self.subTest(arena=index):
                game.start("arena", arena=index)
                for wave in range(1, 11):
                    plan = game.level.wave_plan(wave)
                    self.assertEqual(tuple(enemy.kind for enemy in game.level.enemies), plan.roster)
                    self.assertEqual(game.emergency_lighting, plan.condition == "emergency")
                    if plan.condition == "flank":
                        west, east = game.level.enemies[:2]
                        self.assertEqual((west.kind, east.kind), ("flanker", "flanker"))
                        self.assertLess(west.x, game.level.spawn[0])
                        self.assertGreater(east.x, game.level.spawn[0])
                    self.clear_wave()
                    if wave % EXTRACTION_INTERVAL == 0:
                        self.assertEqual(game.choice, "endless")
                        game.render()
                        game.choose(1)
                    self.assertEqual(game.choice, "reward")
                    game.render()
                    game.choose(next(i for i, reward in enumerate(game.reward_offers)
                                     if reward in ARENA_SUPPLIES))

    def start_defense(self, arena):
        game = self.game
        game.start("arena", arena=arena)
        while game.terminal_defense is None:
            self.clear_wave()
            game.choose(next(index for index, key in enumerate(game.reward_offers)
                             if key in ARENA_SUPPLIES))

    def test_defense_requires_time_and_clean_up_in_both_arenas(self):
        game = self.game
        for arena in (0, 1):
            with self.subTest(arena=arena):
                self.start_defense(arena)
                defense = game.terminal_defense
                tx, ty = game.level.defense_terminal
                self.assertTrue(game.level.can_stand(tx, ty, .28))
                self.assertAlmostEqual(defense.until - game.elapsed, DEFENSE_SECONDS)
                runner = Enemy("runner", tx + .5, ty, cooldown=0, alert=True)
                game.level.enemies = [runner]
                game.update(.01)
                self.assertEqual((defense.integrity, game.health), (100 - TERMINAL_HIT_DAMAGE, 100))
                game.render()
                game.draw_map()
                game.open_submenu("pause")
                game.update(DEFENSE_SECONDS)
                game.resume_play()
                self.assertEqual(game.elapsed, .01)
                game.elapsed = defense.until
                runner.cooldown = 0
                game.update(0)
                self.assertTrue(defense.secured)
                self.assertEqual(defense.integrity, 100 - TERMINAL_HIT_DAMAGE)
                self.assertEqual(game.state, "play")
                self.clear_wave()
                self.assertEqual(game.waves_cleared, game.wave)
                self.assertEqual(game.choice, "reward")

    def test_defense_does_not_clear_early_and_loss_keeps_previous_waves(self):
        game = self.game
        self.start_defense(0)
        defense = game.terminal_defense
        game.level.enemies.clear()
        game.update(0)
        self.assertEqual(game.state, "play")
        self.assertLess(game.waves_cleared, game.wave)
        cleared = game.waves_cleared
        defense.integrity = TERMINAL_HIT_DAMAGE
        tx, ty = game.level.defense_terminal
        game.level.enemies = [Enemy("runner", tx + .5, ty, cooldown=0, alert=True)]
        game.update(0)
        self.assertEqual((game.state, defense.integrity, game.waves_cleared), ("dead", 0, cleared))
        self.assertEqual(game.health, 100)
        game.render()

    def test_minisentinel_lock_on_and_exposure_in_both_arenas(self):
        game = self.game
        for arena, (x, y) in enumerate(((9.2, 13.5), (6.2, 8.5))):
            with self.subTest(arena=arena):
                game.start("arena", arena=arena)
                self.reach_extraction(5)
                game.choose(1)
                while game.wave < MINI_SENTINEL_WAVE:
                    game.choose(next(index for index, key in enumerate(game.reward_offers)
                                     if key in ARENA_SUPPLIES))
                    if game.wave < MINI_SENTINEL_WAVE:
                        self.clear_wave()
                boss = game.level.mini_sentinel
                self.assertIn(boss, game.level.enemies)
                game.level.enemies = [boss]
                boss.x, boss.y = x, y
                game.px, game.py = x + 1.2, y
                self.assertAlmostEqual(game.damage_enemy(boss, 30, (0, 0, 0), 0), 2.4)
                game.update(.95)
                self.assertEqual(boss.pattern, "aim_charge")
                self.assertEqual(boss.direction, (1, 0))
                game.render()
                game.py -= 1.1
                game.update(.8)
                self.assertEqual(boss.pattern, "charge")
                game.update(.4)
                self.assertTrue(boss.exposed)
                self.assertEqual(game.health, 100)
                self.assertEqual(game.damage_enemy(boss, 30, (0, 0, 0), 0), 37.5)
                game.render()
                game.damage_enemy(boss, boss.hp, (0, 0, 0), 0)
                game.finish_shot(True)
                self.assertEqual(game.level.enemies, [])
                game.update(0)
                self.assertEqual((game.waves_cleared, game.choice), (MINI_SENTINEL_WAVE, "endless"))
                game.render()

    def test_dash_and_capacitor_apply_for_one_run(self):
        game = self.game
        game.start("arena", arena=1)
        game.level.enemies.clear()
        with patch.object(game.rng, "sample", return_value=["dash", "capacitor"]):
            game.update(0)
        game.render()
        game.choose(game.reward_offers.index("dash"))
        game.dash()
        self.assertEqual(game.dash_cooldown, FAST_DASH_RECHARGE)
        self.assertNotIn("dash", game.available_arena_upgrades())

        with patch.object(game.rng, "sample", return_value=["capacitor", "armament"]):
            self.clear_wave()
        game.choose(game.reward_offers.index("capacitor"))
        game.finish_shot(True, charge=True)
        self.assertEqual(game.overload_charge, UPGRADED_OVERLOAD_PER_HIT)
        self.assertNotIn("capacitor", game.available_arena_upgrades())

        game.start("arena")
        self.assertEqual((game.dash_recharge, game.overload_per_hit),
                         (DASH_RECHARGE, OVERLOAD_PER_HIT))

    def test_reward_draw_varies_and_can_always_offer_three_choices(self):
        game = self.game
        game.start("arena", arena=1)
        drawn = set()
        for _ in range(12):
            game.open_wave_rewards()
            self.assertEqual(len(set(game.reward_offers)), 3)
            self.assertTrue(set(ARENA_SUPPLIES) & set(game.reward_offers))
            drawn.add(frozenset(game.reward_offers))
        self.assertGreater(len(drawn), 1)

        game.dash_recharge = FAST_DASH_RECHARGE
        game.overload_per_hit = UPGRADED_OVERLOAD_PER_HIT
        game.arena_run.mods[SHOTGUN] = "impact"
        game.overload_charge = OVERLOAD_MAX
        with patch.object(game.rng, "choice", return_value="health"), patch.object(
                game.rng, "sample", return_value=["shells", "supplies"]):
            game.open_wave_rewards()
        self.assertEqual(set(game.reward_offers), set(ARENA_SUPPLIES))
        game.health, game.shells = 90, 58
        game.choose(game.reward_offers.index("supplies"))
        self.assertEqual((game.health, game.shells), (100, 60))

    def test_reroll_preserves_crate_and_survives_suspension(self):
        game = self.game
        game.start("arena")
        self.reach_extraction(5)
        self.press(pygame.K_2)
        old = game.reward_offers
        self.click(REWARD_REROLL_BUTTON.center)
        new = game.reward_offers
        self.assertEqual(new.index("sentinel_crate"), old.index("sentinel_crate"))
        self.assertEqual(set(new) & set(old), {"sentinel_crate"})
        self.assertTrue(set(new) & set(ARENA_SUPPLIES))
        self.assertEqual(len(set(new)), 3)
        game.render()
        self.press(pygame.K_r)
        self.assertEqual(game.reward_offers, new)
        game.choose(next(i for i, key in enumerate(new) if key in ARENA_SUPPLIES))
        self.reach_extraction(10)
        self.press(pygame.K_s)
        path = game.incursion_suspend_path
        saved = json.loads(path.read_text())
        self.assertTrue(saved["run"]["reroll_used"])
        self.press(pygame.K_r)
        self.assertTrue(game.arena_run.reroll_used)
        del saved["run"]["reroll_used"]
        path.write_text(json.dumps(saved))
        game.open_choice("arena_map")
        self.press(pygame.K_r)
        self.assertFalse(game.arena_run.reroll_used)

    def test_reroll_handles_depleted_upgrades_and_first_wave(self):
        game = self.game
        game.start("arena")
        self.clear_wave()
        game.arena_run.upgrades.update(("dash", "capacitor", "dash_pulse", "impact_swap"))
        game.arena_run.tradeoffs.update(("light_dash", "heavy_fire", "shell_relay"))
        game.configure_arena_upgrades()
        game.reward_offers = ARENA_SUPPLIES
        self.press(pygame.K_r)
        self.assertIn("armament", game.reward_offers)
        self.assertEqual(len(set(game.reward_offers)), 3)
        self.assertTrue(set(game.reward_offers) <= {*ARENA_SUPPLIES, "armament"})
        game.start("arena")
        self.assertFalse(game.arena_run.reroll_used)

    def test_returning_from_mod_selection_keeps_the_same_offers(self):
        game = self.game
        game.start("arena")
        game.level.enemies.clear()
        with patch.object(game.rng, "sample", return_value=["armament", "dash"]) as draw:
            game.update(0)
            draw.assert_called_once()
        offers = game.reward_offers
        choice = offers.index("armament")
        game.choose(choice)
        self.assertEqual(game.choice, "mod")
        mods = game.mod_options()
        self.assertEqual(len(set(mods)), 2)
        self.assertTrue(set(mods) <= {"ricochet", "impact", "quick_cycle", "concentrated"})
        self.press(pygame.K_ESCAPE)
        self.assertEqual((game.choice, game.wave, game.reward_offers), ("reward", 1, offers))
        with patch.object(game.rng, "sample") as draw:
            game.choose(choice)
            self.assertEqual(game.mod_options(), mods)
            draw.assert_not_called()

    def test_guard_intercepts_front_only_and_expires_without_counting_as_a_shot(self):
        game = self.game
        self.press(pygame.K_v)
        game.render()
        self.press(pygame.K_4)
        game.start("arena")
        game.angle = 0
        game.overload_charge = OVERLOAD_MAX
        self.press(pygame.K_q)
        self.assertTrue(game.guard_active)
        self.assertEqual((game.overload_charge, game.shots_fired), (0, 0))
        front = Projectile(game.px + 1.4, game.py, -4, 0, 10)
        back = Projectile(game.px - 1.4, game.py, 4, 0, 10)
        game.projectiles = [front, back]
        game.update_projectiles(.4)
        self.assertEqual((game.health, game.projectiles), (90, []))
        game.render()
        game.elapsed = game.guard_until
        game.projectiles = [Projectile(game.px + 1.4, game.py, -4, 0, 10)]
        game.update_projectiles(.4)
        self.assertEqual(game.health, 80)

    def test_return_mod_refunds_dash_only_for_a_damaging_lunge(self):
        game = self.game
        game.start("arena")
        game.arena_sentinel_weapons.append(RAM_GAUNTLET)
        game.arena_run.mods[RAM_GAUNTLET] = "return"
        game.weapon_slots[0] = RAM_GAUNTLET
        game.px, game.py, game.angle = 14.5, 17.5, -math.pi / 2
        game.dash_cooldown = 1.4
        game.level.enemies = []
        game.shoot()
        game.advance_lunge(.3)
        self.assertAlmostEqual(game.dash_cooldown, 1.4)
        game.cooldown = 0
        game.level.enemies = [Enemy("runner", 14.5, 16.4)]
        game.shoot()
        game.advance_lunge(.3)
        self.assertAlmostEqual(game.dash_cooldown, .75)

    def test_new_mods_apply_to_their_own_weapons_in_the_same_run(self):
        game = self.game
        game.start("arena")
        game.arena_sentinel_weapons.append(PULSE_RIFLE)
        game.weapon_slots[0] = PULSE_RIFLE
        game.arena_run.mods.update({SHOTGUN: "concentrated", PULSE_RIFLE: "rhythm_break"})
        game.px, game.py, game.angle = 14.5, 17.5, -math.pi / 2
        brute = Enemy("brute", 14.5, 14.5, attack=.65)
        other = Enemy("runner", 15.1, 14.5)
        game.level.enemies = [brute, other]
        game.shoot()
        game.update_burst(.2)
        self.assertEqual((game.shots_fired, brute.attack, other.hp), (3, 0, 48))
        self.assertGreaterEqual(brute.cooldown, 1.25)

        brute.attack = .65
        game.cooldown = 0
        game.shoot()
        game.angle += math.pi / 2
        game.update_burst(.09)
        game.angle -= math.pi / 2
        game.update_burst(.09)
        self.assertEqual(brute.attack, .65)

        game.switch_weapon(1)
        game.cooldown = 0
        previous_hp = brute.hp
        game.shoot()
        self.assertEqual(game.shells, 11)
        self.assertGreater(previous_hp - brute.hp, 75)
        self.assertEqual(other.hp, 48)
        game.open_inventory()
        game.render()

    def test_arena_mod_draw_can_replace_existing_mod_with_sentinel_weapon_mod(self):
        game = self.game
        game.start("arena", arena=1)
        game.arena_run.mods[SHOTGUN] = "impact"
        game.arena_sentinel_weapons.extend(SENTINEL_REWARDS)
        self.assertIn("armament", game.available_arena_upgrades())
        with patch.object(game.rng, "sample", return_value=["fourth_pulse", "shockwave"]) as draw:
            game.apply_arena_reward("armament")
        eligible, count = draw.call_args.args
        self.assertEqual(set(eligible), {"ricochet", "quick_cycle", "fourth_pulse", "shockwave", "concentrated", "rhythm_break", "pulse_marker", "return", "recoil_jump", "impact_brake"})
        self.assertEqual(count, 2)
        game.render()
        self.press(pygame.K_2)
        self.assertEqual((game.weapon_mod(RAM_GAUNTLET), game.wave, game.state), ("shockwave", 2, "play"))
        self.assertEqual(game.weapon_mod(SHOTGUN), "impact")
        self.assertEqual(game.arena_run.history, [(1, "MOD · ABALO")])
        self.assertEqual(game.arena_mod_offers, ())

    def reach_extraction(self, wave):
        game = self.game
        while game.wave < wave:
            self.clear_wave()
            if game.choice == "endless":
                self.press(pygame.K_2)
            self.assertEqual(game.choice, "reward")
            if game.wave % EXTRACTION_INTERVAL:
                self.assertNotIn("sentinel_crate", game.reward_offers)
            game.choose(next(i for i, reward in enumerate(game.reward_offers)
                             if reward in ARENA_SUPPLIES))
        self.clear_wave()
        self.assertEqual((game.wave, game.state, game.choice), (wave, "choice", "endless"))

    def test_risk_block_strengthens_five_waves_and_awards_cache_once(self):
        game = self.game
        game.start("arena", arena=1)
        self.reach_extraction(5)
        game.render()
        self.press(pygame.K_4)
        self.assertEqual(game.arena_run.risk_end, 10)
        self.assertIsNone(game.arena_run.bet)
        game.choose(next(i for i, reward in enumerate(game.reward_offers) if reward in ARENA_SUPPLIES))
        self.assertTrue(all(enemy.hp == enemy.max_hp and enemy.max_hp > ENEMIES[enemy.kind]["hp"]
                            for enemy in game.level.enemies))
        while game.wave < 10:
            self.clear_wave()
            self.assertEqual(game.arena_run.risk_blocks, 0)
            game.choose(next(i for i, reward in enumerate(game.reward_offers) if reward in ARENA_SUPPLIES))

        game.score, game.health, game.shells = 200, 50, 14
        self.clear_wave()
        self.assertEqual((game.score, game.health, game.shells), (1100, 74, 26))
        self.assertEqual(game.arena_run.risk_blocks, 1)
        self.assertIsNone(game.arena_run.risk_end)
        self.assertFalse(game.check_wave_end())
        self.assertEqual(game.score, 1100)
        game.render()

        self.press(pygame.K_s)
        self.press(pygame.K_r)
        self.assertEqual(game.arena_run.risk_blocks, 1)
        self.assertEqual(game.score, 1100)
        self.press(pygame.K_2)
        game.choose(next(i for i, reward in enumerate(game.reward_offers) if reward in ARENA_SUPPLIES))
        self.assertIsNone(game.arena_run.risk_end)
        self.assertEqual(game.wave, 11)

    def test_arena_bet_applies_to_the_next_wave_and_awards_points_once(self):
        game = self.game
        for kind, fail, expected in (("no_overload", False, True), ("no_overload", True, False),
                                     ("no_damage", True, False), ("speed", False, True), ("speed", True, False)):
            with self.subTest(bet=kind, fail=fail):
                game.start("arena", arena=1)
                self.reach_extraction(5)
                self.assertEqual(len(game.choice_options()), 4)
                game.arena_run.bet_offer = kind
                self.press(pygame.K_3)
                self.assertEqual(game.choice, "reward")
                self.assertEqual(game.arena_run.bet.wave, 6)
                self.assertIn("sentinel_crate", game.reward_offers)
                game.elapsed = 20
                game.choose(next(index for index, reward in enumerate(game.reward_offers)
                                 if reward in ARENA_SUPPLIES))
                self.assertEqual(game.arena_run.bet.started_at, 20)
                game.render()
                if kind == "no_overload":
                    game.overload_charge = OVERLOAD_MAX if fail else 0
                    game.overload()
                elif kind == "no_damage":
                    game.hurt(5)
                elif kind == "speed":
                    game.elapsed += BET_TIME_LIMIT + (.01 if fail else 0)
                points = game.score
                game.level.enemies.clear()
                game.update(0)
                self.assertEqual(game.arena_run.bet_outcome, expected)
                self.assertEqual(game.score, points + (BET_POINTS if expected else 0))
                self.assertIsNone(game.arena_run.bet)
                game.update(0)
                self.assertEqual(game.score, points + (BET_POINTS if expected else 0))

    def test_build_bonuses_apply_once_and_record_effective_damage(self):
        game = self.game
        game.start("arena")
        game.apply_arena_reward("dash_pulse")
        game.apply_arena_reward("impact_swap")
        self.assertNotIn("dash_pulse", game.available_arena_upgrades())
        self.assertNotIn("impact_swap", game.available_arena_upgrades())
        self.assertEqual([wave for wave, _ in game.arena_run.history], [1, 2])
        target = Enemy("brute", game.px + 1, game.py, hp=400)
        game.level.enemies = [target]
        game.dash()
        with patch.object(game, "trace_shot", return_value=((1, target), None)):
            game.fire_round(PISTOL)
        self.assertEqual(game.overload_charge, OVERLOAD_PER_HIT + DASH_PULSE_CHARGE)
        self.assertEqual(game.arena_run.activations["dash_pulse"], 1)
        self.assertEqual(game.arena_run.damage[PISTOL], 24)

        game.switch_weapon(1)
        with patch.object(game, "trace_shot", return_value=(None, None)):
            game.fire_round(SHOTGUN)
        self.assertEqual(game.arena_run.activations["impact_swap"], 0)
        with patch.object(game, "trace_shot", return_value=((1, target), None)):
            game.fire_round(SHOTGUN)
        spec = WEAPONS[SHOTGUN]
        charge = spec["damage"] * (1 - 1 / 22) * spec["pellets"]
        self.assertAlmostEqual(game.arena_run.damage[SHOTGUN], charge * 1.25)
        self.assertEqual(game.arena_run.activations["impact_swap"], 1)
        self.assertEqual(game.arena_run.activations["dash_pulse"], 1)

        target.hp = 8
        game.damage_enemy(target, 80, (255, 0, 0), 0, source="overload")
        self.assertEqual(game.arena_run.damage["overload"], 8)
        game.start("arena")
        self.assertFalse(game.arena_run.upgrades)
        self.assertFalse(game.arena_run.history)
        self.assertFalse(game.arena_run.activations)
        self.assertFalse(game.arena_run.damage)

    def test_bet_fails_on_defeat_and_report_opens_from_result(self):
        game = self.game
        game.start("arena")
        self.reach_extraction(5)
        self.press(pygame.K_3)
        game.choose(next(index for index, reward in enumerate(game.reward_offers)
                         if reward in ARENA_SUPPLIES))
        game.hurt(1000)
        self.assertEqual(game.state, "dead")
        self.assertEqual(game.arena_run.bets_failed, 1)
        game.render()
        self.click(ARENA_REPORT_BUTTON.center)
        self.assertEqual(game.state, "arena_report")
        game.render()
        self.press(pygame.K_2)
        self.assertEqual(game.arena_report_tab, 1)
        game.render()
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "dead")

    def test_sentinel_crates_can_equip_both_weapons_in_either_arena(self):
        game = self.game
        game.start()
        game.finish("win")
        campaign_save = game.campaign_path.read_bytes()
        for arena, weapon in enumerate((PULSE_RIFLE, RAM_GAUNTLET)):
            with self.subTest(arena=arena):
                game.start("arena", arena=arena)
                self.assertEqual(game.owned_weapons, STARTER_WEAPONS)
                self.reach_extraction(EXTRACTION_INTERVAL)
                self.press(pygame.K_2)
                self.assertEqual(len(set(game.reward_offers)), 3)
                self.assertTrue(set(ARENA_SUPPLIES) & set(game.reward_offers))
                game.render()
                with patch.object(game.rng, "choice", return_value=weapon) as roll:
                    self.press(pygame.K_1 + game.reward_offers.index("sentinel_crate"))
                    roll.assert_called_once_with(SENTINEL_REWARDS)
                self.assertEqual((game.state, game.wave), ("inventory", EXTRACTION_INTERVAL))
                self.assertEqual(game.inventory_selection, weapon)
                self.assertEqual(game.owned_weapons, (*STARTER_WEAPONS, weapon))
                self.assertEqual(game.level.enemies, [])
                game.render()

                if arena == 0:
                    self.press(pygame.K_1)
                    self.press(pygame.K_RETURN)
                else:
                    self.click(INVENTORY_SLOTS[1].center)
                    self.click(INVENTORY_NEXT_WAVE.center)
                self.assertEqual((game.state, game.wave), ("play", EXTRACTION_INTERVAL + 1))
                self.assertEqual(game.active_weapon, weapon)
                self.assertTrue(game.level.enemies)
                self.press(pygame.K_i)
                self.assertIn(weapon, game.owned_weapons)
                self.press(pygame.K_ESCAPE)
                self.assertEqual((game.state, game.wave), ("play", EXTRACTION_INTERVAL + 1))
                self.assertEqual(game.campaign_path.read_bytes(), campaign_save)

                self.reach_extraction(10)
                self.press(pygame.K_2)
                self.assertNotIn("sentinel_crate", game.reward_offers)
                game.choose(next(i for i, reward in enumerate(game.reward_offers)
                                 if reward in ARENA_SUPPLIES))
                self.reach_extraction(15)
                self.press(pygame.K_2)
                self.assertEqual(len(set(game.reward_offers)), 3)
                self.assertTrue(set(ARENA_SUPPLIES) & set(game.reward_offers))
                game.render()
                other_weapon, = (candidate for candidate in SENTINEL_REWARDS if candidate != weapon)
                self.press(pygame.K_1 + game.reward_offers.index("sentinel_crate"))
                self.assertEqual((game.state, game.wave), ("inventory", 15))
                self.assertEqual(game.owned_weapons, (*STARTER_WEAPONS, weapon, other_weapon))
                self.assertEqual(game.inventory_selection, other_weapon)
                self.assertEqual(game.arena_run.history, [(5, WEAPONS[weapon]["name"]),
                                                          (15, WEAPONS[other_weapon]["name"])])
                game.render()
                self.click(INVENTORY_ROWS[0].center)
                self.click(INVENTORY_ROWS[3].center)
                self.assertEqual(game.inventory_selection, other_weapon)
                self.press(pygame.K_1 + (1 - arena))
                self.press(pygame.K_RETURN)
                self.assertEqual((game.state, game.wave), ("play", 16))
                self.assertEqual(set(game.weapon_slots), set(SENTINEL_REWARDS))
                self.assertEqual(game.campaign_path.read_bytes(), campaign_save)

    def test_skipped_sentinel_crates_return_at_the_next_extraction(self):
        game = self.game
        game.start("arena")
        self.reach_extraction(EXTRACTION_INTERVAL)
        self.press(pygame.K_1)
        self.assertEqual((game.state, game.owned_weapons), ("win", STARTER_WEAPONS))

        game.start("arena")
        self.reach_extraction(EXTRACTION_INTERVAL)
        self.press(pygame.K_2)
        self.assertIn("sentinel_crate", game.reward_offers)
        game.choose(next(i for i, reward in enumerate(game.reward_offers) if reward in ARENA_SUPPLIES))
        self.assertEqual(game.owned_weapons, STARTER_WEAPONS)
        self.reach_extraction(EXTRACTION_INTERVAL * 2)
        self.press(pygame.K_2)
        with patch.object(game.rng, "choice", return_value=RAM_GAUNTLET) as roll:
            self.press(pygame.K_1 + game.reward_offers.index("sentinel_crate"))
            roll.assert_called_once_with(SENTINEL_REWARDS)
        self.press(pygame.K_RETURN)
        self.assertEqual(game.owned_weapons, (*STARTER_WEAPONS, RAM_GAUNTLET))

        self.reach_extraction(15)
        self.press(pygame.K_2)
        self.assertIn("sentinel_crate", game.reward_offers)
        game.choose(next(i for i, reward in enumerate(game.reward_offers) if reward in ARENA_SUPPLIES))
        self.reach_extraction(20)
        self.press(pygame.K_2)
        self.press(pygame.K_1 + game.reward_offers.index("sentinel_crate"))
        self.assertEqual(game.inventory_selection, PULSE_RIFLE)
        self.press(pygame.K_RETURN)
        self.assertEqual(game.owned_weapons, (*STARTER_WEAPONS, RAM_GAUNTLET, PULSE_RIFLE))
        self.reach_extraction(25)
        self.press(pygame.K_2)
        self.assertNotIn("sentinel_crate", game.reward_offers)


if __name__ == "__main__":
    unittest.main()
