"""Tests for the static game data and the room configuration."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "src")))

from life_arena import config  # noqa: E402


class ArenaSizeTests(unittest.TestCase):
    def test_arena_size_tiers(self):
        self.assertEqual(config.arena_size_for(1), (160, 160))
        self.assertEqual(config.arena_size_for(4), (160, 160))
        self.assertEqual(config.arena_size_for(5), (192, 192))
        self.assertEqual(config.arena_size_for(8), (192, 192))
        self.assertEqual(config.arena_size_for(9), (224, 224))
        self.assertEqual(config.arena_size_for(10), (224, 224))

    def test_arena_size_rejects_invalid_counts(self):
        with self.assertRaises(ValueError):
            config.arena_size_for(0)
        with self.assertRaises(ValueError):
            config.arena_size_for(11)


class BuildableTests(unittest.TestCase):
    def test_wire_order_is_stable(self):
        keys = [buildable.key for buildable in config.BUILDABLES]
        self.assertEqual(
            keys, ["block", "eater", "wall", "seed", "mine", "beacon"]
        )
        self.assertEqual(config.BUILD_ID_BY_KEY["seed"], 3)
        self.assertEqual(config.BUILD_ID_BY_KEY["beacon"], 5)

    def test_patterns_are_valid(self):
        for buildable in config.BUILDABLES:
            cells = buildable.cells
            self.assertTrue(cells)
            self.assertEqual(len(cells), len(set(cells)))
            width, height = config.pattern_size(cells)
            self.assertGreater(width, 0)
            self.assertGreater(height, 0)
            self.assertGreater(buildable.cost, 0)
            self.assertGreater(buildable.hp, 0)

    def test_classic_pattern_shapes(self):
        self.assertEqual(len(config.EATER_CELLS), 7)
        self.assertEqual(config.pattern_size(config.BLOCK_CELLS), (2, 2))
        self.assertEqual(config.pattern_size(config.GLIDER_CELLS), (3, 3))
        self.assertEqual(config.pattern_size(config.BEEHIVE_CELLS), (4, 3))
        self.assertEqual(len(config.WALL_CELLS), 12)

    def test_structures_block_movement_and_projectiles(self):
        for buildable in config.BUILDABLES:
            if buildable.key == "seed":
                self.assertFalse(buildable.blocks_movement)
                self.assertFalse(buildable.blocks_projectiles)
            else:
                self.assertTrue(buildable.blocks_movement)
                self.assertTrue(buildable.blocks_projectiles)

    def test_every_shape_has_a_name(self):
        self.assertEqual(set(config.PATTERNS), set(config.SHAPE_NAMES))


class RotationTests(unittest.TestCase):
    def test_four_rotations_are_identity(self):
        self.assertEqual(
            config.rotate_cells(config.GLIDER_CELLS, 4),
            config.GLIDER_CELLS,
        )

    def test_rotation_preserves_cell_count(self):
        for cells in config.PATTERNS.values():
            if not cells:
                continue
            for turns in range(4):
                rotated = config.rotate_cells(cells, turns)
                self.assertEqual(len(rotated), len(cells))
                self.assertEqual(min(x for x, _ in rotated), 0)
                self.assertEqual(min(y for _, y in rotated), 0)

    def test_glider_turns_clockwise(self):
        # One clockwise turn maps the glider's tail from the left to the top.
        rotated = config.rotate_cells(config.GLIDER_CELLS, 1)
        self.assertEqual(
            set(rotated),
            {(0, 1), (1, 0), (2, 0), (2, 1), (2, 2)},
        )


class MatchConfigTests(unittest.TestCase):
    def test_defaults(self):
        cfg = config.MatchConfig()
        self.assertIs(cfg.format, config.MatchFormat.FFA)
        self.assertIs(cfg.pilot_mode, config.PilotMode.ARCADE)
        self.assertEqual(cfg.duration_s, 300)
        self.assertEqual(cfg.max_players, 10)

    def test_for_players_picks_the_arena(self):
        cfg = config.MatchConfig.for_players(2, duration_s=180)
        self.assertEqual((cfg.arena_width, cfg.arena_height), (160, 160))
        cfg = config.MatchConfig.for_players(10, duration_s=600)
        self.assertEqual((cfg.arena_width, cfg.arena_height), (224, 224))
        self.assertEqual(cfg.duration_s, 600)

    def test_invalid_duration(self):
        with self.assertRaises(ValueError):
            config.MatchConfig(duration_s=42)

    def test_duel_is_one_versus_one(self):
        with self.assertRaises(ValueError):
            config.MatchConfig(
                format=config.MatchFormat.DUEL,
                max_players=4,
            )

    def test_teams_need_an_even_count(self):
        with self.assertRaises(ValueError):
            config.MatchConfig(
                format=config.MatchFormat.TEAMS,
                max_players=5,
            )

    def test_arena_dimensions_are_bounded_and_even(self):
        with self.assertRaises(ValueError):
            config.MatchConfig(arena_width=63)
        with self.assertRaises(ValueError):
            config.MatchConfig(arena_height=161)
        with self.assertRaises(ValueError):
            config.MatchConfig(arena_width=513)

    def test_ship_stats_reject_invalid_values(self):
        with self.assertRaises(ValueError):
            config.ShipStats(max_hp=0)
        with self.assertRaises(ValueError):
            config.ShipStats(speed_cells_s=0)
        self.assertEqual(config.SHIP.projectile_damage, 22)


if __name__ == "__main__":
    unittest.main()
