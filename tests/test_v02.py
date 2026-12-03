"""Verifica as novas regras de combate, navegação e progressão."""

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

from overshoot.config import OVERLOAD_MAX
from overshoot.game import Game
from overshoot.records import load_record
from overshoot.stages import ReactorLevel, WAVE_SIZES
from overshoot.world import Enemy


class V02Tests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.scores = Path(folder.name) / "score.json"
        self.game = Game(headless=True, mute=True, seed=11, score_path=self.scores)
        self.addCleanup(self.game.close)
        self.game.start()

    def test_pulse_hits_two_enemies_but_stops_at_wall(self):
        g = self.game
        g.px, g.py, g.angle = 4.0, 18.5, 0
        safe = Enemy("spitter", 11.5, 18.5)
        g.level.enemies = [Enemy("runner", 5.5, 18.5), Enemy("runner", 7.5, 18.5), safe]
        g.overload_charge = OVERLOAD_MAX
        g.overload()
        self.assertEqual(g.level.enemies, [safe])
        self.assertEqual(safe.hp, 72)
        self.assertEqual(g.kills, 2)
        self.assertEqual(g.overload_charge, 0)
        g.shoot()
        self.assertEqual(g.shots_fired, 1)
        g.dash()
        self.assertGreater(g.dash_time, 0)
        g.render()

    def test_shotgun_awards_charge_once_and_impact_pushes_survivor(self):
        g = self.game
        g.px, g.py, g.angle = 4.0, 20.5, 0
        brute = Enemy("brute", 5.5, 20.5)
        g.weapon, g.mod = 1, "impact"
        g.level.enemies = [brute]
        g.shoot()
        self.assertGreater(brute.x, 5.75)
        self.assertGreater(brute.hp, 0)
        self.assertGreater(g.overload_charge, 0)
        self.assertLess(g.overload_charge, 30)
        self.assertEqual(g.shots_hit, 1)

    def test_ricochet_only_changes_metal_hits(self):
        g = self.game
        g.px, g.py = 5.5, 19.5
        g.level.grid[20][7] = "2"
        bounced = Enemy("runner", 6.5, 20.49)
        g.level.enemies = [bounced]
        dx, dy = 2 / math.sqrt(5), 1 / math.sqrt(5)
        self.assertIsNone(g.trace_shot(dx, dy, 10, False)[0])
        hit, _ = g.trace_shot(dx, dy, 10, True)
        self.assertIs(hit[1], bounced)
        g.level.grid[20][7] = "1"
        self.assertIsNone(g.trace_shot(dx, dy, 10, True)[0])

    def test_weaver_telegraphs_breakable_barrier(self):
        g = self.game
        g.px, g.py, g.angle = 6.5, 18.5, 0
        weaver = Enemy("weaver", 3.5, 18.5, cooldown=0)
        g.level.enemies, g.level.pickups = [weaver], []
        g.update_enemies(.01)
        cell = weaver.web_cell
        self.assertIsNotNone(cell)
        self.assertEqual(g.level.tile(*cell), "0")
        g.render()
        g.update_enemies(.65)
        self.assertEqual(g.level.tile(*cell), "B")
        self.assertFalse(g.level.can_stand(cell[0] + .5, cell[1] + .5, .2))
        g.render()
        for _ in range(2):
            g.cooldown = 0
            g.shoot()
        self.assertEqual(g.level.tile(*cell), "0")

    def test_secret_and_mod_selection_use_normal_controls(self):
        g = self.game
        g.px, g.py, g.angle = 9.5, 20.5, 0
        g.interact()
        self.assertTrue(g.level.secret_open)
        g.px, g.py = g.level.mod_station
        g.interact()
        self.assertEqual(g.choice, "mod")
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2))
        g.events()
        self.assertEqual((g.mod, g.state), ("impact", "play"))

    def test_reactor_routes_and_campaign_continuation(self):
        g = self.game
        g.mod = "ricochet"
        g.finish("win")
        g.confirm_menu()
        self.assertIsInstance(g.level, ReactorLevel)
        self.assertEqual(g.mod, "ricochet")
        screen = g.level.flow_field(g.px, g.py)
        key = next(item for item in g.level.pickups if item.kind == "key")
        cell = (int(key.x), int(key.y))
        self.assertIn(cell, screen)
        g.px, g.py = g.level.power_station
        g.interact()
        self.assertEqual(g.choice, "power")
        g.render()
        g.choose(1)
        self.assertEqual(g.level.power, "lift")
        shortcut = g.level.flow_field(*g.level.spawn[:2])
        self.assertLess(shortcut[cell], screen[cell] - 10)
        self.assertFalse(g.level.set_power("lights", [(14.5, 13.5, .2)]))
        g.interact()
        g.choose(0)
        self.assertEqual(g.level.power, "lights")
        self.assertFalse(g.level.can_stand(14.5, 13.5, .2))

    def test_arena_waves_reward_and_record(self):
        g = self.game
        g.start("arena")
        self.assertEqual((g.wave, len(g.level.enemies)), (1, WAVE_SIZES[0]))
        g.health = 44
        for wave in range(1, len(WAVE_SIZES) + 1):
            self.assertEqual(g.wave, wave)
            for enemy in list(g.level.enemies):
                g.damage_enemy(enemy, enemy.hp, (255, 0, 0), 0)
            g.finish_shot(True)
            wanted = ("health", "armament", "charge", "shells", None)[wave - 1]
            if g.terminal_defense is not None:
                g.elapsed = g.terminal_defense.until
            with patch.object(g.rng, "choice", return_value="health"), patch.object(
                    g.rng, "sample", side_effect=lambda pool, count: sorted(
                        pool, key=lambda key: key != wanted)[:count]):
                g.update(1 / 60)
            if wave < len(WAVE_SIZES):
                self.assertEqual((g.state, g.choice), ("choice", "reward"))
                g.render()
                before = g.shells
                g.choose(g.reward_offers.index(wanted))
                if wave == 1:
                    self.assertEqual(g.health, 79)
                elif wave == 2:
                    self.assertEqual(g.choice, "mod")
                    offered_mod = g.mod_options()[0]
                    g.choose(0)
                    self.assertIn(offered_mod, g.arena_run.mods.values())
                elif wave == 3:
                    self.assertEqual(g.overload_charge, OVERLOAD_MAX)
                else:
                    self.assertEqual(g.shells, before + 10)
        self.assertEqual((g.state, g.choice), ("choice", "endless"))
        g.choose(0)
        self.assertEqual(g.state, "win")
        self.assertEqual(g.kills, sum(WAVE_SIZES))
        self.assertEqual(load_record(self.scores), (len(WAVE_SIZES), g.score))
        g.start("arena")
        g.finish("dead")
        self.assertEqual(load_record(self.scores), g.best_run)


if __name__ == "__main__":
    unittest.main()
