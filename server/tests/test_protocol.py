"""Round-trip tests for every message of the binary protocol."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "src")))

from life_arena import protocol as p  # noqa: E402


def roundtrip(encoder, decoder, value):
    frame = encoder(value) if not isinstance(value, tuple) else encoder(*value)
    msg_type, payload = p.decode_frame(frame)
    return msg_type, decoder(payload)


class FrameTests(unittest.TestCase):
    def test_roundtrip(self):
        frame = p.encode_frame(p.MsgType.PING, b"abc")
        msg_type, payload = p.decode_frame(frame)
        self.assertIs(msg_type, p.MsgType.PING)
        self.assertEqual(payload, b"abc")

    def test_truncated_header(self):
        with self.assertRaises(p.ProtocolError):
            p.decode_frame(b"\x01\x02")

    def test_length_mismatch(self):
        frame = p.encode_frame(p.MsgType.PING, b"abc")
        with self.assertRaises(p.ProtocolError):
            p.decode_frame(frame[:-1])
        with self.assertRaises(p.ProtocolError):
            p.decode_frame(frame + b"x")

    def test_unknown_type(self):
        with self.assertRaises(p.ProtocolError):
            p.decode_frame(b"\x99\x00\x00")

    def test_payload_limit(self):
        with self.assertRaises(p.ProtocolError):
            p.encode_frame(p.MsgType.PING, b"x" * (p.MAX_PAYLOAD + 1))


class HandshakeTests(unittest.TestCase):
    def test_hello_roundtrip(self):
        msg_type, hello = roundtrip(
            lambda name: p.encode_hello(name, p.ClientKind.WEB),
            p.decode_hello,
            "José",
        )
        self.assertIs(msg_type, p.MsgType.HELLO)
        self.assertEqual(hello.version, p.PROTOCOL_VERSION)
        self.assertIs(hello.kind, p.ClientKind.WEB)
        self.assertEqual(hello.name, "José")

    def test_hello_rejects_long_names(self):
        with self.assertRaises(p.ProtocolError):
            p.encode_hello("x" * (p.MAX_NAME + 1))

    def test_join_roundtrip(self):
        join = p.Join(code="ABCD12", mode=p.MODE_PURIST,
                      format=p.FORMAT_TEAMS)
        msg_type, decoded = roundtrip(p.encode_join, p.decode_join, join)
        self.assertIs(msg_type, p.MsgType.JOIN)
        self.assertEqual(decoded, join)

    def test_join_public_room(self):
        _, decoded = roundtrip(
            p.encode_join, p.decode_join, p.Join(code="", mode=p.MODE_ARCADE)
        )
        self.assertEqual(decoded.code, "")

    def test_join_rejects_bad_mode(self):
        with self.assertRaises(p.ProtocolError):
            p.encode_join(p.Join(mode=7))

    def test_welcome_roundtrip(self):
        welcome = p.Welcome(
            player_id=3,
            room_id=7,
            arena_w=192,
            arena_h=192,
            tick=123456,
            mode=p.MODE_PURIST,
            format=p.FORMAT_FFA,
            duration_s=600,
        )
        msg_type, decoded = roundtrip(
            p.encode_welcome, p.decode_welcome, welcome
        )
        self.assertIs(msg_type, p.MsgType.WELCOME)
        self.assertEqual(decoded, welcome)


class InputTests(unittest.TestCase):
    def test_input_roundtrip(self):
        inp = p.Input(
            sequence=2**32 - 1,
            tick=999999,
            move=9,
            aim=7,
            actions=3,
            build_id=4,
            build_x=-120,
            build_y=88,
        )
        msg_type, decoded = roundtrip(p.encode_input, p.decode_input, inp)
        self.assertIs(msg_type, p.MsgType.INPUT)
        self.assertEqual(decoded, inp)

    def test_input_rejects_out_of_range_coordinates(self):
        with self.assertRaises(p.ProtocolError):
            p.encode_input(p.Input(1, 0, build_x=40000))

    def test_ping_pong_roundtrip(self):
        ping = p.Ping(client_time_ms=123456, client_tick=42)
        _, decoded = roundtrip(p.encode_ping, p.decode_ping, ping)
        self.assertEqual(decoded, ping)

        pong = p.Pong(client_time_ms=123456, server_tick=99)
        _, decoded = roundtrip(p.encode_pong, p.decode_pong, pong)
        self.assertEqual(decoded, pong)

    def test_chat_roundtrip(self):
        msg_type, text = roundtrip(
            p.encode_chat, p.decode_chat, "salut les pilotes"
        )
        self.assertIs(msg_type, p.MsgType.CHAT)
        self.assertEqual(text, "salut les pilotes")

    def test_chat_rejects_long_messages(self):
        with self.assertRaises(p.ProtocolError):
            p.encode_chat("x" * (p.MAX_TEXT + 1))


class SnapshotTests(unittest.TestCase):
    def make_snapshot(self):
        width, height = 8, 6
        world = bytes(
            1 if (x * 3 + y * 5) % 11 == 0 else 0
            for y in range(height)
            for x in range(width)
        )
        entities = (
            p.EntityState(
                id=7,
                kind=int(p.EntityKind.PROJECTILE),
                owner=2,
                shape=1,
                flags=4,
                x=-1.5,
                y=3.25,
                direction=5,
                hp_pct=90,
            ),
            p.EntityState(
                id=8,
                kind=int(p.EntityKind.STRUCTURE),
                owner=255,
                shape=3,
                flags=0,
                x=12.0,
                y=4.0,
                direction=0,
                hp_pct=30,
            ),
        )
        players = (
            p.PlayerState(id=1, team=0, hp=100, energy=64, score=300,
                          respawn_ms=0, kills=3, deaths=1),
            p.PlayerState(id=2, team=1, hp=0, energy=10, score=150,
                          respawn_ms=1200, kills=1, deaths=3),
        )
        return p.Snapshot(
            tick=1000,
            time_left_ms=250000,
            phase=int(p.Phase.RUNNING),
            arena_w=width,
            arena_h=height,
            world=world,
            entities=entities,
            players=players,
        )

    def test_snapshot_roundtrip(self):
        snapshot = self.make_snapshot()
        msg_type, payload = p.decode_frame(p.encode_snapshot(snapshot))
        self.assertIs(msg_type, p.MsgType.SNAPSHOT)
        decoded = p.decode_snapshot(payload)
        self.assertEqual(decoded.tick, snapshot.tick)
        self.assertEqual(decoded.time_left_ms, snapshot.time_left_ms)
        self.assertEqual(decoded.phase, snapshot.phase)
        self.assertEqual(decoded.arena_w, snapshot.arena_w)
        self.assertEqual(decoded.arena_h, snapshot.arena_h)
        self.assertEqual(decoded.world, snapshot.world)
        self.assertEqual(len(decoded.entities), 2)
        self.assertEqual(decoded.entities[0].id, 7)
        self.assertAlmostEqual(decoded.entities[0].x, -1.5, places=5)
        self.assertAlmostEqual(decoded.entities[0].y, 3.25, places=5)
        self.assertEqual(decoded.entities[0].hp_pct, 90)
        self.assertEqual(decoded.players, snapshot.players)

    def test_snapshot_rejects_wrong_bitmap_size(self):
        snapshot = self.make_snapshot()
        broken = p.Snapshot(
            tick=snapshot.tick,
            time_left_ms=snapshot.time_left_ms,
            phase=snapshot.phase,
            arena_w=snapshot.arena_w,
            arena_h=snapshot.arena_h,
            world=b"\x00" * 10,
        )
        with self.assertRaises(p.ProtocolError):
            p.encode_snapshot(broken)

    def test_snapshot_truncation_is_detected(self):
        payload = p.decode_frame(p.encode_snapshot(self.make_snapshot()))[1]
        with self.assertRaises(p.ProtocolError):
            p.decode_snapshot(payload[:-1])

    def test_entity_hp_is_bounded(self):
        entity = p.EntityState(id=1, kind=0, hp_pct=101)
        snapshot = p.Snapshot(
            tick=0,
            time_left_ms=0,
            phase=0,
            arena_w=2,
            arena_h=2,
            world=b"\x00" * 4,
            entities=(entity,),
        )
        with self.assertRaises(p.ProtocolError):
            p.encode_snapshot(snapshot)


class RoomStateTests(unittest.TestCase):
    def test_room_state_roundtrip(self):
        state = p.RoomState(
            tick=5,
            time_left_ms=180000,
            phase=int(p.Phase.COUNTDOWN),
            players=(
                p.PlayerState(id=1, team=0, hp=100, energy=100, score=0,
                              respawn_ms=0, kills=0, deaths=0),
                p.PlayerState(id=2, team=1, hp=80, energy=40, score=100,
                              respawn_ms=0, kills=1, deaths=0),
            ),
        )
        msg_type, decoded = roundtrip(
            p.encode_room_state, p.decode_room_state, state
        )
        self.assertIs(msg_type, p.MsgType.ROOM_STATE)
        self.assertEqual(decoded, state)


class EventTests(unittest.TestCase):
    def test_event_roundtrip(self):
        event = p.Event(
            kind=int(p.EventKind.KILL),
            actor=1,
            target=2,
            value=100,
            text="Pilot 1 eliminated Pilot 2",
        )
        msg_type, decoded = roundtrip(p.encode_event, p.decode_event, event)
        self.assertIs(msg_type, p.MsgType.EVENT)
        self.assertEqual(decoded, event)

    def test_event_without_text(self):
        _, decoded = roundtrip(
            p.encode_event, p.decode_event, p.Event(kind=int(p.EventKind.JOIN))
        )
        self.assertEqual(decoded.text, "")

    def test_error_roundtrip(self):
        error = p.ErrorMsg(code=1, message="protocol version mismatch")
        msg_type, decoded = roundtrip(p.encode_error, p.decode_error, error)
        self.assertIs(msg_type, p.MsgType.ERROR)
        self.assertEqual(decoded, error)


if __name__ == "__main__":
    unittest.main()
