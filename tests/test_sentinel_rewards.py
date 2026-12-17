"""Exercita o baú, as duas armas da Sentinela e o inventário da campanha."""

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

from overshoot.checkpoints import load_checkpoint
from overshoot.config import (DISC, OVERLOAD_PER_HIT, PISTOL, PULSE, PULSE_RIFLE, RAM_GAUNTLET,
                              SENTINEL_REWARDS, SHOTGUN, STARTER_WEAPONS, WEAPONS)
from overshoot.game import Game
from overshoot.world import Enemy, Projectile


class SentinelRewardTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.score_path = Path(folder.name) / "incursion.json"
        self.game = Game(headless=True, mute=True, seed=42, score_path=self.score_path)
        self.addCleanup(lambda: self.game.close())

    def press(self, key):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        self.game.events()

    def defeat_sentinel(self, reward):
        game = self.game
        game.start(stage=1)
        game.level.set_power("lights", [])
        game.level.enemies.clear()
        game.level.open_gate()
        game.px, game.py, game.angle = game.level.arena_entry
        self.assertIsNone(game.reward_chest_position)
        game.update(1 / 60)
        sentinel = game.level.sentinel
        sentinel.pattern = "exposed"
        with patch.object(game.rng, "choice", return_value=reward) as roll:
            game.damage_enemy(sentinel, 1000, PULSE, 0)
            game.finish_shot(False)
        roll.assert_called_once_with(SENTINEL_REWARDS)

    def test_both_rewards_can_be_collected_and_equipped_in_either_slot(self):
        game = self.game
        for reward, slot in ((PULSE_RIFLE, 0), (RAM_GAUNTLET, 1)):
            with self.subTest(reward=reward):
                self.defeat_sentinel(reward)
                self.assertEqual(game.owned_weapons, STARTER_WEAPONS)
                game.back_to_menu()
                with patch.object(game.rng, "choice") as roll:
                    game.confirm_menu()
                roll.assert_not_called()
                self.assertEqual(game.sentinel_reward, reward)

                game.px, game.py = game.level.reward_chest
                self.press(pygame.K_e)
                self.assertEqual((game.state, game.inventory_selection), ("inventory", reward))
                self.assertIn(reward, game.owned_weapons)
                self.assertIsNone(game.reward_chest_position)
                self.press(pygame.K_1 + slot)
                self.assertEqual(game.active_weapon, reward)
                self.assertIn(STARTER_WEAPONS[slot], game.owned_weapons)
                game.render()
                self.press(pygame.K_ESCAPE)
                game.render()
                self.assertEqual(game.interaction()[0], None)
                game.px, game.py = game.level.shutdown_console
                game.interact()
                game.px, game.py = game.level.exit
                game.update(0)
                self.assertEqual((game.state, game.checkpoint.point), ("win", "cargo"))

                game.back_to_menu()
                game.confirm_menu()
                self.assertEqual((game.stage, game.active_weapon), (2, reward))
                saved = load_checkpoint(game.campaign_path)
                self.assertEqual(saved.weapon_slots, tuple(game.weapon_slots))
                self.assertTrue(saved.reward_claimed)
                self.press(pygame.K_i)
                self.press(pygame.K_DOWN)
                if slot == 1:
                    self.press(pygame.K_DOWN)
                self.press(pygame.K_1 + slot)
                self.assertEqual(game.active_weapon, STARTER_WEAPONS[slot])
                self.assertEqual(load_checkpoint(game.campaign_path).weapon_slots, STARTER_WEAPONS)
                self.assertIn(reward, game.owned_weapons)

    def test_checkpoint_before_update_can_still_claim_the_reward(self):
        game = self.game
        self.defeat_sentinel(PULSE_RIFLE)
        data = json.loads(game.campaign_path.read_text(encoding="utf-8"))
        for key in ("weapon_slots", "sentinel_reward", "reward_claimed"):
            del data[key]
        game.campaign_path.write_text(json.dumps(data), encoding="utf-8")

        game.close()
        self.game = game = Game(headless=True, mute=True, seed=42, score_path=self.score_path)
        self.assertEqual(game.checkpoint.weapon_slots, STARTER_WEAPONS)
        with patch.object(game.rng, "choice", return_value=RAM_GAUNTLET) as roll:
            game.confirm_menu()
        roll.assert_called_once_with(SENTINEL_REWARDS)
        self.assertEqual(game.reward_chest_position, game.level.reward_chest)
        self.assertEqual(load_checkpoint(game.campaign_path).sentinel_reward, RAM_GAUNTLET)

    def start_with_weapon(self, reward):
        game = self.game
        game.start()
        game.sentinel_reward = reward
        game.reward_claimed = True
        game.weapon_slots = [reward, SHOTGUN]
        game.px, game.py, game.angle = 5.5, 20.5, 0
        game.level.carve(4, 18, 11, 22)
        return game

    def test_second_click_brakes_lunge_but_holding_fire_does_not(self):
        game = self.start_with_weapon(RAM_GAUNTLET)
        game.mod = "impact_brake"
        target = Enemy("brute", 5.8, 21.65)
        game.level.enemies = [target]
        game.fire_held = True
        game.shoot()
        game.update(.025)
        self.assertGreater(game.lunge_time, 0)
        x = game.px
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
        game.events()
        game.update(.025)
        self.assertEqual(game.lunge_time, 0)
        self.assertEqual(game.px, x)
        self.assertEqual(target.hp, 160)
        self.assertEqual((game.shots_hit, game.shots_fired), (1, 1))

    def test_recoil_jump_moves_once_and_stops_before_a_wall(self):
        game = self.start_with_weapon(PULSE_RIFLE)
        game.switch_weapon(1)
        game.mod = "recoil_jump"
        game.level.enemies = [Enemy("brute", 6.8, 20.5, hp=450)]
        game.cooldown = 0
        game.shoot()
        self.assertAlmostEqual(game.px, 5.5 - .96)
        self.assertEqual(game.dash_cooldown, 0)
        game.px = 5.5
        game.level.grid[20][4] = "1"
        game.cooldown = 0
        game.shoot()
        self.assertGreaterEqual(game.px, 5.2)
        before = game.px
        game.level.enemies.clear()
        game.cooldown = 0
        game.shoot()
        self.assertEqual(game.px, before)

    def test_disc_hits_twice_returns_to_moving_player_and_counts_one_throw(self):
        game = self.start_with_weapon(PULSE_RIFLE)
        game.pulse_marker_unlocked = True
        game.contract_progress = game.contract_progress._replace(active=("disc_loop", "scatter_pair", "brute_feud"))
        game.open_inventory(DISC)
        game.equip_inventory_weapon(0)
        game.close_inventory()
        game.cooldown = 0
        target = Enemy("brute", 7, 20.5)
        game.level.enemies = [target]
        game.shoot()
        disc = game.disc
        for _ in range(24):
            disc.advance(game, .05)
            if disc.returning:
                break
        self.assertTrue(disc.returning)
        self.assertEqual(target.hp, 190 - WEAPONS[DISC]["damage"])
        game.px += .2
        for _ in range(120):
            if not disc.advance(game, .05):
                break
        self.assertLess(abs(disc.x - game.px), .22)
        self.assertEqual(target.hp, 190 - 2 * WEAPONS[DISC]["damage"])
        self.assertIn("disc_loop", game.contract_badges)
        self.assertEqual((game.shots_fired, game.shots_hit), (1, 1))

    def test_two_targets_on_one_shell_complete_the_active_contract_once(self):
        game = self.start_with_weapon(PULSE_RIFLE)
        game.contract_progress = game.contract_progress._replace(active=("scatter_pair", "brute_feud", "disc_loop"))
        game.switch_weapon(1)
        first, second = Enemy("brute", 7, 20, hp=500), Enemy("brute", 7, 21, hp=500)
        game.level.enemies = [first, second]
        for _ in range(2):
            game.cooldown = 0
            pellets = [((2, first), None)] * 4 + [((2, second), None)] * 3
            with patch.object(game, "trace_shot", side_effect=pellets):
                game.shoot()
        self.assertEqual(game.score, 350)
        self.assertIn("scatter_pair", game.contract_badges)

    def test_spitter_can_provoke_a_brute_and_take_its_retaliation(self):
        game = self.start_with_weapon(PULSE_RIFLE)
        game.contract_progress = game.contract_progress._replace(active=("disc_loop", "scatter_pair", "brute_feud"))
        brute, spitter = Enemy("brute", 6.5, 20.5), Enemy("spitter", 7.1, 20.5)
        game.level.enemies = [brute, spitter]
        game.projectiles = [Projectile(7, 20.5, -2.8, 0, 12, owner=spitter)]
        game.update_projectiles(.25)
        self.assertIs(brute.rival, spitter)
        brute.cooldown = 0
        hp = spitter.hp
        game.update_enemies(.02)
        self.assertLess(spitter.hp, hp)
        self.assertIn("brute_feud", game.contract_badges)
        self.assertEqual(game.health, 100)
        game.elapsed += 5
        game.update_enemies(.01)
        self.assertIsNone(brute.rival)

    def test_rifle_fires_three_timed_pulses_and_charges_once(self):
        game = self.start_with_weapon(PULSE_RIFLE)
        enemy = Enemy("brute", 7.5, 20.5, hp=150)
        game.level.enemies = [enemy]
        game.shoot()
        self.assertEqual((game.shots_fired, game.burst_remaining), (1, 2))
        game.update_burst(.08)
        self.assertEqual(game.shots_fired, 1)
        game.update_burst(.12)
        self.assertEqual((game.shots_fired, game.shots_hit, game.burst_remaining), (3, 3, 0))
        self.assertEqual(enemy.hp, 150 - 3 * WEAPONS[PULSE_RIFLE]["damage"])
        self.assertEqual(game.overload_charge, OVERLOAD_PER_HIT)
        self.assertEqual(game.shells, 12)

        game.cooldown = 0
        game.shoot()
        game.switch_weapon(1)
        game.update_burst(.2)
        self.assertEqual(game.shots_fired, 4)

    def test_full_burst_marks_and_only_one_shotgun_pellet_spends_it(self):
        game = self.start_with_weapon(PULSE_RIFLE)
        game.pulse_marker_unlocked = True
        enemy = Enemy("brute", 7.5, 20.5, hp=500)
        game.level.enemies = [enemy]
        game.shoot()
        self.assertEqual(enemy.marked_until, 0)
        game.update_burst(.2)
        self.assertEqual(enemy.marked_until, game.elapsed + 4)
        game.render()
        self.assertEqual(game.damage_enemy(enemy, 10, PULSE, 0, source="overload"), 10)
        self.assertEqual(game.damage_enemy(enemy, 10, PULSE, 0, source=PULSE_RIFLE), 10)
        game.switch_weapon(1)
        with patch.object(game.rng, "uniform", return_value=0):
            before = enemy.hp
            game.cooldown = 0
            game.shoot()
            after = enemy.hp
            enemy.x, enemy.y = 7.5, 20.5  # Mesmo alcance após o recuo da escopeta.
            self.assertEqual(enemy.marked_until, 0)
            game.cooldown = 0
            game.shoot()
        self.assertAlmostEqual(before - after, after - enemy.hp + 25)

    def test_marker_requires_one_target_and_expires_in_game_time(self):
        game = self.start_with_weapon(PULSE_RIFLE)
        game.pulse_marker_unlocked = True
        first = Enemy("brute", 7.5, 20.5)
        other = Enemy("brute", 9.5, 20.5)
        game.level.enemies = [first, other]
        for middle in (((2, other), None), (None, None)):
            game.cooldown = 0
            with patch.object(game, "trace_shot", side_effect=[((2, first), None), middle, ((2, first), None)]):
                game.shoot()
                game.update_burst(.2)
            self.assertEqual((first.marked_until, other.marked_until), (0, 0))
        game.cooldown = 0
        game.shoot()
        game.update_burst(.2)
        self.assertGreater(first.marked_until, game.elapsed)
        game.elapsed += 4
        self.assertEqual(game.damage_enemy(first, 10, PULSE, 0, source=SHOTGUN), 10)

    def test_gauntlet_stops_at_first_contact_and_at_walls(self):
        game = self.start_with_weapon(RAM_GAUNTLET)
        near, far = Enemy("runner", 7.25, 20.5), Enemy("brute", 8.35, 20.5)
        game.level.enemies = [near, far]
        game.shoot()
        game.update(.25)
        self.assertGreater(game.px, 6.5)
        self.assertLess(game.px, 7.25)
        self.assertEqual((game.kills, game.shots_fired, game.shots_hit), (1, 1, 1))
        self.assertEqual((game.level.enemies, far.hp), ([far], 190))
        self.assertEqual(game.lunge_time, 0)

        game = self.start_with_weapon(RAM_GAUNTLET)
        game.level.grid[20][7] = "1"
        enemy = Enemy("runner", 8, 20.5)
        game.level.enemies = [enemy]
        game.shoot()
        game.update(.5)
        self.assertLessEqual(game.px, 6.8)
        self.assertEqual((enemy.hp, game.shots_hit, game.lunge_time), (48, 0, 0))

    def test_rifle_mod_adds_a_fourth_pulse_without_charging_overload_twice(self):
        game = self.start_with_weapon(PULSE_RIFLE)
        game.mod = "fourth_pulse"
        enemy = Enemy("brute", 7.5, 20.5, hp=150)
        game.level.enemies = [enemy]
        game.shoot()
        game.update_burst(.3)
        self.assertEqual((game.shots_fired, game.shots_hit, game.burst_remaining), (4, 4, 0))
        self.assertEqual(enemy.hp, 150 - 4 * WEAPONS[PULSE_RIFLE]["damage"])
        self.assertEqual(game.overload_charge, OVERLOAD_PER_HIT)

    def test_gauntlet_mod_spreads_damage_within_range_and_respects_walls(self):
        game = self.start_with_weapon(RAM_GAUNTLET)
        game.mod = "shockwave"
        game.py = 20.215
        near = Enemy("runner", 7.25, game.py)
        exposed = Enemy("brute", 8.35, 20.5)
        blocked = Enemy("runner", 7.25, 18.825, hp=190)
        distant = Enemy("brute", 9.5, 20.5)
        game.level.grid[19][7] = "1"
        game.level.enemies = [near, exposed, blocked, distant]
        game.shoot()
        game.update(.25)
        self.assertEqual((game.kills, game.shots_fired, game.shots_hit), (1, 1, 1))
        self.assertEqual((exposed.hp, blocked.hp, distant.hp), (160, 190, 190))

    def test_shotgun_mod_shortens_the_interval_only_for_the_shotgun(self):
        game = self.start_with_weapon(PULSE_RIFLE)
        game.mod = "quick_cycle"
        game.shoot()
        self.assertEqual(game.cooldown, WEAPONS[PULSE_RIFLE]["interval"])
        game.switch_weapon(1)
        game.cooldown = 0
        game.shoot()
        self.assertEqual((game.cooldown, game.shells, game.burst_remaining), (.65, 11, 0))


if __name__ == "__main__":
    unittest.main()
