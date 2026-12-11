"""Regression test for the Purist glider steering recipe.

A real glider is turned 90 degrees by placing a 3-cell L fin after one
generation.  The test runs the C engine, not a Python reimplementation, so it
validates the exact rule the game uses.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "src")))

from life_arena import config  # noqa: E402
from life_arena.world import LifeWorld, find_library  # noqa: E402

GLIDER = config.GLIDER_CELLS
# Fin placed after one generation, relative to the glider anchor (0, 0).
FIN = config.GLIDER_FIN_TURN
EXPECTED_TURNED_SHAPE = {
    (0, 0), (0, 1), (1, 1), (1, 2), (2, 0),
}


def cells_in(world: LifeWorld, x0: int, y0: int, w: int, h: int):
    return {
        (x, y)
        for y in range(y0, y0 + h)
        for x in range(x0, x0 + w)
        if world.get(x, y)
    }


def normalize(cells):
    min_x = min(x for x, _ in cells)
    min_y = min(y for _, y in cells)
    return {(x - min_x, y - min_y) for x, y in cells}


def centroid(cells):
    return (
        sum(x for x, _ in cells) / len(cells),
        sum(y for _, y in cells) / len(cells),
    )


class GliderSteeringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.lib_path = find_library()
        except FileNotFoundError:
            raise unittest.SkipTest("liblife is not built")

    def test_three_cell_fin_turns_the_glider_90_degrees(self):
        with LifeWorld(self.lib_path) as world:
            anchor_x, anchor_y = 10, 10
            world.set_cells([
                (anchor_x + x, anchor_y + y) for x, y in GLIDER
            ])
            world.step()  # one generation

            world.set_cells([
                (anchor_x + x, anchor_y + y) for x, y in FIN
            ])
            world.step(2)  # the interaction settles into a new glider

            cells = cells_in(world, -20, -20, 80, 80)
            self.assertEqual(len(cells), 5)
            self.assertEqual(normalize(cells), EXPECTED_TURNED_SHAPE)

            before = centroid(cells)
            world.step(4)
            moved = cells_in(world, -20, -20, 80, 80)
            self.assertEqual(len(moved), 5)
            after = centroid(moved)
            self.assertEqual(
                (round(after[0] - before[0]), round(after[1] - before[1])),
                (-1, 1),
                "the turned glider must travel south-west",
            )


if __name__ == "__main__":
    unittest.main()
