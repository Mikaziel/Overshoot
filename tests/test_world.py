import math
import unittest

from overshoot.world import Level, ray_circle


class LevelTests(unittest.TestCase):
    def setUp(self):
        self.level = Level()

    def test_spawn_items_and_enemies_are_reachable(self):
        x, y, _ = self.level.spawn
        field = self.level.flow_field(x, y)
        for obj in self.level.enemies + self.level.pickups:
            with self.subTest(object=obj):
                self.assertIn((int(obj.x), int(obj.y)), field)
                self.assertFalse(self.level.solid(obj.x, obj.y))
        self.assertNotIn((int(self.level.exit[0]), int(self.level.exit[1])), field)
        self.level.open_gate()
        self.assertIn((int(self.level.exit[0]), int(self.level.exit[1])), self.level.flow_field(x, y))

    def test_enemy_radii_fit_their_spawn(self):
        from overshoot.config import ENEMIES
        for enemy in self.level.enemies:
            self.assertTrue(self.level.can_stand(enemy.x, enemy.y, ENEMIES[enemy.kind]["radius"]))

    def test_large_movement_cannot_tunnel_through_a_wall(self):
        x, y = self.level.move(3.5, 20.5, -20, 0, .2)
        self.assertGreaterEqual(x, 2.19)
        self.assertAlmostEqual(y, 20.5)
        self.assertTrue(self.level.can_stand(x, y, .2))

    def test_slide_along_wall_preserves_tangential_motion(self):
        x, y = self.level.move(2.22, 19.5, -.8, .7, .2)
        self.assertGreaterEqual(x, 2.19)
        self.assertGreater(y, 20)

    def test_closed_gate_blocks_sight_and_shots(self):
        self.assertFalse(self.level.line_of_sight(24.5, 5.5, 24.5, 2.5))
        self.level.open_gate()
        self.assertTrue(self.level.line_of_sight(24.5, 5.5, 24.5, 2.5))

    def test_secret_adds_supplies_and_opens_connection(self):
        count = len(self.level.pickups)
        self.assertTrue(self.level.solid(10.5, 20.5))
        self.level.open_secret()
        self.assertFalse(self.level.solid(10.5, 20.5))
        self.assertEqual(len(self.level.pickups), count + 2)

    def test_axis_aligned_rays_are_finite(self):
        for angle in (0, math.pi / 2, math.pi, -math.pi / 2):
            ray = self.level.raycast(5.5, 20.5, math.cos(angle), math.sin(angle))
            self.assertTrue(math.isfinite(ray.distance))
            self.assertGreater(ray.distance, 0)
            self.assertTrue(0 <= ray.texture_u <= 1)

    def test_rays_do_not_hit_targets_behind_the_shooter(self):
        self.assertIsNone(ray_circle(0, 0, 1, 0, -3, 0, .3))
        self.assertAlmostEqual(ray_circle(0, 0, 1, 0, 3, 0, .3), 2.7)
        self.assertIsNone(ray_circle(0, 0, 1, 0, 3, 2, .3))


if __name__ == "__main__":
    unittest.main()
