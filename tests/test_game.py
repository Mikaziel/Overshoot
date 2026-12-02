import math
import os
import unittest
from unittest.mock import DEFAULT, patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.game import MENU_CAMPAIGN, Game
from overshoot.world import Enemy, Pickup, Projectile


class GameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Game(headless=True, mute=True, seed=7)

    @classmethod
    def tearDownClass(cls):
        cls.game.close()

    def setUp(self):
        self.game.reset()
        self.game.state = "play"
        self.game.rng.seed(7)

    def test_pistol_kills_runner_with_two_hits(self):
        g = self.game
        g.px, g.py, g.angle = 4.5, 20.5, 0
        enemy = Enemy("runner", 6.5, 20.5)
        g.level.enemies = [enemy]
        g.shoot()
        self.assertEqual(enemy.hp, 24)
        g.cooldown = 0
        g.shoot()
        self.assertEqual(g.kills, 1)
        self.assertFalse(g.level.enemies)
        self.assertEqual(g.shots_hit, 2)

    def test_wall_prevents_damage(self):
        g = self.game
        g.px, g.py, g.angle = 8.5, 18.5, 0
        enemy = Enemy("runner", 12.5, 18.5)
        g.level.enemies = [enemy]
        g.shoot()
        self.assertEqual(enemy.hp, 48)

    def test_empty_shotgun_does_not_fire(self):
        g = self.game
        g.weapon, g.shells = 1, 0
        g.shoot()
        self.assertEqual(g.shots_fired, 0)
        self.assertEqual(g.shells, 0)

    def test_shotgun_consumes_one_shell_and_does_not_count_kill_twice(self):
        g = self.game
        g.px, g.py, g.angle = 4.5, 20.5, 0
        g.level.enemies = [Enemy("runner", 5.5, 20.5)]
        g.weapon, g.shells = 1, 5
        g.shoot()
        self.assertEqual(g.shells, 4)
        self.assertEqual(g.kills, 1)
        self.assertEqual(g.shots_fired, 1)

    def test_first_quick_click_fires_after_starting_campaign_from_menu(self):
        g = self.game
        g.back_to_menu()
        with patch.object(g, "virtual_mouse", return_value=MENU_CAMPAIGN.center):
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
            g.events()
        self.assertEqual(g.state, "play")
        g.update(1 / 60)
        self.assertEqual(g.shots_fired, 0)

        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1))
        g.events()
        g.update(1 / 60)
        self.assertEqual(g.shots_fired, 1)
        g.cooldown = 0
        g.update(1 / 60)
        self.assertEqual(g.shots_fired, 1)

        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
        pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        g.events()
        g.pause()
        g.update(1 / 60)
        self.assertEqual(g.shots_fired, 1)

    def test_mouse_capture_is_reapplied_after_focus_and_released_on_pause(self):
        g = self.game
        pygame.event.clear()
        with patch.object(g, "headless", False), \
             patch("pygame.key.get_focused", return_value=False) as focused, \
             patch("pygame.event.set_grab") as grab, \
             patch.multiple(pygame.mouse, get_focused=DEFAULT, set_pos=DEFAULT,
                            set_visible=DEFAULT) as mouse:
            g.start()
            grab.assert_not_called()
            mouse["set_visible"].assert_not_called()

            focused.return_value = True
            mouse["get_focused"].return_value = False
            pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSGAINED))
            g.events()
            mouse["set_pos"].assert_called_once_with(g.window.get_rect().center)
            grab.assert_called_once_with(True)
            mouse["set_visible"].assert_called_once_with(False)

            pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSLOST))
            pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSGAINED))
            g.events()
            self.assertEqual(g.state, "pause")
            self.assertEqual(grab.call_count, 2)
            grab.assert_called_with(False)
            mouse["set_visible"].assert_called_with(True)

    def test_focus_loss_pauses_and_clears_held_inputs(self):
        g = self.game
        g.keys.add(pygame.K_w)
        g.fire_held = True
        pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        g.events()
        self.assertEqual(g.state, "pause")
        self.assertFalse(g.fire_held)
        self.assertFalse(g.keys)

    def test_health_pickup_is_preserved_when_full(self):
        g = self.game
        item = Pickup("health", g.px, g.py)
        g.level.pickups = [item]
        g.collect_pickups()
        self.assertFalse(item.taken)
        g.health = 85
        g.collect_pickups()
        self.assertTrue(item.taken)
        self.assertEqual(g.health, 100)

    def test_key_gate_and_victory_progression(self):
        g = self.game
        g.px, g.py, g.angle = 24.5, 5.5, -math.pi / 2
        g.interact()
        self.assertFalse(g.level.gate_open)
        g.level.pickups = [Pickup("key", g.px, g.py)]
        g.collect_pickups()
        self.assertTrue(g.has_key)
        g.interact()
        self.assertTrue(g.level.gate_open)
        g.px, g.py = g.level.exit
        g.interact()
        self.assertEqual(g.state, "play")
        g.kills = g.level.total_enemies
        g.interact()
        self.assertEqual(g.state, "win")

    def test_pause_freezes_damage_and_world(self):
        g = self.game
        g.pause()
        g.hurt(20)
        g.update(1)
        self.assertEqual(g.health, 100)
        self.assertEqual(g.elapsed, 0)
        self.assertEqual(g.state, "pause")

    def test_projectiles_stop_on_walls_and_hit_player(self):
        g = self.game
        g.projectiles = [Projectile(2.3, 20.5, -20, 0, 12)]
        g.update_projectiles(.2)
        self.assertEqual(len(g.projectiles), 0)
        g.projectiles = [Projectile(g.px - .5, g.py, 10, 0, 12)]
        g.update_projectiles(.1)
        self.assertEqual(g.health, 88)
        self.assertEqual(len(g.projectiles), 0)

    def test_dash_is_blocked_by_walls(self):
        g = self.game
        g.px, g.py, g.angle = 2.25, 20.5, math.pi
        g.dash()
        for _ in range(20):
            g.update(1 / 60)
        self.assertGreaterEqual(g.px, 2.19)
        self.assertTrue(g.level.can_stand(g.px, g.py, .2))

    def test_render_all_states_and_restart(self):
        g = self.game
        for state in ("menu", "play", "pause", "dead", "win"):
            g.state = state
            g.render()
            self.assertEqual(g.screen.get_size(), (480, 270))
        g.start()
        self.assertEqual(g.state, "play")
        self.assertEqual(g.health, 100)
        self.assertEqual(len(g.level.enemies), 12)
        self.assertFalse(g.has_key)


if __name__ == "__main__":
    unittest.main()
