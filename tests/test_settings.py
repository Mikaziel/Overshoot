"""Verifica o painel, o mapa e as preferências do jogador."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from overshoot.config import MOUSE_SENSITIVITY
from overshoot.game import MENU_SETTINGS, MINIMAP_RECT, PAUSE_SETTINGS, Game
from overshoot.settings import SENSITIVITY_MAX, SENSITIVITY_MIN, Settings, load_settings
from overshoot.settings_menu import (INTERFACE_ROWS, SENSITIVITY_MINUS, SENSITIVITY_PLUS,
                                     SETTINGS_BACK, SETTINGS_TABS, SOUND_DIRECTION, SOUND_MUTE)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.score_path = Path(folder.name) / "incursion.json"
        self.game = Game(headless=True, seed=22, score_path=self.score_path)
        self.addCleanup(lambda: self.game.close())

    def press(self, key):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        self.game.events()

    def click(self, rect):
        with patch.object(self.game, "virtual_mouse", return_value=rect.center):
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
            self.game.events()

    def test_both_menus_open_settings_and_return_to_their_origin(self):
        game = self.game
        self.click(MENU_SETTINGS)
        self.assertEqual(game.state, "settings")
        game.render()
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "menu")

        game.start("arena", arena=1)
        game.update(.1)
        self.press(pygame.K_ESCAPE)
        self.click(PAUSE_SETTINGS)
        self.assertEqual(game.state, "settings")
        position, elapsed = (game.px, game.py), game.elapsed
        self.press(pygame.K_w)
        game.update(.5)
        self.assertEqual(((game.px, game.py), game.elapsed), (position, elapsed))
        self.click(SETTINGS_BACK)
        self.assertEqual(game.state, "pause")
        self.assertFalse(game.keys)
        self.press(pygame.K_o)
        self.assertEqual(game.state, "settings")
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "pause")
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "play")
        self.assertEqual(game.wave, 1)

    def test_setting_changes_survive_reopening_and_apply_to_audio(self):
        game = self.game
        self.press(pygame.K_o)
        self.click(SETTINGS_TABS[1])
        self.press(pygame.K_LEFT)
        self.press(pygame.K_LEFT)
        sound = Mock()
        game.audio.sounds["pistol"] = sound
        game.audio.play("pistol", .5)
        sound.play.return_value.set_volume.assert_called_once_with(.4, .4)
        self.click(SOUND_MUTE)
        self.assertTrue(game.audio.muted)
        game.audio.play("pistol")
        sound.play.assert_called_once()
        game.render()

        self.press(pygame.K_3)
        self.click(INTERFACE_ROWS[0])
        game.render()
        self.assertEqual(load_settings(game.settings_path), Settings(80, True, False))
        game.close()
        self.game = Game(headless=True, seed=22, score_path=self.score_path)
        self.assertEqual(self.game.settings, Settings(80, True, False))
        self.assertEqual(self.game.audio.volume, .8)
        self.assertTrue(self.game.audio.muted)
        self.press(pygame.K_m)
        self.assertFalse(self.game.audio.muted)
        self.assertEqual(load_settings(self.game.settings_path), Settings(80, False, False))

    def test_directional_cues_and_comfort_switches(self):
        game = self.game
        game.angle = 0
        sound = Mock()
        game.audio.sounds["spit"] = sound
        channel = sound.play.return_value
        game.sound_at("spit", .5, game.px, game.py + 1)
        left, right = channel.set_volume.call_args.args
        self.assertAlmostEqual(left, .1)
        self.assertAlmostEqual(right, .5)
        game.sound_at("spit", .5, game.px, game.py - 1)
        left, right = channel.set_volume.call_args.args
        self.assertAlmostEqual(left, .5)
        self.assertAlmostEqual(right, .1)

        self.press(pygame.K_o)
        self.press(pygame.K_2)
        self.click(SOUND_DIRECTION)
        game.sound_at("spit", .5, game.px, game.py + 1)
        self.assertEqual(channel.set_volume.call_args.args, (.5, .5))
        self.press(pygame.K_3)
        self.click(INTERFACE_ROWS[5])
        self.click(INTERFACE_ROWS[6])
        self.assertEqual(load_settings(game.settings_path),
                         Settings(weapon_bob=False, flashes=False, directional_audio=False))
        game.start()
        game.muzzle = .1
        game.hurt(5)
        game.render()

    def test_invalid_preferences_keep_valid_values_and_use_defaults(self):
        path = self.game.settings_path
        path.write_text("[", encoding="utf-8")
        self.assertEqual(load_settings(path), Settings())
        path.write_text(json.dumps({"volume": 120, "muted": True, "minimap": "desligado"}),
                        encoding="utf-8")
        self.assertEqual(load_settings(path), Settings(100, True, True))

    def test_mouse_sensitivity_from_pause_changes_turn_and_survives_restart(self):
        game = self.game
        game.start()
        self.press(pygame.K_ESCAPE)
        self.click(PAUSE_SETTINGS)
        self.click(SENSITIVITY_PLUS)
        self.press(pygame.K_RIGHT)
        self.click(SENSITIVITY_MINUS)
        self.assertEqual(game.settings.mouse_sensitivity, 110)
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_ESCAPE)
        self.assertEqual(game.state, "play")
        game.angle = 0
        with patch.object(game, "headless", False), patch("pygame.mouse.get_rel", return_value=(20, 0)):
            game.update(0)
        self.assertAlmostEqual(game.angle, 20 * MOUSE_SENSITIVITY * 1.1)
        game.close()
        self.game = Game(headless=True, score_path=self.score_path)
        self.assertEqual(self.game.settings.mouse_sensitivity, 110)

    def test_mouse_sensitivity_limits_and_invalid_preferences(self):
        self.press(pygame.K_o)
        for _ in range(20):
            self.press(pygame.K_LEFT)
        self.assertEqual(self.game.settings.mouse_sensitivity, SENSITIVITY_MIN)
        for _ in range(20):
            self.press(pygame.K_RIGHT)
        self.assertEqual(self.game.settings.mouse_sensitivity, SENSITIVITY_MAX)
        for value in (True, 0, 250, "100"):
            self.game.settings_path.write_text(json.dumps({"mouse_sensitivity": value, "volume": 30}))
            self.assertEqual(load_settings(self.game.settings_path), Settings(volume=30))

    def test_interface_toggles_and_damage_style_persist(self):
        game = self.game
        self.press(pygame.K_o)
        self.press(pygame.K_3)
        self.press(pygame.K_DOWN)
        self.press(pygame.K_RETURN)
        self.press(pygame.K_DOWN)
        self.press(pygame.K_RETURN)
        self.click(INTERFACE_ROWS[3])
        self.click(INTERFACE_ROWS[4])
        game.render()
        expected = Settings(damage_numbers=False, damage_style="total", enemy_health=False, show_fps=True)
        self.assertEqual(game.settings, expected)
        game.close()
        self.game = Game(headless=True, seed=22, score_path=self.score_path)
        self.assertEqual(self.game.settings, expected)

    def test_stage_timer_toggles_from_pause_and_only_appears_in_single_stages(self):
        game = self.game
        game.start("stage")
        game.elapsed = 12.34

        def hud_labels():
            with patch.object(game.art, "text", wraps=game.art.text) as draw:
                game.draw_hud()
            return [call.args[1] for call in draw.call_args_list]

        self.assertNotIn("TEMPO 00:12,34", hud_labels())
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_o)
        self.press(pygame.K_3)
        self.click(INTERFACE_ROWS[-1])
        self.assertTrue(load_settings(game.settings_path).stage_timer)
        game.update(60)
        self.press(pygame.K_ESCAPE)
        self.press(pygame.K_ESCAPE)
        self.assertIn("TEMPO 00:12,34", hud_labels())
        self.assertIn("SEM RECORDE", hud_labels())
        game.finish("win")
        game.confirm_menu()
        game.play_selected_stage(0)
        self.assertIn("MELHOR 00:12,34", hud_labels())
        for mode in ("campaign", "arena", "bench"):
            game.start(mode)
            self.assertNotIn("MELHOR 00:12,34", hud_labels())

    def test_minimap_preference_does_not_disable_tactical_map(self):
        game = self.game
        game.start(stage=3)
        with patch.object(game, "draw_map", wraps=game.draw_map) as tactical, \
             patch.object(game, "draw_minimap", wraps=game.draw_minimap) as compact:
            game.render()
            compact.assert_called_once()
            tactical.assert_not_called()
            with_minimap = pygame.image.tostring(game.screen.subsurface(MINIMAP_RECT), "RGB")
            game.update_settings(minimap=False)
            game.render()
            without_minimap = pygame.image.tostring(game.screen.subsurface(MINIMAP_RECT), "RGB")
            self.assertNotEqual(with_minimap, without_minimap)
            self.press(pygame.K_TAB)
            game.render()
            tactical.assert_called_once()
            compact.assert_called_once()
            pygame.event.post(pygame.event.Event(pygame.KEYUP, key=pygame.K_TAB))
            game.events()
            self.assertFalse(game.map_held)


if __name__ == "__main__":
    unittest.main()
