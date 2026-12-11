"""Purist mode: a real glider, steered by real Life cells.

The avatar is a 5-cell glider living in the B3/S23 grid.  There is no re-seed
and no teleportation: a turn is caused by placing a 3-cell L fin at the precise
generation.  The game queues the turn and places the fin at the exact phase,
because a one-generation window at 30 Hz is far too short for a human.

The recipe table is generated from the validated south-east glider recipe by
rotations/reflections.  See ``docs/GLIDER_STEERING.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from . import config
from .protocol import (
    EntityKind,
    EntityState,
    Event,
    EventKind,
    Phase,
    PlayerState,
    Snapshot,
)
from .world import LifeWorld

Cell = tuple[int, int]
Direction = tuple[int, int]

DIRECTION_NAMES: dict[Direction, str] = {
    (1, 1): "SE",
    (-1, 1): "SW",
    (-1, -1): "NW",
    (1, -1): "NE",
}

# The eight dihedral transforms of the plane.
TRANSFORMS = (
    lambda x, y: (x, y),
    lambda x, y: (-y, x),
    lambda x, y: (-x, -y),
    lambda x, y: (y, -x),
    lambda x, y: (-x, y),
    lambda x, y: (x, -y),
    lambda x, y: (y, x),
    lambda x, y: (-y, -x),
)


def _step(cells: Iterable[Cell]) -> frozenset[Cell]:
    cells = frozenset(cells)
    counts: dict[Cell, int] = {}
    for x, y in cells:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx or dy:
                    neighbour = (x + dx, y + dy)
                    counts[neighbour] = counts.get(neighbour, 0) + 1
    return frozenset(
        cell for cell, count in counts.items()
        if count == 3 or (count == 2 and cell in cells)
    )


def _normalize(cells: Iterable[Cell]) -> frozenset[Cell]:
    cells = frozenset(cells)
    if not cells:
        return frozenset()
    min_x = min(x for x, _ in cells)
    min_y = min(y for _, y in cells)
    return frozenset((x - min_x, y - min_y) for x, y in cells)


def _build_tables():
    """Rotations of the base glider and its right-turn fin recipes.

    Only rotations are used: a right turn preserves the glider's chirality, so
    the player never leaves this four-shape family.  Reflections would encode
    the mirror chirality and left turns, which are not in the prototype yet.
    """
    phase_shapes: dict[tuple[Direction, int], frozenset[Cell]] = {}
    recipes: dict[frozenset[Cell], tuple[tuple[Cell, ...], Direction]] = {}

    base_glider = frozenset(config.GLIDER_CELLS)
    base_fin = frozenset(config.GLIDER_FIN_TURN)

    for transform in TRANSFORMS[:4]:
        glider = {transform(x, y) for x, y in base_glider}
        min_x = min(x for x, _ in glider)
        min_y = min(y for _, y in glider)
        glider_norm = _normalize(glider)

        fin = {transform(x, y) for x, y in base_fin}
        fin_offsets = tuple(sorted(
            (x - min_x, y - min_y) for x, y in fin
        ))
        start_direction = transform(1, 1)
        end_direction = transform(-1, 1)
        recipes[glider_norm] = (fin_offsets, end_direction)

        current = frozenset(glider)
        for phase in range(4):
            phase_shapes[(start_direction, phase)] = _normalize(current)
            current = _step(current)

    return phase_shapes, recipes


PHASE_SHAPES, RECIPES = _build_tables()
VALID_SHAPES = frozenset(PHASE_SHAPES.values())


@dataclass
class PuristPlayer:
    id: int = 0
    name: str = "You"
    turns: int = 0
    energy: float = float(config.ENERGY_MAX)


@dataclass
class GliderState:
    cells: frozenset[Cell]
    shape: frozenset[Cell]
    anchor: Cell
    direction: Direction
    phase: int
    alive: bool = True


class PuristMatch:
    """A solo Purist sandbox: fly a real glider and steer it with fin cells."""

    def __init__(
        self,
        match_config: config.MatchConfig | None = None,
        seed: int = 1,
        countdown_s: float = 3.0,
        world: LifeWorld | None = None,
    ) -> None:
        self.match_config = match_config or config.MatchConfig(
            pilot_mode=config.PilotMode.PURIST
        )
        self.seed = seed
        self.world = world or LifeWorld()
        self.tick_count = 0
        self.running_ticks = 0
        self.duration_ticks = self.match_config.duration_s * config.TICK_HZ
        self.countdown_ticks = max(0, int(countdown_s * config.TICK_HZ))
        self.phase = (
            Phase.RUNNING if self.countdown_ticks == 0 else Phase.COUNTDOWN
        )
        self.events: list[Event] = []
        self.players: dict[int, PuristPlayer] = {}
        self.human: PuristPlayer | None = None
        self.glider: GliderState | None = None
        self.energy = float(config.ENERGY_MAX)
        self.cooldown_ticks = 0
        self.pending_side: str | None = None
        self.pending_recipe: tuple[tuple[Cell, ...], Direction] | None = None
        self.pending_origin: Cell | None = None
        self.cycle_origin: Cell | None = None
        self.turn_result: tuple[Direction, int] | None = None
        self.settle_ticks = 0
        self.respawn_ticks = 0
        self.turns = 0
        self._closed = False

        self._place_obstacles()
        self._spawn_glider()

    # -- lifecycle ---------------------------------------------------------

    def add_player(self, name: str = "You") -> PuristPlayer:
        if self.players:
            raise ValueError("Purist prototype supports one player")
        player = PuristPlayer(id=0, name=name[:24])
        self.players[0] = player
        self.human = player
        return player

    def close(self) -> None:
        if self._closed:
            return
        self.world.close()
        self._closed = True

    def __del__(self) -> None:  # pragma: no cover - best effort
        try:
            self.close()
        except Exception:
            pass

    @property
    def arena_width(self) -> int:
        return self.match_config.arena_width

    @property
    def arena_height(self) -> int:
        return self.match_config.arena_height

    # -- setup -------------------------------------------------------------

    def _place_obstacles(self) -> None:
        width = self.arena_width
        height = self.arena_height
        positions = (
            (width // 4, height // 4),
            (3 * width // 4, height // 3),
            (width // 3, 3 * height // 4),
            (3 * width // 4, 3 * height // 4),
        )
        self.world.set_cells([
            (x + dx, y + dy)
            for x, y in positions
            for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1))
        ])

    def _spawn_glider(self) -> None:
        anchor_x = self.arena_width // 2 - 2
        anchor_y = self.arena_height // 2 - 2
        cells = frozenset(
            (anchor_x + x, anchor_y + y) for x, y in config.GLIDER_CELLS
        )
        self.world.set_cells(list(cells))
        shape = _normalize(cells)
        self.glider = GliderState(
            cells=cells,
            shape=shape,
            anchor=(anchor_x, anchor_y),
            direction=(1, 1),
            phase=0,
            alive=True,
        )
        self.cycle_origin = (anchor_x, anchor_y)
        self.energy = max(50.0, self.energy)
        self.cooldown_ticks = 0
        self.pending_side = None
        self.pending_recipe = None
        self.pending_origin = None
        self.turn_result = None
        self.settle_ticks = 0
        self.respawn_ticks = 0
        self._add_event(EventKind.INFO, text="Glider spawned")

    # -- turning -----------------------------------------------------------

    def queue_turn(self, side: str = "right") -> bool:
        if side != "right":
            return False
        if (self.glider is None or not self.glider.alive
                or self.pending_side is not None
                or self.cooldown_ticks > 0
                or self.energy < config.TURN_COST):
            return False
        self.energy -= config.TURN_COST
        self.pending_side = side
        self.pending_recipe = None
        self.pending_origin = None
        if self.glider.phase == 0:
            self._select_recipe()
        self._add_event(
            EventKind.INFO,
            value=int(self.energy),
            text="Turn queued",
        )
        return True

    def _select_recipe(self) -> None:
        if (self.glider is None or self.pending_side is None
                or self.glider.phase != 0):
            return
        recipe = RECIPES.get(self.glider.shape)
        if recipe is None:
            self.pending_side = None
            self._add_event(
                EventKind.INFO,
                text="No steering recipe for this phase",
            )
            return
        self.pending_recipe = recipe
        self.pending_origin = self.glider.anchor

    def ghost_cells(self) -> tuple[Cell, ...] | None:
        """Cells that will receive the fin during the queued turn."""
        if (self.pending_recipe is None or self.pending_origin is None
                or self.glider is None or not self.glider.alive):
            return None
        if self.glider.phase not in (0, 1):
            return None
        offsets, _ = self.pending_recipe
        origin_x, origin_y = self.pending_origin
        return tuple(
            (origin_x + dx, origin_y + dy) for dx, dy in offsets
        )

    def _place_fin(self) -> None:
        if (self.pending_recipe is None or self.pending_origin is None
                or self.glider is None or self.glider.phase != 1):
            return
        offsets, end_direction = self.pending_recipe
        origin_x, origin_y = self.pending_origin
        cells = [
            (origin_x + dx, origin_y + dy) for dx, dy in offsets
        ]
        self.world.set_cells(cells)
        self.pending_side = None
        self.pending_recipe = None
        self.pending_origin = None
        # The base recipe settles on the phase-3 glider of the new direction.
        # Rotations preserve the phase index.
        self.turn_result = (end_direction, 3)
        self.cooldown_ticks = int(config.TURN_COOLDOWN_S * config.TICK_HZ)
        self.settle_ticks = 2
        self.turns += 1
        self._add_event(
            EventKind.INFO,
            value=len(cells),
            text="Steering fin placed",
        )

    # -- simulation --------------------------------------------------------

    def tick(self) -> None:
        if self.phase is Phase.FINISHED:
            return
        if self.phase is Phase.COUNTDOWN:
            self.countdown_ticks -= 1
            if self.countdown_ticks <= 0:
                self.phase = Phase.RUNNING
            self.tick_count += 1
            return

        if self.glider is None or not self.glider.alive:
            if self.respawn_ticks > 0:
                self.respawn_ticks -= 1
                if self.respawn_ticks == 0:
                    self._spawn_glider()
            self.tick_count += 1
            return

        if (self.pending_side is not None and self.glider.phase == 0
                and self.pending_recipe is None):
            self._select_recipe()
        if (self.pending_recipe is not None
                and self.glider.phase == 1):
            self._place_fin()

        self.world.step()
        self.tick_count += 1
        self._update_glider()

        self.cooldown_ticks = max(0, self.cooldown_ticks - 1)
        self.energy = min(
            float(config.ENERGY_MAX),
            self.energy + config.ENERGY_REGEN_S / config.TICK_HZ,
        )
        self.running_ticks += 1
        if self.running_ticks >= self.duration_ticks:
            self.phase = Phase.FINISHED

    def _update_glider(self) -> None:
        if self.glider is None or not self.glider.alive:
            return
        if self.settle_ticks > 0:
            self.settle_ticks -= 1
            if self.settle_ticks > 0:
                return
            found = self._find_glider()
            result = self.turn_result
            self.turn_result = None
            if (found is None or result is None
                    or not self._apply_found(found, result)):
                self._lose_glider()
            return

        found = self._find_glider()
        if found is None or not self._apply_found(found):
            self._lose_glider()

    def _find_glider(self) -> tuple[frozenset[Cell], int, int] | None:
        assert self.glider is not None
        prev_x, prev_y = self.glider.anchor
        best: tuple[float, frozenset[Cell], int, int] | None = None
        for y0 in range(prev_y - 3, prev_y + 5):
            for x0 in range(prev_x - 3, prev_x + 5):
                cells = frozenset(
                    (x, y)
                    for y in range(y0, y0 + 3)
                    for x in range(x0, x0 + 3)
                    if self.world.get(x, y)
                )
                if len(cells) != 5:
                    continue
                shape = _normalize(cells)
                if shape not in VALID_SHAPES:
                    continue
                distance = (x0 - prev_x) ** 2 + (y0 - prev_y) ** 2
                if best is None or distance < best[0]:
                    best = (distance, cells, x0, y0)
        if best is None:
            return None
        return best[1], best[2], best[3]

    def _apply_found(
        self,
        found: tuple[frozenset[Cell], int, int],
        expected: tuple[Direction, int] | None = None,
    ) -> bool:
        assert self.glider is not None
        cells, x0, y0 = found
        shape = _normalize(cells)
        if expected is None:
            phase = (self.glider.phase + 1) % 4
            direction = self.glider.direction
            if shape != PHASE_SHAPES.get((direction, phase)):
                return False
        else:
            direction, phase = expected
            if shape != PHASE_SHAPES.get((direction, phase)):
                return False

        self.glider.cells = cells
        self.glider.shape = shape
        self.glider.anchor = (x0, y0)
        self.glider.direction = direction
        self.glider.phase = phase
        self.glider.alive = True
        if phase == 0:
            self.cycle_origin = (x0, y0)
        if any(
            x < 0 or y < 0 or x >= self.arena_width or y >= self.arena_height
            for x, y in cells
        ):
            self._lose_glider()
            return False
        return True

    def _lose_glider(self) -> None:
        if self.glider is None:
            return
        self.glider.alive = False
        self.respawn_ticks = int(config.RESPAWN_S * config.TICK_HZ)
        self.pending_side = None
        self.pending_recipe = None
        self.pending_origin = None
        self.turn_result = None
        self.settle_ticks = 0
        self._add_event(EventKind.INFO, text="Glider lost — respawning")

    # -- output ------------------------------------------------------------

    def _add_event(
        self,
        kind: EventKind,
        actor: int = 0,
        target: int = 255,
        value: int = 0,
        text: str = "",
    ) -> None:
        self.events.append(Event(
            kind=int(kind),
            actor=actor,
            target=target,
            value=value,
            text=text,
        ))
        if len(self.events) > 50:
            del self.events[0]

    def pop_events(self) -> tuple[Event, ...]:
        events = tuple(self.events)
        self.events.clear()
        return events

    def standings(self) -> list[PuristPlayer]:
        return [self.human] if self.human is not None else []

    def snapshot(self) -> Snapshot:
        entities: list[EntityState] = []
        if self.glider is not None and self.glider.alive:
            cells = self.glider.cells
            center_x = sum(x for x, _ in cells) / len(cells) + 0.5
            center_y = sum(y for _, y in cells) / len(cells) + 0.5
            entities.append(EntityState(
                id=0,
                kind=int(EntityKind.SHIP),
                owner=0,
                shape=1,
                flags=0,
                x=center_x,
                y=center_y,
                direction=0,
                hp_pct=100,
            ))

        alive = self.glider is not None and self.glider.alive
        players = (
            PlayerState(
                id=0,
                team=0,
                hp=100 if alive else 0,
                energy=max(0, min(0xFFFF, int(round(self.energy)))),
                score=min(0xFFFF, self.turns),
                respawn_ms=max(
                    0,
                    int(self.respawn_ticks * 1000 / config.TICK_HZ),
                ),
                kills=0,
                deaths=0,
            ),
        )
        if self.phase is Phase.FINISHED:
            time_left_ms = 0
        else:
            time_left_ms = max(
                0, self.duration_ticks - self.running_ticks
            ) * 1000 // config.TICK_HZ

        return Snapshot(
            tick=self.tick_count,
            time_left_ms=time_left_ms,
            phase=int(self.phase),
            arena_w=self.arena_width,
            arena_h=self.arena_height,
            world=self.world.dump_rect(
                0, 0, self.arena_width, self.arena_height
            ),
            entities=tuple(entities),
            players=players,
        )

    def direction_name(self) -> str:
        if self.glider is None or not self.glider.alive:
            return "—"
        return DIRECTION_NAMES.get(self.glider.direction, "?")

    def glider_phase(self) -> int:
        if self.glider is None or not self.glider.alive:
            return 0
        return self.glider.phase
