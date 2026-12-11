"""Integration tests for the ctypes bridge to liblife.

They are skipped when the engine has not been built locally; CI builds it
before running the suite.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "src")))

from life_arena import config  # noqa: E402
from life_arena.world import LifeWorld, find_library  # noqa: E402

try:
    LIB_PATH = find_library()
except FileNotFoundError:
    LIB_PATH = None


@unittest.skipUnless(LIB_PATH, "liblife is not built")
class WorldTests(unittest.TestCase):
    def setUp(self):
        self.world = LifeWorld(LIB_PATH)

    def tearDown(self):
        self.world.close()

    def test_library_path_exists(self):
        self.assertTrue(Path(LIB_PATH).is_file())

    def test_blinker_period_is_two(self):
        self.assertEqual(
            self.world.set_cells([(10, 10), (11, 10), (12, 10)]), 3
        )
        self.assertEqual(self.world.population, 3)

        self.world.step()
        self.assertEqual(
            [self.world.get(11, y) for y in (9, 10, 11)], [1, 1, 1]
        )
        self.assertEqual(
            [self.world.get(x, 10) for x in (10, 11, 12)], [0, 1, 0]
        )

        self.world.step()
        self.assertEqual(
            [self.world.get(x, 10) for x in (10, 11, 12)], [1, 1, 1]
        )

    def test_glider_moves_one_cell_diagonally_in_four_generations(self):
        base_x, base_y = 5, 5
        self.world.set_cells([
            (base_x + x, base_y + y) for x, y in config.GLIDER_CELLS
        ])
        self.world.step(4)
        expected = {
            (base_x + x + 1, base_y + y + 1)
            for x, y in config.GLIDER_CELLS
        }
        actual = {
            (x, y)
            for y in range(15)
            for x in range(15)
            if self.world.get(x, y)
        }
        self.assertEqual(actual, expected)

    def test_dump_rect_is_row_major(self):
        self.world.set_cells([(10, 10), (11, 10), (12, 10)])
        bitmap = self.world.dump_rect(8, 8, 6, 6)
        self.assertEqual(len(bitmap), 36)
        self.assertEqual(sum(bitmap), 3)
        # Row 2 of the dump is global y=10: cells x=10,11,12.
        row = bitmap[2 * 6:(2 + 1) * 6]
        self.assertEqual(row, bytes([0, 0, 1, 1, 1, 0]))

    def test_set_cells_counts_only_new_cells(self):
        changed = self.world.set_cells([(0, 0), (1, 0), (1, 0)])
        self.assertEqual(changed, 2)
        self.assertEqual(self.world.population, 2)

    def test_hash_is_stable_for_a_period_two_oscillator(self):
        self.world.set_cells([(10, 10), (11, 10), (12, 10)])
        before = self.world.hash
        self.world.step()
        self.assertNotEqual(self.world.hash, before)
        self.world.step()
        self.assertEqual(self.world.hash, before)

    def test_clear_and_close(self):
        self.world.set(0, 0)
        self.world.clear()
        self.assertEqual(self.world.population, 0)
        self.assertEqual(self.world.dump_rect(0, 0, 4, 4), b"\x00" * 16)

        self.world.close()
        self.world.close()  # idempotent
        with self.assertRaises(RuntimeError):
            self.world.get(0, 0)

    def test_context_manager(self):
        with LifeWorld(LIB_PATH) as world:
            world.set(2, 2)
            self.assertEqual(world.population, 1)
            self.assertGreaterEqual(world.active_chunks, 1)


if __name__ == "__main__":
    unittest.main()
