"""Static game data and tuning constants for Life Arena.

Everything here mirrors ``docs/GAME_DESIGN.md``.  The module has no dependency
on the network, the server loop or the C engine, so tests and tools can import
it freely.  Buildable order defines the wire ``build_id``.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

# ---------------------------------------------------------------------------
# Time and sizing
# ---------------------------------------------------------------------------

TICK_HZ = 30
SNAPSHOT_HZ = 15
TICK_DT_S = 1.0 / TICK_HZ

MIN_PLAYERS = 2
MAX_PLAYERS = 10
DURATIONS_S = (180, 300, 600)
DEFAULT_DURATION_S = 300
COUNTDOWN_S = 10
SUDDEN_DEATH_S = 60

ARENA_MIN = 64
ARENA_MAX = 512
MAX_STRUCTURES_PER_PLAYER = 12
BUILD_RANGE_CELLS = 7
BUILD_COOLDOWN_S = 0.3


def arena_size_for(players: int) -> tuple[int, int]:
    """Pick a square arena size for a player count."""
    if players < 1 or players > MAX_PLAYERS:
        raise ValueError("players must be between 1 and %d" % MAX_PLAYERS)
    if players <= 4:
        return (160, 160)
    if players <= 8:
        return (192, 192)
    return (224, 224)


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class PilotMode(str, Enum):
    ARCADE = "arcade"
    PURIST = "purist"


class MatchFormat(str, Enum):
    DUEL = "duel"
    FFA = "ffa"
    TEAMS = "teams"


# ---------------------------------------------------------------------------
# Combat and economy
# ---------------------------------------------------------------------------

ENERGY_MAX = 100
ENERGY_REGEN_S = 10.0
FIRE_COST = 8
KILL_ENERGY = 20
STRUCTURE_KILL_ENERGY = 8
POWERUP_ENERGY = 5

SCORE_KILL = 100
SCORE_ASSIST = 50
SCORE_STRUCTURE = 25
SCORE_POWERUP = 5
SCORE_LIMIT_FFA = 1200

RESPAWN_S = 3.0
SPAWN_PROTECTION_S = 1.5

PROJECTILE_DAMAGE = 22
PROJECTILE_TTL_S = 2.5
PROJECTILE_SPEED_CELLS_S = TICK_HZ / 4.0  # c/4 at 30 Hz = 7.5 cells/s
FIRE_COOLDOWN_S = 0.4

SEED_DAMAGE_PER_S = 8.0
MINE_DAMAGE = 60
MINE_RADIUS_CELLS = 5
SUDDEN_DEATH_DAMAGE_PER_S = 20.0

POWERUP_INTERVAL_S = 45.0
POWERUP_ANNOUNCE_S = 5.0

# Purist mode: steering uses a 3-cell L fin placed at a precise generation.
# Coordinates are relative to a south-east glider anchored at its phase-0
# bounding box; rotate/mirror for the other headings and turn directions.
TURN_COOLDOWN_S = 2.0
TURN_COST = 10
GLIDER_FIN_TURN = ((2, 3), (3, 2), (3, 3))


@dataclass(frozen=True)
class ShipStats:
    """Numbers shared by both piloting modes."""

    max_hp: int = 100
    speed_cells_s: float = 6.0
    fire_cooldown_s: float = FIRE_COOLDOWN_S
    projectile_damage: int = PROJECTILE_DAMAGE
    projectile_ttl_s: float = PROJECTILE_TTL_S
    respawn_s: float = RESPAWN_S
    spawn_protection_s: float = SPAWN_PROTECTION_S
    max_energy: int = ENERGY_MAX
    energy_regen_s: float = ENERGY_REGEN_S

    def __post_init__(self) -> None:
        if self.max_hp <= 0:
            raise ValueError("max_hp must be positive")
        if self.speed_cells_s <= 0:
            raise ValueError("speed_cells_s must be positive")
        if self.fire_cooldown_s <= 0:
            raise ValueError("fire_cooldown_s must be positive")
        if self.projectile_ttl_s <= 0:
            raise ValueError("projectile_ttl_s must be positive")
        if self.max_energy <= 0:
            raise ValueError("max_energy must be positive")


SHIP = ShipStats()


@dataclass(frozen=True)
class MatchConfig:
    """Validated room configuration."""

    format: MatchFormat = MatchFormat.FFA
    pilot_mode: PilotMode = PilotMode.ARCADE
    duration_s: int = DEFAULT_DURATION_S
    max_players: int = MAX_PLAYERS
    arena_width: int = 224
    arena_height: int = 224

    def __post_init__(self) -> None:
        if not isinstance(self.format, MatchFormat):
            object.__setattr__(self, "format", MatchFormat(self.format))
        if not isinstance(self.pilot_mode, PilotMode):
            object.__setattr__(self, "pilot_mode", PilotMode(self.pilot_mode))
        if self.duration_s not in DURATIONS_S:
            raise ValueError("duration_s must be one of %r" % (DURATIONS_S,))
        if not MIN_PLAYERS <= self.max_players <= MAX_PLAYERS:
            raise ValueError(
                "max_players must be between %d and %d"
                % (MIN_PLAYERS, MAX_PLAYERS)
            )
        if self.format is MatchFormat.DUEL and self.max_players != 2:
            raise ValueError("duel rooms must have exactly 2 players")
        if self.format is MatchFormat.TEAMS and self.max_players % 2:
            raise ValueError("team rooms need an even player count")
        if not ARENA_MIN <= self.arena_width <= ARENA_MAX:
            raise ValueError("arena_width out of range")
        if not ARENA_MIN <= self.arena_height <= ARENA_MAX:
            raise ValueError("arena_height out of range")
        if self.arena_width % 2 or self.arena_height % 2:
            raise ValueError("arena dimensions must be even")

    @classmethod
    def for_players(
        cls,
        players: int,
        *,
        format: MatchFormat = MatchFormat.FFA,
        pilot_mode: PilotMode = PilotMode.ARCADE,
        duration_s: int = DEFAULT_DURATION_S,
    ) -> "MatchConfig":
        width, height = arena_size_for(players)
        return cls(
            format=format,
            pilot_mode=pilot_mode,
            duration_s=duration_s,
            max_players=players,
            arena_width=width,
            arena_height=height,
        )


# ---------------------------------------------------------------------------
# Patterns
# ---------------------------------------------------------------------------

Cell = tuple[int, int]

# A readable 5x5 cruiser used by the Arcade mode.  It is not simulated while
# piloted: it is an entity that leaves its footprint behind when it moves.
ARCADE_SHIP_CELLS: tuple[Cell, ...] = (
    (2, 0),
    (1, 1), (2, 1), (3, 1),
    (0, 2), (1, 2), (2, 2), (3, 2), (4, 2),
    (1, 3), (3, 3),
    (0, 4), (4, 4),
)

GLIDER_CELLS: tuple[Cell, ...] = ((1, 0), (2, 1), (0, 2), (1, 2), (2, 2))
LWSS_CELLS: tuple[Cell, ...] = (
    (1, 0), (4, 0),
    (0, 1),
    (0, 2), (4, 2),
    (0, 3), (1, 3), (2, 3), (3, 3),
)

BLOCK_CELLS: tuple[Cell, ...] = ((0, 0), (1, 0), (0, 1), (1, 1))
EATER_CELLS: tuple[Cell, ...] = (
    (0, 0), (1, 0),
    (0, 1), (2, 1),
    (2, 2),
    (2, 3), (3, 3),
)
R_PENTOMINO_CELLS: tuple[Cell, ...] = ((1, 0), (2, 0), (0, 1), (1, 1), (1, 2))
BEEHIVE_CELLS: tuple[Cell, ...] = (
    (1, 0), (2, 0),
    (0, 1), (3, 1),
    (1, 2), (2, 2),
)
BEACON_CELLS: tuple[Cell, ...] = (
    (0, 0), (1, 0), (0, 1), (1, 1),
    (2, 2), (3, 2), (2, 3), (3, 3),
)
WALL_CELLS: tuple[Cell, ...] = tuple(
    (x + dx, dy)
    for x in (0, 3, 6)
    for dx in (0, 1)
    for dy in (0, 1)
)

# shape id -> cells.  Ids are part of the wire protocol (docs/PROTOCOL.md).
PATTERNS: dict[int, tuple[Cell, ...]] = {
    0: ARCADE_SHIP_CELLS,
    1: GLIDER_CELLS,
    2: LWSS_CELLS,
    3: BLOCK_CELLS,
    4: EATER_CELLS,
    5: R_PENTOMINO_CELLS,
    6: BEEHIVE_CELLS,
    7: BEACON_CELLS,
    8: WALL_CELLS,
    9: (),  # glider gun: deployed as an entity, not a placeable pattern
}

SHAPE_NAMES: dict[int, str] = {
    0: "arcade_ship",
    1: "glider",
    2: "lwss",
    3: "block",
    4: "eater",
    5: "r_pentomino",
    6: "beehive",
    7: "beacon",
    8: "wall",
    9: "glider_gun",
}


def pattern_size(cells: tuple[Cell, ...]) -> tuple[int, int]:
    """Return (width, height) of a normalized pattern."""
    if not cells:
        return (0, 0)
    return (
        1 + max(x for x, _ in cells),
        1 + max(y for _, y in cells),
    )


def rotate_cells(cells: tuple[Cell, ...], quarter_turns: int) -> tuple[Cell, ...]:
    """Rotate a pattern clockwise and normalize it back to (0, 0)."""
    if not cells:
        return ()
    out = tuple(cells)
    for _ in range(quarter_turns % 4):
        out = tuple((y, -x) for x, y in out)
    min_x = min(x for x, _ in out)
    min_y = min(y for _, y in out)
    return tuple((x - min_x, y - min_y) for x, y in out)


# ---------------------------------------------------------------------------
# Buildables
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Buildable:
    key: str
    label: str
    cost: int
    hp: int
    shape: int
    role: str
    blocks_movement: bool = True
    blocks_projectiles: bool = True

    @property
    def cells(self) -> tuple[Cell, ...]:
        return PATTERNS[self.shape]

    def __post_init__(self) -> None:
        if self.cost <= 0 or self.hp <= 0:
            raise ValueError("buildable cost and hp must be positive")
        cells = PATTERNS.get(self.shape)
        if cells is None:
            raise ValueError("unknown shape id %d" % self.shape)
        if not cells:
            raise ValueError("buildable %s has no cells" % self.key)
        if len(set(cells)) != len(cells):
            raise ValueError("buildable %s has duplicate cells" % self.key)


# Order is the wire build_id: do not reorder without bumping the protocol.
BUILDABLES: tuple[Buildable, ...] = (
    Buildable("block", "Block", 10, 30, 3, "wall / glider reflector"),
    Buildable("eater", "Eater", 18, 40, 4, "absorbs gliders"),
    Buildable("wall", "Wall", 24, 60, 8, "wide barrier"),
    Buildable("seed", "R-pentomino", 25, 20, 5, "chaos / area denial",
              blocks_movement=False, blocks_projectiles=False),
    Buildable("mine", "Mine", 20, 25, 6, "proximity explosion"),
    Buildable("beacon", "Beacon", 15, 20, 7, "energy aura"),
)

BUILD_ID_BY_KEY: dict[str, int] = {
    buildable.key: index for index, buildable in enumerate(BUILDABLES)
}
