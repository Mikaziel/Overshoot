"""Verifica os indicadores de dano, vida e taxa de quadros."""

import os
import unittest
from unittest.mock import Mock, patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.config import MAGNETIC, MODS, PISTOL, PULSE, PULSE_RIFLE, RAM_GAUNTLET, SHOTGUN, WEAPONS
from overshoot.game import DAMAGE_POPUP_TIME, ENEMY_HEALTH_COLOR, FPS_RECT, Game
from overshoot.world import Enemy


class CombatIndicatorTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(headless=True, mute=True, seed=7)
        self.addCleanup(self.game.close)
        self.game.start()
        self.game.px, self.game.py, self.game.angle = 4.5, 20.5, 0
        self.target = Enemy("brute", 6.5, 20.5, hp=300)
        self.game.level.enemies = [self.target]

    def test_campaign_hud_follows_the_equipped_weapon_and_its_mod(self):
        game = self.game
        game.mod = "ricochet"

        def labels():
            with patch.object(game.art, "text", wraps=game.art.text) as draw_text:
                game.draw_hud()
            return [call.args[1] for call in draw_text.call_args_list]

        self.assertIn(game.level.name + " / " + MODS["ricochet"].name, labels())
        game.switch_weapon(1)
        self.assertIn(game.level.name, labels())

        game.weapon_slots[1] = MAGNETIC
        game.cooling_reward = False
        self.assertFalse(any("[V]" in label for label in labels()))
        game.cooling_reward = True
        game.cycle_magnetic_mod()
        visible = labels()
        self.assertIn(game.level.name + " / " + MODS["double_charge"].name, visible)
        self.assertTrue(any("[V]" in label for label in visible))

        game.magnetic_charges.append((4, 4))
        self.assertFalse(any("[V]" in label for label in labels()))

    def test_pistol_shotgun_and_carbine_show_damage_per_hit(self):
        game = self.game
        game.shoot()
        self.assertEqual(game.damage_numbers[0].amount, WEAPONS[PISTOL]["damage"])

        game.damage_numbers.clear()
        game.switch_weapon(1)
        game.cooldown = 0
        before = self.target.hp
        game.shoot()
        self.assertEqual(len(game.damage_numbers), 1)
        self.assertGreater(game.damage_numbers[0].amount, WEAPONS[SHOTGUN]["damage"])
        self.assertAlmostEqual(game.damage_numbers[0].amount, before - self.target.hp)

        game.damage_numbers.clear()
        game.weapon_slots[1] = PULSE_RIFLE
        game.cooldown = 0
        game.shoot()
        game.update_burst(.20)
        self.assertEqual([number.amount for number in game.damage_numbers], [21, 21, 21])
        self.assertEqual(len({number.offset for number in game.damage_numbers}), 3)

    def test_gauntlet_reports_the_main_hit_and_the_shockwave_separately(self):
        game = self.game
        nearby = Enemy("brute", 7.2, 20.5)
        game.level.enemies.append(nearby)
        game.weapon_slots[0] = RAM_GAUNTLET
        game.mod = "shockwave"
        game.shoot()
        game.advance_lunge(WEAPONS[RAM_GAUNTLET]["duration"])
        self.assertEqual([(number.enemy, number.amount) for number in game.damage_numbers],
                         [(self.target, 100), (nearby, 30)])

    def test_accumulated_damage_uses_applied_values_and_expires(self):
        game = self.game
        game.update_settings(damage_style="total")
        game.start(stage=1)
        boss = game.level.sentinel
        game.damage_enemy(boss, 24, PULSE, 0)
        self.assertAlmostEqual(game.damage_numbers[0].amount, 1.92)
        boss.pattern = "exposed"
        game.damage_enemy(boss, 24, PULSE, 0)
        other = Enemy("brute", boss.x, boss.y)
        game.damage_enemy(other, 25, PULSE, 0)
        self.assertEqual(len(game.damage_numbers), 2)
        self.assertAlmostEqual(game.damage_numbers[0].amount, 31.92)
        self.assertEqual(game.damage_numbers[1].amount, 25)
        game.update(DAMAGE_POPUP_TIME)
        self.assertFalse(game.damage_numbers)
        game.update_settings(damage_numbers=False)
        game.damage_enemy(boss, 24, PULSE, 0)
        self.assertFalse(game.damage_numbers)

    def test_health_bar_shrinks_and_is_hidden_by_walls_or_settings(self):
        game = self.game
        self.assertEqual(self.target.max_hp, 300)
        self.assertEqual(Enemy("runner", 4.5, 20.5, hp=20).max_hp, 48)

        def green_pixels():
            game.render()
            return sum(game.screen.get_at((x, y))[:3] == ENEMY_HEALTH_COLOR
                       for x in range(220, 260) for y in range(74, 106))

        full = green_pixels()
        self.assertGreater(full, 0)
        game.damage_enemy(self.target, 120, PULSE, 0)
        wounded = green_pixels()
        self.assertGreater(wounded, 0)
        self.assertLess(wounded, full)
        game.update_settings(enemy_health=False)
        self.assertEqual(green_pixels(), 0)
        game.update_settings(enemy_health=True)
        game.level.grid[20][5] = "1"
        self.assertEqual(green_pixels(), 0)

    def test_fps_counter_uses_the_measured_rate_and_can_be_disabled(self):
        game = self.game
        game.clock = Mock()
        game.clock.get_fps.return_value = 47.4
        game.render()
        before = pygame.image.tostring(game.screen.subsurface(FPS_RECT), "RGB")
        game.clock.get_fps.assert_not_called()
        game.update_settings(show_fps=True)
        game.render()
        after = pygame.image.tostring(game.screen.subsurface(FPS_RECT), "RGB")
        game.clock.get_fps.assert_called_once()
        self.assertNotEqual(before, after)


if __name__ == "__main__":
    unittest.main()
