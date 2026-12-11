"""Tests for the Purist glider sandbox."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "src")))

from life_arena import config  # noqa: E402
from life_arena.protocol import (  # noqa: E402
    decode_frame,
    decode_snapshot,
    encode_snapshot,
)
from life_arena.purist import (  # noqa: E402
    PHASE_SHAPES,
    RECIPES,
    PuristMatch,
    _normalize,
)


class PuristTests(unittest.TestCase):
    def make_match(self, countdown=0):
        cfg = config.MatchConfig.for_players(
            2,
            pilot_mode=config.PilotMode.PURIST,
            duration_s=180,
        )
        match = PuristMatch(cfg, seed=1, countdown_s=countdown)
        self.addCleanup(match.close)
        match.add_player("Pilot")
        return match

    def test_table_contains_glider_phases_and_turn_recipes(self):
        base = _normalize(config.GLIDER_CELLS)
        self.assertEqual(PHASE_SHAPES[((1, 1), 0)], base)
        self.assertIn(base, RECIPES)
        self.assertEqual(len(PHASE_SHAPES), 16)

    def test_spawn_and_snapshot(self):
        match = self.make_match()
        self.assertIsNotNone(match.glider)
        self.assertTrue(match.glider.alive)
        self.assertEqual(match.glider.direction, (1, 1))
        self.assertEqual(match.glider.phase, 0)
        self.assertEqual(len(match.glider.cells), 5)

        snapshot = match.snapshot()
        self.assertEqual(snapshot.arena_w, match.arena_width)
        self.assertEqual(len(snapshot.world),
                         match.arena_width * match.arena_height)
        self.assertEqual(len(snapshot.entities), 1)
        self.assertEqual(snapshot.entities[0].kind, 0)
        self.assertEqual(len(snapshot.players), 1)

        msg_type, payload = decode_frame(encode_snapshot(snapshot))
        decoded = decode_snapshot(payload)
        self.assertEqual(decoded.world, snapshot.world)
        self.assertEqual(len(decoded.entities), 1)

    def test_glider_moves_naturally_and_stays_a_glider(self):
        match = self.make_match()
        start = match.glider.cells
        for _ in range(20):
            match.tick()
        self.assertTrue(match.glider.alive)
        self.assertEqual(match.glider.direction, (1, 1))
        self.assertNotEqual(match.glider.cells, start)
        self.assertEqual(len(match.glider.cells), 5)

    def test_queued_turn_places_the_fin_and_turns_the_glider(self):
        match = self.make_match()
        self.assertTrue(match.queue_turn("right"))
        ghost = match.ghost_cells()
        self.assertIsNotNone(ghost)
        self.assertEqual(len(ghost), 3)

        # phase 0 -> phase 1
        match.tick()
        self.assertEqual(match.glider.phase, 1)
        self.assertEqual(match.ghost_cells(), ghost)

        # place the fin, then let the two-generation interaction settle
        match.tick()
        match.tick()
        self.assertTrue(match.glider.alive)
        self.assertEqual(match.glider.direction, (-1, 1))
        self.assertEqual(match.turns, 1)
        self.assertIsNone(match.ghost_cells())
        self.assertEqual(match.direction_name(), "SW")

    def test_turn_has_a_cooldown_and_costs_energy(self):
        match = self.make_match()
        before = match.energy
        self.assertTrue(match.queue_turn("right"))
        self.assertAlmostEqual(match.energy, before - config.TURN_COST)
        for _ in range(3):
            match.tick()
        self.assertFalse(match.queue_turn("right"))
        for _ in range(int(config.TURN_COOLDOWN_S * config.TICK_HZ) + 1):
            match.tick()
        self.assertTrue(match.queue_turn("right"))

    def test_left_turn_is_not_available_in_the_prototype(self):
        match = self.make_match()
        self.assertFalse(match.queue_turn("left"))

    def test_lost_glider_respawns(self):
        match = self.make_match()
        match._lose_glider()
        self.assertFalse(match.glider.alive)
        for _ in range(int(config.RESPAWN_S * config.TICK_HZ) + 2):
            match.tick()
        self.assertTrue(match.glider.alive)
        self.assertEqual(match.glider.direction, (1, 1))

    def test_countdown_delays_the_glider(self):
        match = self.make_match(countdown=1)
        start = match.glider.cells
        for _ in range(config.TICK_HZ):
            match.tick()
        self.assertEqual(match.glider.cells, start)
        self.assertEqual(match.phase.name, "RUNNING")


if __name__ == "__main__":
    unittest.main()
