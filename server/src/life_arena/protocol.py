"""Binary protocol shared by the server, the desktop client and the web client.

Frames are ``u8 type + u16 payload length`` followed by the payload, all
little-endian.  One WebSocket binary message carries exactly one frame.
Snapshots contain a zlib-compressed arena bitmap plus fixed-size entity and
player records.

The encoders return a complete frame (header included); the decoders take the
payload returned by :func:`decode_frame`.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from enum import IntEnum

PROTOCOL_VERSION = 1
MAX_PAYLOAD = 0xFFFF
MAX_TEXT = 120
MAX_NAME = 24
MAX_ROOM_CODE = 8
MAX_BITMAP_CELLS = 512 * 512

# Wire values for the room mode / format enums (kept independent of config.py).
MODE_ARCADE = 0
MODE_PURIST = 1
FORMAT_DUEL = 0
FORMAT_FFA = 1
FORMAT_TEAMS = 2
VALID_MODES = (MODE_ARCADE, MODE_PURIST)
VALID_FORMATS = (FORMAT_DUEL, FORMAT_FFA, FORMAT_TEAMS)


class ProtocolError(ValueError):
    """Invalid frame, truncated payload or out-of-range field."""


class MsgType(IntEnum):
    HELLO = 0x01
    JOIN = 0x02
    INPUT = 0x03
    PING = 0x04
    CHAT = 0x05
    WELCOME = 0x81
    ROOM_STATE = 0x82
    SNAPSHOT = 0x83
    EVENT = 0x84
    PONG = 0x85
    ERROR = 0xFF


class ClientKind(IntEnum):
    DESKTOP = 0
    WEB = 1
    BOT = 2


class Phase(IntEnum):
    LOBBY = 0
    COUNTDOWN = 1
    RUNNING = 2
    SUDDEN_DEATH = 3
    FINISHED = 4


class EntityKind(IntEnum):
    SHIP = 0
    PROJECTILE = 1
    STRUCTURE = 2
    POWERUP = 3


class EventKind(IntEnum):
    KILL = 0
    BUILD = 1
    DESTROY = 2
    POWERUP = 3
    JOIN = 4
    LEAVE = 5
    CHAT = 6
    GAME_OVER = 7
    INFO = 8


# ---------------------------------------------------------------------------
# Wire records
# ---------------------------------------------------------------------------

_FRAME = struct.Struct("<BH")
_HELLO = struct.Struct("<HBB")
_JOIN = struct.Struct("<BBB")
_WELCOME = struct.Struct("<HHHHIBBH")
_INPUT = struct.Struct("<IIBBBBhh")
_PING = struct.Struct("<II")
_ROOM_STATE = struct.Struct("<IIBB")
_SNAPSHOT = struct.Struct("<IIBBHHHIH")
_ENTITY = struct.Struct("<HBBBBffBB")
_PLAYER = struct.Struct("<BBHHHHBB")
_EVENT = struct.Struct("<BBBHB")
_ERROR = struct.Struct("<HB")

ENTITY_SIZE = _ENTITY.size
PLAYER_SIZE = _PLAYER.size


@dataclass(frozen=True)
class Hello:
    version: int
    kind: ClientKind
    name: str


@dataclass(frozen=True)
class Join:
    code: str = ""
    mode: int = MODE_ARCADE
    format: int = FORMAT_FFA


@dataclass(frozen=True)
class Welcome:
    player_id: int
    room_id: int
    arena_w: int
    arena_h: int
    tick: int
    mode: int = MODE_ARCADE
    format: int = FORMAT_FFA
    duration_s: int = 300


@dataclass(frozen=True)
class Input:
    sequence: int
    tick: int
    move: int = 0
    aim: int = 0
    actions: int = 0
    build_id: int = 0
    build_x: int = 0
    build_y: int = 0


@dataclass(frozen=True)
class Ping:
    client_time_ms: int
    client_tick: int


@dataclass(frozen=True)
class Pong:
    client_time_ms: int
    server_tick: int


@dataclass(frozen=True)
class EntityState:
    id: int
    kind: int
    owner: int = 255
    shape: int = 0
    flags: int = 0
    x: float = 0.0
    y: float = 0.0
    direction: int = 0
    hp_pct: int = 100


@dataclass(frozen=True)
class PlayerState:
    id: int
    team: int = 0
    hp: int = 100
    energy: int = 100
    score: int = 0
    respawn_ms: int = 0
    kills: int = 0
    deaths: int = 0


@dataclass(frozen=True)
class Snapshot:
    tick: int
    time_left_ms: int
    phase: int
    arena_w: int
    arena_h: int
    world: bytes
    entities: tuple[EntityState, ...] = ()
    players: tuple[PlayerState, ...] = ()


@dataclass(frozen=True)
class RoomState:
    tick: int
    time_left_ms: int
    phase: int
    players: tuple[PlayerState, ...] = ()


@dataclass(frozen=True)
class Event:
    kind: int
    actor: int = 255
    target: int = 255
    value: int = 0
    text: str = ""


@dataclass(frozen=True)
class ErrorMsg:
    code: int
    message: str


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------


def encode_frame(msg_type: MsgType | int, payload: bytes) -> bytes:
    value = int(msg_type)
    if not 0 <= value <= 0xFF:
        raise ProtocolError("message type out of range")
    if len(payload) > MAX_PAYLOAD:
        raise ProtocolError("payload larger than %d bytes" % MAX_PAYLOAD)
    return _FRAME.pack(value, len(payload)) + payload


def decode_frame(data: bytes) -> tuple[MsgType, bytes]:
    if len(data) < _FRAME.size:
        raise ProtocolError("truncated frame header")
    raw_type, length = _FRAME.unpack_from(data)
    if len(data) != _FRAME.size + length:
        raise ProtocolError("frame length mismatch")
    try:
        msg_type = MsgType(raw_type)
    except ValueError as exc:
        raise ProtocolError("unknown message type 0x%02x" % raw_type) from exc
    return msg_type, data[_FRAME.size:]


def _u8(value: int, field: str) -> int:
    if not 0 <= value <= 0xFF:
        raise ProtocolError("%s must fit in u8" % field)
    return value


def _u16(value: int, field: str) -> int:
    if not 0 <= value <= 0xFFFF:
        raise ProtocolError("%s must fit in u16" % field)
    return value


def _u32(value: int, field: str) -> int:
    if not 0 <= value <= 0xFFFFFFFF:
        raise ProtocolError("%s must fit in u32" % field)
    return value


def _i16(value: int, field: str) -> int:
    if not -0x8000 <= value <= 0x7FFF:
        raise ProtocolError("%s must fit in i16" % field)
    return value


def _text_bytes(text: str, limit: int, field: str) -> bytes:
    if not isinstance(text, str):
        raise ProtocolError("%s must be a string" % field)
    raw = text.encode("utf-8")
    if len(raw) > limit:
        raise ProtocolError("%s is longer than %d bytes" % (field, limit))
    return raw


def _read_text(
    payload: bytes, offset: int, limit: int, field: str
) -> tuple[str, int]:
    if offset >= len(payload):
        raise ProtocolError("missing %s length" % field)
    size = payload[offset]
    offset += 1
    if size > limit or offset + size > len(payload):
        raise ProtocolError("invalid %s length" % field)
    try:
        text = payload[offset:offset + size].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ProtocolError("invalid UTF-8 in %s" % field) from exc
    return text, offset + size


def _read_exact(payload: bytes, offset: int, size: int, field: str) -> None:
    if offset + size != len(payload):
        raise ProtocolError("unexpected trailing bytes in %s" % field)


# ---------------------------------------------------------------------------
# HELLO
# ---------------------------------------------------------------------------


def encode_hello(
    name: str,
    kind: ClientKind = ClientKind.DESKTOP,
    version: int = PROTOCOL_VERSION,
) -> bytes:
    raw = _text_bytes(name, MAX_NAME, "name")
    payload = _HELLO.pack(version, int(kind), len(raw)) + raw
    return encode_frame(MsgType.HELLO, payload)


def decode_hello(payload: bytes) -> Hello:
    if len(payload) < _HELLO.size:
        raise ProtocolError("truncated HELLO")
    version, kind_value, name_len = _HELLO.unpack_from(payload)
    if name_len > MAX_NAME or _HELLO.size + name_len != len(payload):
        raise ProtocolError("invalid HELLO name length")
    try:
        kind = ClientKind(kind_value)
    except ValueError as exc:
        raise ProtocolError("unknown client kind %d" % kind_value) from exc
    try:
        name = payload[_HELLO.size:].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ProtocolError("invalid UTF-8 in name") from exc
    return Hello(version=version, kind=kind, name=name)


# ---------------------------------------------------------------------------
# JOIN / WELCOME
# ---------------------------------------------------------------------------


def encode_join(join: Join) -> bytes:
    code = _text_bytes(join.code, MAX_ROOM_CODE, "room code")
    try:
        code.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ProtocolError("room code must be ASCII") from exc
    if join.mode not in VALID_MODES:
        raise ProtocolError("invalid mode")
    if join.format not in VALID_FORMATS:
        raise ProtocolError("invalid format")
    payload = _JOIN.pack(len(code), join.mode, join.format) + code
    return encode_frame(MsgType.JOIN, payload)


def decode_join(payload: bytes) -> Join:
    if len(payload) < _JOIN.size:
        raise ProtocolError("truncated JOIN")
    code_len, mode, fmt = _JOIN.unpack_from(payload)
    if code_len > MAX_ROOM_CODE or _JOIN.size + code_len != len(payload):
        raise ProtocolError("invalid JOIN code length")
    if mode not in VALID_MODES:
        raise ProtocolError("invalid mode")
    if fmt not in VALID_FORMATS:
        raise ProtocolError("invalid format")
    try:
        code = payload[_JOIN.size:].decode("ascii")
    except UnicodeDecodeError as exc:
        raise ProtocolError("room code must be ASCII") from exc
    return Join(code=code, mode=mode, format=fmt)


def encode_welcome(welcome: Welcome) -> bytes:
    if welcome.mode not in VALID_MODES:
        raise ProtocolError("invalid mode")
    if welcome.format not in VALID_FORMATS:
        raise ProtocolError("invalid format")
    payload = _WELCOME.pack(
        _u16(welcome.player_id, "player_id"),
        _u16(welcome.room_id, "room_id"),
        _u16(welcome.arena_w, "arena_w"),
        _u16(welcome.arena_h, "arena_h"),
        _u32(welcome.tick, "tick"),
        welcome.mode,
        welcome.format,
        _u16(welcome.duration_s, "duration_s"),
    )
    return encode_frame(MsgType.WELCOME, payload)


def decode_welcome(payload: bytes) -> Welcome:
    if len(payload) != _WELCOME.size:
        raise ProtocolError("invalid WELCOME size")
    (
        player_id,
        room_id,
        arena_w,
        arena_h,
        tick,
        mode,
        fmt,
        duration_s,
    ) = _WELCOME.unpack(payload)
    if mode not in VALID_MODES or fmt not in VALID_FORMATS:
        raise ProtocolError("invalid WELCOME mode/format")
    return Welcome(
        player_id=player_id,
        room_id=room_id,
        arena_w=arena_w,
        arena_h=arena_h,
        tick=tick,
        mode=mode,
        format=fmt,
        duration_s=duration_s,
    )


# ---------------------------------------------------------------------------
# INPUT / PING / PONG / CHAT
# ---------------------------------------------------------------------------


def encode_input(inp: Input) -> bytes:
    payload = _INPUT.pack(
        _u32(inp.sequence, "sequence"),
        _u32(inp.tick, "tick"),
        _u8(inp.move, "move"),
        _u8(inp.aim, "aim"),
        _u8(inp.actions, "actions"),
        _u8(inp.build_id, "build_id"),
        _i16(inp.build_x, "build_x"),
        _i16(inp.build_y, "build_y"),
    )
    return encode_frame(MsgType.INPUT, payload)


def decode_input(payload: bytes) -> Input:
    if len(payload) != _INPUT.size:
        raise ProtocolError("invalid INPUT size")
    seq, tick, move, aim, actions, build_id, bx, by = _INPUT.unpack(payload)
    return Input(
        sequence=seq,
        tick=tick,
        move=move,
        aim=aim,
        actions=actions,
        build_id=build_id,
        build_x=bx,
        build_y=by,
    )


def encode_ping(ping: Ping) -> bytes:
    return encode_frame(
        MsgType.PING,
        _PING.pack(_u32(ping.client_time_ms, "client_time_ms"),
                   _u32(ping.client_tick, "client_tick")),
    )


def decode_ping(payload: bytes) -> Ping:
    if len(payload) != _PING.size:
        raise ProtocolError("invalid PING size")
    client_time_ms, client_tick = _PING.unpack(payload)
    return Ping(client_time_ms=client_time_ms, client_tick=client_tick)


def encode_pong(pong: Pong) -> bytes:
    return encode_frame(
        MsgType.PONG,
        _PING.pack(_u32(pong.client_time_ms, "client_time_ms"),
                   _u32(pong.server_tick, "server_tick")),
    )


def decode_pong(payload: bytes) -> Pong:
    if len(payload) != _PING.size:
        raise ProtocolError("invalid PONG size")
    client_time_ms, server_tick = _PING.unpack(payload)
    return Pong(client_time_ms=client_time_ms, server_tick=server_tick)


def encode_chat(text: str) -> bytes:
    raw = _text_bytes(text, MAX_TEXT, "chat")
    return encode_frame(MsgType.CHAT, bytes((len(raw),)) + raw)


def decode_chat(payload: bytes) -> str:
    text, offset = _read_text(payload, 0, MAX_TEXT, "chat")
    _read_exact(payload, offset, 0, "CHAT")
    return text


# ---------------------------------------------------------------------------
# ROOM_STATE
# ---------------------------------------------------------------------------


def _encode_player(player: PlayerState) -> bytes:
    return _PLAYER.pack(
        _u8(player.id, "player id"),
        _u8(player.team, "team"),
        _u16(player.hp, "hp"),
        _u16(player.energy, "energy"),
        _u16(player.score, "score"),
        _u16(player.respawn_ms, "respawn_ms"),
        _u8(player.kills, "kills"),
        _u8(player.deaths, "deaths"),
    )


def _decode_player(payload: bytes, offset: int) -> tuple[PlayerState, int]:
    if offset + _PLAYER.size > len(payload):
        raise ProtocolError("truncated player record")
    values = _PLAYER.unpack_from(payload, offset)
    return PlayerState(*values), offset + _PLAYER.size


def encode_room_state(state: RoomState) -> bytes:
    payload = bytearray(
        _ROOM_STATE.pack(
            _u32(state.tick, "tick"),
            _u32(state.time_left_ms, "time_left_ms"),
            _u8(state.phase, "phase"),
            _u8(len(state.players), "player count"),
        )
    )
    for player in state.players:
        payload.extend(_encode_player(player))
    return encode_frame(MsgType.ROOM_STATE, bytes(payload))


def decode_room_state(payload: bytes) -> RoomState:
    if len(payload) < _ROOM_STATE.size:
        raise ProtocolError("truncated ROOM_STATE")
    tick, time_left_ms, phase, count = _ROOM_STATE.unpack_from(payload)
    offset = _ROOM_STATE.size
    if offset + count * PLAYER_SIZE != len(payload):
        raise ProtocolError("invalid ROOM_STATE player count")
    players = []
    for _ in range(count):
        player, offset = _decode_player(payload, offset)
        players.append(player)
    return RoomState(
        tick=tick,
        time_left_ms=time_left_ms,
        phase=phase,
        players=tuple(players),
    )


# ---------------------------------------------------------------------------
# SNAPSHOT
# ---------------------------------------------------------------------------


def _encode_entity(entity: EntityState) -> bytes:
    if not 0 <= entity.hp_pct <= 100:
        raise ProtocolError("hp_pct must be between 0 and 100")
    return _ENTITY.pack(
        _u16(entity.id, "entity id"),
        _u8(entity.kind, "kind"),
        _u8(entity.owner, "owner"),
        _u8(entity.shape, "shape"),
        _u8(entity.flags, "flags"),
        float(entity.x),
        float(entity.y),
        _u8(entity.direction, "direction"),
        entity.hp_pct,
    )


def encode_snapshot(snapshot: Snapshot) -> bytes:
    expected = snapshot.arena_w * snapshot.arena_h
    if expected <= 0 or expected > MAX_BITMAP_CELLS:
        raise ProtocolError("invalid arena dimensions")
    if len(snapshot.world) != expected:
        raise ProtocolError("world bitmap has the wrong size")
    if len(snapshot.entities) > 0xFFFF or len(snapshot.players) > 0xFF:
        raise ProtocolError("too many records in snapshot")

    compressed = zlib.compress(bytes(snapshot.world), 6)
    if len(compressed) > MAX_PAYLOAD:
        raise ProtocolError("compressed bitmap does not fit in a frame")

    header = _SNAPSHOT.pack(
        _u32(snapshot.tick, "tick"),
        _u32(snapshot.time_left_ms, "time_left_ms"),
        _u8(snapshot.phase, "phase"),
        _u8(len(snapshot.players), "player count"),
        _u16(len(snapshot.entities), "entity count"),
        _u16(snapshot.arena_w, "arena_w"),
        _u16(snapshot.arena_h, "arena_h"),
        expected,
        len(compressed),
    )
    payload = bytearray(header)
    payload.extend(compressed)
    for entity in snapshot.entities:
        payload.extend(_encode_entity(entity))
    for player in snapshot.players:
        payload.extend(_encode_player(player))
    return encode_frame(MsgType.SNAPSHOT, bytes(payload))


def decode_snapshot(payload: bytes) -> Snapshot:
    if len(payload) < _SNAPSHOT.size:
        raise ProtocolError("truncated SNAPSHOT")
    (
        tick,
        time_left_ms,
        phase,
        player_count,
        entity_count,
        arena_w,
        arena_h,
        raw_len,
        comp_len,
    ) = _SNAPSHOT.unpack_from(payload)

    expected = arena_w * arena_h
    if expected <= 0 or expected > MAX_BITMAP_CELLS or raw_len != expected:
        raise ProtocolError("invalid snapshot dimensions")
    offset = _SNAPSHOT.size
    total = offset + comp_len + entity_count * ENTITY_SIZE + player_count * PLAYER_SIZE
    if total != len(payload):
        raise ProtocolError("snapshot length mismatch")

    compressed = payload[offset:offset + comp_len]
    offset += comp_len
    decompressor = zlib.decompressobj()
    try:
        world = decompressor.decompress(compressed, raw_len + 1)
    except zlib.error as exc:
        raise ProtocolError("invalid compressed bitmap") from exc
    if (
        len(world) != raw_len
        or not decompressor.eof
        or decompressor.unconsumed_tail
        or decompressor.unused_data
    ):
        raise ProtocolError("compressed bitmap does not match its length")

    entities = []
    for _ in range(entity_count):
        if offset + ENTITY_SIZE > len(payload):
            raise ProtocolError("truncated entity record")
        entities.append(EntityState(*_ENTITY.unpack_from(payload, offset)))
        offset += ENTITY_SIZE

    players = []
    for _ in range(player_count):
        player, offset = _decode_player(payload, offset)
        players.append(player)

    return Snapshot(
        tick=tick,
        time_left_ms=time_left_ms,
        phase=phase,
        arena_w=arena_w,
        arena_h=arena_h,
        world=world,
        entities=tuple(entities),
        players=tuple(players),
    )


# ---------------------------------------------------------------------------
# EVENT / ERROR
# ---------------------------------------------------------------------------


def encode_event(event: Event) -> bytes:
    raw = _text_bytes(event.text, MAX_TEXT, "event text")
    payload = _EVENT.pack(
        _u8(event.kind, "event kind"),
        _u8(event.actor, "actor"),
        _u8(event.target, "target"),
        _u16(event.value, "value"),
        len(raw),
    ) + raw
    return encode_frame(MsgType.EVENT, payload)


def decode_event(payload: bytes) -> Event:
    if len(payload) < _EVENT.size:
        raise ProtocolError("truncated EVENT")
    kind, actor, target, value, text_len = _EVENT.unpack_from(payload)
    if text_len > MAX_TEXT or _EVENT.size + text_len != len(payload):
        raise ProtocolError("invalid EVENT text length")
    try:
        text = payload[_EVENT.size:].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ProtocolError("invalid UTF-8 in event") from exc
    return Event(kind=kind, actor=actor, target=target, value=value, text=text)


def encode_error(error: ErrorMsg) -> bytes:
    raw = _text_bytes(error.message, MAX_TEXT, "error message")
    payload = _ERROR.pack(_u16(error.code, "error code"), len(raw)) + raw
    return encode_frame(MsgType.ERROR, payload)


def decode_error(payload: bytes) -> ErrorMsg:
    if len(payload) < _ERROR.size:
        raise ProtocolError("truncated ERROR")
    code, msg_len = _ERROR.unpack_from(payload)
    if msg_len > MAX_TEXT or _ERROR.size + msg_len != len(payload):
        raise ProtocolError("invalid ERROR message length")
    try:
        message = payload[_ERROR.size:].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ProtocolError("invalid UTF-8 in error") from exc
    return ErrorMsg(code=code, message=message)
