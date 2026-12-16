"""Verifica as comportas, a cobertura e a continuação da campanha."""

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

from overshoot.cargo import CargoLevel, SortingLevel, YardLevel
from overshoot.checkpoints import load_checkpoint
from overshoot.config import CYAN, MAGNETIC, PISTOL, PULSE_RIFLE
from overshoot.cooling import CoolingLevel, DRAIN_AMOUNT
from overshoot.game import Game, PAUSE_BACK_BUTTON
from overshoot.records import load_cooling_reward, load_rail_splits
from overshoot.world import Enemy


class CargoTests(unittest.TestCase):
    def new_game(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        game = Game(headless=True, mute=True, seed=21,
                    score_path=Path(folder.name) / "incursion.json")
        self.addCleanup(game.close)
        return game

    def clear_stop(self, game):
        for enemy in game.level.blocking_enemies:
            game.damage_enemy(enemy, 1000, CYAN, 0)
        game.finish_shot(False)

    def test_rail_splits_compare_only_matching_routes_and_save_best(self):
        game = self.new_game()
        for elapsed, previous, stored in ((4, None, 4000), (5, 4000, 4000), (3, 4000, 3000)):
            game.start("stage", 2)
            self.clear_stop(game)
            game.interact()
            game.elapsed = elapsed
            game.update_cargo(2)
            self.assertEqual(game.last_rail_split, (1, elapsed * 1000, previous))
            self.assertEqual(game.rail_records["cargo:0"], stored)
            game.render()

        for branch, expected in (("short", 5000), ("long", 7000)):
            game.start("stage", 4)
            game.level = SortingLevel(branch)
            game.elapsed = expected / 1000
            game.record_rail_split(game.level, 0)
            self.assertEqual(game.last_rail_split, (1, expected, None))
        self.assertEqual(load_rail_splits(game.rail_splits_path),
                         {"cargo:0": 3000, "sorting-short:0": 5000, "sorting-long:0": 7000})

    def test_cart_blocks_sight_and_opens_a_route_after_each_trip(self):
        level = CargoLevel()
        self.assertFalse(level.line_of_sight(14.5, 21, 14.5, 18))
        self.assertFalse(level.can_stand(14.5, 19.5, .2))
        first_sector = level.flow_field(*level.spawn[:2])
        self.assertNotIn((14, 2), first_sector)

        self.assertFalse(level.dispatch())
        for guard in level.blocking_enemies:
            self.assertIn((int(guard.x), int(guard.y)), first_sector)
            guard.hp = 0
        self.assertTrue(level.dispatch())
        self.assertFalse(level.dispatch())
        self.assertFalse(level.advance(.3, [(14.5, 18.5, .2)]))
        self.assertEqual(level.cart_cell, level.stops[0])
        self.assertTrue(level.cart_blocked)

        self.assertTrue(level.advance(2, [(10.5, 15.5, .2)]))
        self.assertEqual(level.cart_cell, level.stops[1])
        self.assertFalse(level.cart_blocked)
        self.assertEqual(level.tile(10, 15), "0")
        self.assertTrue(level.advance(0, []))
        self.assertEqual([level.tile(x, 15) for x in (10, 14, 18)], ["X", "X", "0"])
        first_route = level.flow_field(*level.spawn[:2])
        self.assertIn((14, 12), first_route)
        self.assertNotIn((14, 2), first_route)

        self.assertFalse(level.dispatch())
        for guard in level.blocking_enemies:
            self.assertIn((int(guard.x), int(guard.y)), first_route)
            guard.hp = 0
        self.assertTrue(level.dispatch())
        self.assertTrue(level.advance(2, []))
        self.assertTrue(level.delivered)
        self.assertFalse(level.dispatch())
        self.assertEqual([level.tile(x, 9) for x in (10, 14, 18)], ["0", "X", "X"])
        self.assertIn((14, 2), level.flow_field(*level.spawn[:2]))

    def test_campaign_transfers_equipment_and_resets_cart_on_retry(self):
        game = self.new_game()
        game.start(stage=1)
        game.health, game.shells, game.weapon = 63, 19, 1
        game.mod, game.overload_charge, game.overload_variant = "impact", 32, "onda"
        game.finish("win")
        self.assertEqual(load_checkpoint(game.campaign_path).point, "cargo")
        game.confirm_menu()
        self.assertEqual((game.state, game.stage, game.health, game.shells, game.weapon),
                         ("play", 2, 63, 19, 1))
        self.assertEqual((game.mod, game.overload_charge, game.overload_variant), ("impact", 32, "onda"))
        self.assertEqual(game.interaction()[0], "locked_cart")
        self.clear_stop(game)
        game.interact()
        game.update_cargo(2)
        self.assertEqual(game.level.stop, 1)
        game.hurt(1000)
        self.assertEqual(game.state, "dead")
        game.retry()
        self.assertEqual((game.state, game.stage, game.level.stop, game.health, game.shells),
                         ("play", 2, 0, 63, 19))
        game.back_to_menu()
        game.checkpoint = load_checkpoint(game.campaign_path)
        game.confirm_menu()
        self.assertEqual((game.px, game.py, game.angle), CargoLevel.spawn)

        game.px, game.py = game.level.exit
        self.assertEqual(game.interaction()[0], "locked_exit")
        game.update(0)
        self.assertEqual(game.state, "play")
        for _ in range(2):
            cart_x, cart_y = game.level.cart_cell
            game.px, game.py, game.angle = cart_x + .5, cart_y + 1.5, -math.pi / 2
            self.assertTrue(game.level.can_stand(game.px, game.py, .2))
            self.assertEqual(game.interaction()[0], "locked_cart")
            game.interact()
            self.assertIsNone(game.level.cart_target)
            first_guard = game.level.blocking_enemies[0]
            game.damage_enemy(first_guard, 1000, CYAN, 0)
            game.finish_shot(False)
            self.assertEqual(game.interaction()[0], "locked_cart")
            self.clear_stop(game)
            self.assertEqual(game.interaction()[0], "cart")
            game.interact()
            game.update_cargo(2)
        game.px, game.py = game.level.exit
        self.assertTrue(game.level.delivered)
        for guard in game.level.blocking_enemies[:-1]:
            game.damage_enemy(guard, 1000, CYAN, 0)
        game.finish_shot(False)
        self.assertEqual(game.kills, 7)
        self.assertEqual(game.interaction()[0], "locked_exit")
        game.interact()
        game.update(0)
        self.assertEqual(game.state, "play")
        self.assertEqual(load_checkpoint(game.campaign_path).point, "cargo")
        self.clear_stop(game)
        self.assertEqual(game.interaction()[0], "exit")
        game.update(0)
        self.assertEqual(game.state, "win")
        self.assertEqual(game.kills, 8)
        self.assertEqual(load_checkpoint(game.campaign_path).point, "yard")
        game.confirm_menu()
        self.assertEqual((game.state, game.stage, game.shells), ("play", 3, 19))
        self.assertEqual((game.px, game.py, game.angle), YardLevel.spawn)
        game.back_to_menu()
        game.checkpoint = load_checkpoint(game.campaign_path)
        game.confirm_menu()
        self.assertEqual((game.stage, game.level.stop, game.mod), (3, 0, "impact"))

    def test_yard_enemies_block_all_dispatches_and_the_platform(self):
        game = self.new_game()
        game.start(stage=2)
        game.finish("win")
        game.confirm_menu()
        level = game.level
        for index, trip in enumerate(level.trips):
            x, y = level.cart_cell
            game.px, game.py, game.angle = x + .5, y + 1.5, -math.pi / 2
            self.assertEqual(game.interaction()[0], "locked_cart")
            game.interact()
            self.assertIsNone(level.cart_target)
            self.assertTrue(all(level.tile(*gate) == "X" for gate in trip.gates))

            for enemy in level.blocking_enemies:
                self.assertEqual(game.interaction()[0], "locked_cart")
                if enemy.kind == "shield":
                    enemy.shield_angle = math.atan2(enemy.y - game.py, enemy.x - game.px)
                game.damage_enemy(enemy, 1000, CYAN, 0)
                game.finish_shot(False)
            self.assertEqual(game.interaction()[0], "cart")
            game.interact()
            game.update_cargo(10)
            self.assertEqual(level.stop, index + 1)

        self.assertTrue(level.delivered)
        game.px, game.py = game.level.exit
        self.assertEqual(game.interaction()[0], "locked_exit")
        game.interact()
        game.update(0)
        self.assertEqual(game.state, "play")
        self.assertEqual(load_checkpoint(game.campaign_path).point, "yard")

        final_guard, = level.blocking_enemies
        game.damage_enemy(final_guard, 1000, CYAN, 0)
        game.finish_shot(False)
        self.assertEqual(game.interaction()[0], "exit")
        game.update(0)
        self.assertEqual(game.state, "win")
        self.assertEqual(game.kills, 11)
        self.assertEqual(load_checkpoint(game.campaign_path).point, "sorting")
        game.confirm_menu()
        self.assertIsInstance(game.level, SortingLevel)
        self.assertEqual(game.state, "play")

    def test_yard_cart_turns_and_all_sections_have_a_lateral_route(self):
        level = YardLevel()
        exit_cell = tuple(map(int, level.exit))
        self.assertNotIn(exit_cell, level.flow_field(*level.spawn[:2]))
        for index, trip in enumerate(level.trips):
            self.assertFalse(level.dispatch())
            reachable = level.flow_field(*level.spawn[:2])
            for enemy in level.blocking_enemies:
                self.assertIn((int(enemy.x), int(enemy.y)), reachable)
                enemy.hp = 0
            self.assertTrue(level.dispatch())
            for expected in level.rail_steps[index]:
                x, y = level.cart_cell
                self.assertEqual(abs(x - expected[0]) + abs(y - expected[1]), 1)
                self.assertEqual(level.tile(*expected), "0")
                self.assertTrue(level.advance(level.step_seconds, []))
                self.assertEqual(level.cart_cell, expected)
            self.assertEqual(level.stop, index + 1)
            reachable = level.flow_field(*level.spawn[:2])
            self.assertTrue(set(trip.bypass).issubset(reachable))
            self.assertEqual(exit_cell in reachable, level.delivered)

    def test_optional_workshop_rejoins_yard_and_locker_opens_only_once(self):
        game = self.new_game()
        game.start("stage", 3)
        level = game.level
        def clear_stop():
            for enemy in level.blocking_enemies:
                enemy.hp = 0
            game.finish_shot(False)

        locker = tuple(map(int, level.workshop_locker))
        clear_stop()
        self.assertTrue(level.dispatch())
        level.advance(20, [])
        self.assertNotIn(locker, level.flow_field(*level.spawn[:2]))
        game.px, game.py = level.workshop_switch
        game.interact()
        self.assertTrue(level.workshop_selected)
        self.assertFalse(level.dispatch())
        clear_stop()
        self.assertTrue(level.dispatch())
        for cell in level.rail_steps[1]:
            self.assertEqual(level.tile(*cell), "0")
            level.advance(level.step_seconds, [])
        self.assertEqual(level.cart_cell, (29, 20))
        self.assertIn(locker, level.flow_field(*level.spawn[:2]))
        game.px, game.py = level.workshop_locker
        game.interact()
        self.assertFalse(level.workshop_looted)
        self.assertIsNone(game.weapon_mod(PULSE_RIFLE))
        self.assertFalse(level.dispatch())
        clear_stop()
        before = len(level.pickups)
        game.interact()
        game.interact()
        self.assertTrue(level.workshop_looted)
        self.assertEqual(len(level.pickups), before + 2)
        self.assertEqual(game.weapon_mod(PULSE_RIFLE), "pulse_marker")
        restored = Game(headless=True, mute=True, score_path=game.score_path)
        self.addCleanup(restored.close)
        restored.start("stage", 3)
        self.assertEqual(restored.weapon_mod(PULSE_RIFLE), "pulse_marker")
        restored.start("arena")
        self.assertIsNone(restored.weapon_mod(PULSE_RIFLE))
        game.render()
        while not level.delivered:
            clear_stop()
            self.assertTrue(level.dispatch())
            for cell in level.rail_steps[level.stop]:
                self.assertEqual(level.tile(*cell), "0")
                level.advance(level.step_seconds, [])
        clear_stop()
        self.assertTrue(level.can_extract)
        self.assertIn(tuple(map(int, level.exit)), level.flow_field(*level.workshop_locker))

    def test_ambush_opens_once_in_motion_and_shield_can_be_flanked(self):
        game = self.new_game()
        game.start("stage", 3)
        level = game.level
        for guard in level.blocking_enemies:
            guard.hp = 0
        game.finish_shot(False)
        self.assertEqual(level.tile(2, 16), "X")
        self.assertTrue(level.dispatch())
        for _ in range(3):
            game.update_cargo(level.step_seconds)
        self.assertEqual(level.cart_cell, (4, 16))
        self.assertIsNotNone(level.cart_target)
        self.assertEqual(level.tile(2, 16), "0")
        shield, = (enemy for enemy in level.enemies if enemy.kind == "shield")
        game.px, game.py = shield.x + 1, shield.y
        self.assertEqual(game.damage_enemy(shield, 30, CYAN, 0), 0)
        game.px, game.py = shield.x, shield.y + 1
        self.assertEqual(game.damage_enemy(shield, 30, CYAN, 0), 30)
        game.render()
        game.update_cargo(10)
        self.assertEqual(level.stop, 1)
        self.assertIn(shield, level.blocking_enemies)
        self.assertEqual(sum(enemy.kind == "shield" for enemy in level.enemies), 1)

    def test_pause_can_return_to_menu_with_mac_key_or_button(self):
        game = self.new_game()
        for event in (pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE),
                      pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DELETE),
                      pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1)):
            game.start(stage=3)
            game.pause()
            with patch.object(game, "virtual_mouse", return_value=PAUSE_BACK_BUTTON.center):
                game.render()
                pygame.event.post(event)
                game.events()
            self.assertEqual(game.state, "exit_confirm")
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_s))
            game.events()
            self.assertEqual(game.state, "menu")

    def test_sorting_branches_open_through_switch_and_complete(self):
        game = self.new_game()
        for index in range(2):
            game.start("stage", 4)
            self.assertFalse(game.level.dispatch())
            game.px, game.py = game.level.switch
            game.interact()
            self.assertEqual(game.choice, "rail_route")
            game.render()
            game.choose(index)
            level = game.level
            self.assertEqual(level.branch, SortingLevel.routes[index])
            for trip in level.trips:
                reachable = level.flow_field(*level.spawn[:2])
                self.assertTrue(level.blocking_enemies)
                for enemy in level.blocking_enemies:
                    self.assertIn((int(enemy.x), int(enemy.y)), reachable)
                    enemy.hp = 0
                self.assertTrue(level.dispatch())
                level.advance(20, [])
                self.assertTrue(set(trip.bypass).issubset(level.flow_field(*level.spawn[:2])))
            for enemy in level.blocking_enemies:
                enemy.hp = 0
            game.update_cargo(0)
            self.assertTrue(level.arena_open)
            self.assertFalse(level.can_extract)
            game.render()

    def test_machinist_checkpoint_and_receiver_allow_pistol_completion(self):
        game = self.new_game()
        game.start(stage=4)
        game.level = SortingLevel("long")
        level = game.level
        level.open_maintenance()
        taken = level.pickups[-1]
        taken.taken = True
        for trip in level.trips:
            for enemy in level.blocking_enemies:
                enemy.hp = 0
            self.assertTrue(level.dispatch())
            level.advance(20, [])
        for enemy in level.blocking_enemies:
            enemy.hp = 0
        game.finish_shot(False)
        game.px, game.py, game.angle = level.boss_entry
        game.update_cargo(0)
        self.assertEqual(load_checkpoint(game.campaign_path).point, "machinist")
        game.hurt(1000)
        game.retry()
        level = game.level
        boss = level.machinist
        self.assertEqual(level.branch, "long")
        self.assertEqual(level.data_status, "done")
        self.assertEqual(level.tile(*level.maintenance_door), "0")
        self.assertNotIn((taken.x, taken.y), [(item.x, item.y) for item in level.pickups])
        self.assertTrue(level.delivered)
        self.assertEqual(len(level.enemies), 1)
        self.assertEqual(game.damage_enemy(boss, 24, CYAN, 0), 0)
        for _ in range(2):
            game.px, game.py = 20.5, 2.5
            boss.update(game, boss.timer)
            self.assertEqual(boss.pattern, "aim_volley")
            game.render()
            boss.update(game, boss.timer)
            game.px, game.py, game.angle = 19.5, 6.5, 0
            game.update_projectiles(1.1)
            self.assertTrue(boss.exposed)
            for _ in range(8):
                game.fire_round(0)
                boss.update(game, .28)
            boss.update(game, boss.timer)
        self.assertTrue(level.can_extract)
        game.px, game.py = level.exit
        game.interact()
        self.assertEqual(game.state, "win")

    def test_data_cargo_can_be_dropped_and_retries_after_sabotage(self):
        game = self.new_game()
        game.start("stage", 4)
        game.level = SortingLevel("short")
        level = game.level
        game.px, game.py = level.data_position
        game.interact()
        self.assertTrue(game.carrying_data)
        game.shoot()
        self.assertEqual(game.shots_fired, 0)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_g))
        game.events()
        self.assertFalse(game.carrying_data)
        self.assertEqual(level.data_position, (game.px, game.py))
        game.interact()
        game.px, game.py = level.data_terminal
        game.interact()
        saboteur, = [enemy for enemy in level.enemies if enemy.kind == "saboteur"]
        for _ in range(100):
            game.update_saboteur(saboteur, .05)
            game.update_data_transfer(.05)
            if level.data_status != "upload":
                break
        self.assertEqual(level.data_status, "interrupted")
        self.assertEqual(level.tile(*level.maintenance_door), "X")
        game.damage_enemy(saboteur, saboteur.hp, CYAN, 0)
        game.finish_shot(False)
        game.interact()
        game.update_data_transfer(6)
        self.assertEqual(level.data_status, "done")
        self.assertEqual(level.tile(*level.maintenance_door), "0")
        self.assertTrue(any(item.kind == "health" for item in level.pickups))
        game.render()

    def test_return_can_finish_without_collecting_the_launcher(self):
        game = self.new_game()
        game.start()
        game.start(stage=4)
        game.finish("win")
        game.confirm_menu()
        self.assertEqual((game.mode, game.stage), ("campaign", 5))
        level = game.level
        reachable = level.flow_field(*level.spawn[:2])
        self.assertIn(tuple(map(int, level.exit)), reachable)
        for enemy in level.enemies:
            self.assertIn((int(enemy.x), int(enemy.y)), reachable)
        game.px, game.py, game.angle = 9.5, 20.5, 0
        game.interact()
        self.assertFalse(level.secret_open)
        game.px, game.py = level.clue
        game.interact()
        self.assertTrue(level.clue_read)
        game.px, game.py, game.angle = 9.5, 20.5, 0
        game.interact()
        self.assertTrue(level.secret_open)
        for enemy in level.enemies:
            enemy.hp = 0
        game.kills = level.total_enemies
        game.finish_shot(False)
        game.px, game.py = level.exit
        game.interact()
        self.assertEqual(game.state, "win")
        self.assertFalse(game.magnetic_claimed)
        self.assertEqual(load_checkpoint(game.campaign_path).point, "cooling")
        game.render()
        game.confirm_menu()
        self.assertIsInstance(game.level, CoolingLevel)

    def test_cooling_valves_open_two_routes_and_gate_extraction(self):
        game = self.new_game()
        game.start("stage", 6)
        level = game.level
        exit_cell = tuple(map(int, level.exit))
        self.assertNotIn(exit_cell, level.flow_field(*level.spawn[:2]))
        for index, valve in enumerate(level.valves):
            game.px, game.py = valve
            game.interact()
            self.assertEqual(level.drained, index + 1)
            self.assertTrue(all(level.tile(*cell) == "0" for cell in level.flooded_gates[index]))
            game.render()
        self.assertIn(exit_cell, level.flow_field(*level.spawn[:2]))
        game.px, game.py = level.exit
        game.interact()
        self.assertEqual(game.state, "play")
        for enemy in level.enemies:
            game.damage_enemy(enemy, 1000, CYAN, 0)
        game.finish_shot(False)
        game.interact()
        self.assertEqual(game.state, "play")
        game.update(0)
        self.assertIsNotNone(level.guardian)
        self.assertFalse(level.can_extract)
        self.assertIsNone(load_checkpoint(game.campaign_path))

    def test_guardian_alternates_vents_and_has_a_campaign_checkpoint(self):
        game = self.new_game()
        game.start(stage=6)
        level = game.level
        for valve in level.valves:
            game.px, game.py = valve
            game.interact()
        game.px, game.py, game.angle = level.boss_entry
        for enemy in level.enemies:
            game.damage_enemy(enemy, 1000, CYAN, 0)
        game.finish_shot(False)
        game.update(0)
        self.assertEqual(load_checkpoint(game.campaign_path).point, "guardian")
        game.hurt(1000)
        game.retry()
        level = game.level
        boss = level.guardian
        self.assertEqual(level.drained, 2)
        self.assertEqual(game.damage_enemy(boss, 100, CYAN, 0), 0)
        self.assertEqual(len(level.enemies), 1)

        for side in (0, 1):
            game.px, game.py = level.active_vent
            self.assertEqual(boss.vent_side, side)
            game.interact()
            self.assertFalse(boss.exposed)
            game.update_enemies(1.5)
            self.assertTrue(boss.pressurized)
            game.render()
            game.interact()
            self.assertTrue(boss.exposed)
            game.damage_enemy(boss, 90, CYAN, 0)
            game.update_enemies(4)
        self.assertFalse(game.cooling_reward)
        game.px, game.py = level.active_vent
        game.update_enemies(1.5)
        game.interact()
        self.assertTrue(boss.exposed)
        game.damage_enemy(boss, 200, CYAN, 0)
        game.finish_shot(False)
        self.assertTrue(load_cooling_reward(game.cooling_reward_path))
        self.assertEqual(game.weapon_mod(MAGNETIC), "reinforced_magnet")
        game.px, game.py = level.exit
        game.interact()
        self.assertEqual(game.state, "win")

    def test_drainer_loses_link_on_cover_and_becomes_vulnerable(self):
        game = self.new_game()
        game.start("stage", 6)
        game.px, game.py = 14.5, 19.5
        enemy = Enemy("drainer", 13.5, 17.5, cooldown=0)
        game.level.enemies = [enemy]
        game.overload_charge = 60
        game.update_enemies(.1)
        self.assertGreater(enemy.attack, 0)
        self.assertEqual(game.overload_charge, 60)
        game.update_enemies(.7)
        self.assertGreater(enemy.charge, 0)
        game.update_enemies(.36)
        self.assertEqual(game.overload_charge, 60 - DRAIN_AMOUNT)
        game.level.grid[18][14] = "H"
        game.update_enemies(.36)
        self.assertEqual(game.overload_charge, 60 - DRAIN_AMOUNT)
        self.assertGreater(enemy.drain_recovery, 0)
        self.assertEqual(game.damage_enemy(enemy, 20, CYAN, 0), 25)
        game.render()

    def test_magnetic_pickup_and_equipment_survive_campaign_resume(self):
        game = self.new_game()
        game.start(stage=4)
        game.sentinel_reward = PULSE_RIFLE
        game.reward_claimed = True
        game.weapon_slots[1] = PULSE_RIFLE
        game.finish("win")
        self.assertEqual(load_checkpoint(game.campaign_path).point, "return")
        game.confirm_menu()
        self.assertEqual(game.weapon_slots, [PISTOL, PULSE_RIFLE])
        level = game.level
        self.assertTrue(all(level.tile(*cell) == "D" for cell in level.workshop_doors))
        self.assertIsNone(game.magnetic_case_position)
        game.px, game.py = level.clue
        game.interact()
        self.assertTrue(all(level.tile(*cell) == "0" for cell in level.workshop_doors))
        room = tuple(map(int, level.magnetic_case))
        self.assertIn(room, level.flow_field(21.5, 2.5))
        self.assertIn(room, level.flow_field(18.5, 4.5))
        game.render()
        game.draw_map()

        game.px, game.py = level.magnetic_case
        game.interact()
        self.assertEqual((game.state, game.inventory_selection), ("inventory", MAGNETIC))
        self.assertEqual(len(game.owned_weapons), 4)
        game.inventory_key(pygame.K_1)
        game.close_inventory()
        game.interact()
        self.assertEqual((game.state, game.owned_weapons.count(MAGNETIC)), ("play", 1))
        saved = load_checkpoint(game.campaign_path)
        self.assertTrue(saved.magnetic_claimed)
        self.assertEqual(saved.weapon_slots, (MAGNETIC, PULSE_RIFLE))

        game.cooling_reward = True
        game.cycle_magnetic_mod()
        self.assertEqual(load_checkpoint(game.campaign_path).magnetic_mod, "double_charge")
        game.back_to_menu()
        game.checkpoint = load_checkpoint(game.campaign_path)
        game.confirm_menu()
        self.assertEqual((game.stage, game.active_weapon), (5, MAGNETIC))
        self.assertEqual(game.weapon_mod(MAGNETIC), "double_charge")
        self.assertIsNone(game.magnetic_case_position)
        self.assertTrue(all(game.level.tile(*cell) == "0" for cell in level.workshop_doors))
        game.hurt(1000)
        game.retry()
        self.assertEqual((game.stage, game.active_weapon), (5, MAGNETIC))
        game.finish("win")
        game.confirm_menu()
        self.assertEqual((game.stage, game.active_weapon), (6, MAGNETIC))
        self.assertEqual(load_checkpoint(game.campaign_path).weapon_slots, (MAGNETIC, PULSE_RIFLE))

    def test_digger_warns_and_can_be_dodged_before_recovery(self):
        game = self.new_game()
        game.start("stage", 5)
        game.px, game.py, game.angle = 24.5, 6.5, 0
        enemy = Enemy("digger", 21.5, 6.5, cooldown=0)
        game.level.enemies = [enemy]
        self.assertTrue(game.update_digger(enemy, .05, 3, True))
        self.assertEqual(enemy.burrow_target, (24.5, 6.5))
        self.assertEqual(game.damage_enemy(enemy, 24, CYAN, 0), 0)
        game.render()
        game.px, game.py = 24.5, 8.5
        game.update_digger(enemy, 1, 3, True)
        self.assertEqual((enemy.x, enemy.y), (24.5, 6.5))
        self.assertEqual(game.health, 100)
        self.assertGreater(enemy.burrow_recovery, 0)
        self.assertEqual(game.damage_enemy(enemy, 24, CYAN, 0), 30)

    def test_amplifier_boost_ends_when_it_dies_or_a_wall_blocks_the_link(self):
        game = self.new_game()
        game.start("stage", 4)
        source = Enemy("amplifier", 14.5, 20.5)
        ally = Enemy("runner", 12.5, 20.5)
        game.level.enemies = [source, ally]
        game.update_enemies(.25)
        self.assertAlmostEqual(ally.cooldown, .4)
        self.assertIs(source.link, ally)
        game.level.grid[20][13] = "1"
        game.update_enemies(.1)
        self.assertIsNone(source.link)
        self.assertAlmostEqual(ally.cooldown, .3)
        game.level.grid[20][13] = "0"
        source.hp = 0
        game.finish_shot(False)
        game.update_enemies(.15)
        self.assertAlmostEqual(ally.cooldown, .15)

    def test_flanker_moves_off_axis_then_fires(self):
        game = self.new_game()
        game.start(stage=2)
        game.px, game.py, game.angle = 12.5, 20.5, -math.pi / 2
        flanker = Enemy("flanker", 12.5, 17.5, cooldown=0)
        game.level.enemies = [flanker]
        game.update_enemies(.2)
        self.assertGreater(abs(flanker.x - 12.5), .1)
        self.assertEqual(game.projectiles, [])

        game.angle += math.pi
        game.update_enemies(.2)
        self.assertEqual([shot.appearance for shot in game.projectiles], ["plasma"])
        game.render()


if __name__ == "__main__":
    unittest.main()
