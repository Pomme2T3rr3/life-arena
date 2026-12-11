"""Tests for the deterministic local match simulation."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "src")))

from life_arena import config  # noqa: E402
from life_arena.protocol import (  # noqa: E402
    Input,
    Phase,
    decode_frame,
    decode_snapshot,
    encode_snapshot,
)
from life_arena.simulation import Match  # noqa: E402


class SimulationTests(unittest.TestCase):
    def make_match(self, players=2, duration=180, countdown=0, bots=False):
        cfg = config.MatchConfig.for_players(players, duration_s=duration)
        match = Match(cfg, seed=7, countdown_s=countdown)
        self.addCleanup(match.close)
        for index in range(players):
            match.add_player(
                "P%d" % index,
                is_bot=bots and index > 0,
            )
        return match

    def test_spawn_and_movement_leave_a_trail(self):
        match = self.make_match(2)
        player = match.players[0]
        self.assertIsNotNone(player.ship)
        start_x = player.ship.x
        for tick in range(10):
            match.apply_input(
                0, Input(sequence=tick + 1, tick=match.tick_count, move=8)
            )
            match.tick()
        self.assertGreater(player.ship.x, start_x)
        self.assertGreater(match.world.population, 0)

    def test_firing_a_glider_damages_an_enemy(self):
        match = self.make_match(2)
        shooter = match.players[0]
        target = match.players[1]
        shooter.ship.x, shooter.ship.y = 40, 40
        target.ship.x, target.ship.y = 48, 48
        shooter.spawn_protection_ticks = 0
        target.spawn_protection_ticks = 0

        match.apply_input(
            0, Input(sequence=1, tick=match.tick_count, aim=1, actions=1)
        )
        match.tick()
        self.assertEqual(len(match.projectiles), 1)

        for tick in range(30):
            match.apply_input(
                0,
                Input(
                    sequence=100 + tick,
                    tick=match.tick_count,
                    aim=1,
                    actions=0,
                ),
            )
            match.tick()
        self.assertLess(target.hp, float(config.SHIP.max_hp))

    def test_structure_blocks_movement(self):
        match = self.make_match(2)
        player = match.players[0]
        player.ship.x, player.ship.y = 40, 40
        player.spawn_protection_ticks = 0
        player.energy = 100.0

        match.apply_input(
            0,
            Input(
                sequence=1,
                tick=match.tick_count,
                actions=2,
                build_id=0,
                build_x=48,
                build_y=40,
            ),
        )
        match.tick()
        self.assertEqual(len(match.structures), 1)
        self.assertLess(player.energy, 100.0)

        for tick in range(40):
            match.apply_input(
                0,
                Input(
                    sequence=10 + tick,
                    tick=match.tick_count,
                    move=8,
                ),
            )
            match.tick()
        self.assertEqual(player.ship.x, 43)

    def test_seed_damages_enemies_but_not_its_owner(self):
        match = self.make_match(2)
        owner = match.players[0]
        victim = match.players[1]
        owner.ship.x, owner.ship.y = 35, 35
        victim.ship.x, victim.ship.y = 44, 44
        owner.spawn_protection_ticks = 0
        victim.spawn_protection_ticks = 0
        owner.energy = 100.0
        owner_hp = owner.hp

        match.apply_input(
            0,
            Input(
                sequence=1,
                tick=match.tick_count,
                actions=2,
                build_id=3,
                build_x=40,
                build_y=40,
            ),
        )
        match.tick()
        self.assertEqual(len(match.structures), 1)

        match.run_headless(70)
        self.assertLess(victim.hp, float(config.SHIP.max_hp))
        self.assertEqual(owner.hp, owner_hp)

    def test_respawn_after_death(self):
        match = self.make_match(2)
        killer = match.players[0]
        victim = match.players[1]
        victim.spawn_protection_ticks = 0
        match._damage_ship(victim, 1000, killer.id)
        self.assertIsNone(victim.ship)
        self.assertEqual(victim.deaths, 1)
        self.assertEqual(killer.kills, 1)

        match.run_headless(
            int(config.RESPAWN_S * config.TICK_HZ) + 2
        )
        self.assertIsNotNone(victim.ship)
        self.assertEqual(victim.hp, float(config.SHIP.max_hp))

    def test_bots_are_deterministic(self):
        cfg = config.MatchConfig.for_players(4, duration_s=180)

        first = Match(cfg, seed=99, countdown_s=0)
        second = Match(cfg, seed=99, countdown_s=0)
        self.addCleanup(first.close)
        self.addCleanup(second.close)
        for index in range(4):
            first.add_player("B%d" % index, is_bot=True)
            second.add_player("B%d" % index, is_bot=True)

        first.run_headless(300)
        second.run_headless(300)

        self.assertEqual(first.world.hash, second.world.hash)
        self.assertEqual(
            first.snapshot().world,
            second.snapshot().world,
        )
        self.assertEqual(
            [(p.id, p.score, p.kills, p.deaths)
             for p in first.standings()],
            [(p.id, p.score, p.kills, p.deaths)
             for p in second.standings()],
        )

    def test_snapshot_roundtrips_through_the_protocol(self):
        match = self.make_match(2)
        snapshot = match.snapshot()
        msg_type, payload = decode_frame(encode_snapshot(snapshot))
        decoded = decode_snapshot(payload)
        self.assertEqual(decoded.world, snapshot.world)
        self.assertEqual(decoded.arena_w, snapshot.arena_w)
        self.assertEqual(decoded.arena_h, snapshot.arena_h)
        self.assertEqual(len(decoded.entities), 2)
        self.assertEqual(len(decoded.players), 2)

    def test_match_finishes_after_its_duration(self):
        match = self.make_match(2)
        match.duration_ticks = 5
        match.run_headless(6)
        self.assertIs(match.phase, Phase.FINISHED)
        self.assertEqual(match.snapshot().time_left_ms, 0)

    def test_countdown_delays_the_running_phase(self):
        match = self.make_match(2, countdown=1)
        self.assertIs(match.phase, Phase.COUNTDOWN)
        match.run_headless(1)
        self.assertIs(match.phase, Phase.COUNTDOWN)
        match.run_headless(config.TICK_HZ)
        self.assertIs(match.phase, Phase.RUNNING)


if __name__ == "__main__":
    unittest.main()
