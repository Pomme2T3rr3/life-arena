"""Deterministic local arena simulation (M1).

The desktop prototype and the future network server both use this module.  It
is deliberately free of I/O: callers feed :class:`protocol.Input` objects and
read :class:`protocol.Snapshot` objects.  One tick is 1/30 s.

The Life grid is the terrain (trails, seeds, structures) while combat is
resolved on a separate entity layer, as described in ``docs/ARCHITECTURE.md``.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from . import config
from .protocol import (
    EntityKind,
    EntityState,
    Event,
    EventKind,
    Input,
    Phase,
    PlayerState,
    Snapshot,
)
from .world import LifeWorld

# Diagonal glider headings: 0=SE, 1=SW, 2=NW, 3=NE.  Screen y grows downward.
DIAGONALS = ((1, 1), (-1, 1), (-1, -1), (1, -1))

# 8-direction aim (0=E, clockwise) mapped to the nearest glider diagonal.
AIM_TO_DIRECTION = (0, 0, 0, 1, 1, 1, 2, 3)

MAX_EVENTS = 100


def aim_for_vector(dx: float, dy: float) -> int:
    """Quantize a screen-space vector to the 8-direction aim byte."""
    if dx == 0 and dy == 0:
        return 0
    angle = math.atan2(dy, dx)
    return int(round(angle / (math.pi / 4.0))) % 8


@dataclass
class Ship:
    player_id: int
    x: int
    y: int
    aim: int = 1
    move_credit: float = 0.0
    trail_counter: int = 0


@dataclass
class Projectile:
    id: int
    owner: int
    x: float
    y: float
    direction: int
    ttl: int = int(config.PROJECTILE_TTL_S * config.TICK_HZ)


@dataclass
class Structure:
    id: int
    owner: int
    build_id: int
    x: int
    y: int
    hp: int
    max_hp: int
    blocks_movement: bool
    blocks_projectiles: bool
    age: int = 0
    seed_radius: float = 0.0

    @property
    def buildable(self) -> config.Buildable:
        return config.BUILDABLES[self.build_id]

    @property
    def cells(self) -> tuple[tuple[int, int], ...]:
        return tuple(
            (self.x + x, self.y + y) for x, y in self.buildable.cells
        )


@dataclass
class Player:
    id: int
    name: str
    is_bot: bool
    team: int = 0
    hp: float = float(config.SHIP.max_hp)
    energy: float = float(config.ENERGY_MAX)
    score: int = 0
    kills: int = 0
    deaths: int = 0
    respawn_ticks: int = 0
    spawn_protection_ticks: int = 0
    fire_cooldown: int = 0
    build_cooldown: int = 0
    ram_cooldown: int = 0
    last_sequence: int = -1
    last_build_pressed: bool = False
    input: Input = field(default_factory=lambda: Input(0, 0))
    ship: Ship | None = None
    bot: "BotBrain | None" = None


class BotBrain:
    """A deterministic, deliberately simple opponent for the M1 prototype."""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.sequence = 0
        self.next_build_tick = self.rng.randint(90, 180)

    def think(self, match: "Match", player: Player) -> Input:
        sequence = self.sequence
        self.sequence += 1
        ship = player.ship
        if ship is None:
            return Input(sequence, match.tick_count)

        enemies = [
            p for p in match.players.values()
            if p.id != player.id and p.ship is not None
        ]
        if not enemies:
            return Input(sequence, match.tick_count)

        target = min(
            enemies,
            key=lambda p: (
                (p.ship.x - ship.x) ** 2 + (p.ship.y - ship.y) ** 2
            ),
        )
        assert target.ship is not None
        dx = (target.ship.x + 2.5) - (ship.x + 2.5)
        dy = (target.ship.y + 2.5) - (ship.y + 2.5)
        distance = math.hypot(dx, dy)

        move = 0
        if distance > 22:
            if abs(dx) >= abs(dy):
                move = 8 if dx > 0 else 4
            else:
                move = 2 if dy > 0 else 1
        elif distance < 8:
            if abs(dx) >= abs(dy):
                move = 4 if dx > 0 else 8
            else:
                move = 1 if dy > 0 else 2
        else:
            # Strafe to make the bot less of a stationary target.
            if abs(dx) >= abs(dy):
                move = 2 if self.rng.random() < 0.5 else 1
            else:
                move = 8 if self.rng.random() < 0.5 else 4

        aim = aim_for_vector(dx, dy)
        actions = 1 if distance < 90 else 0
        build_id = 0
        build_x = 0
        build_y = 0

        if (match.tick_count >= self.next_build_tick
                and player.energy >= 20):
            # Put a block ahead of the bot, outside its own footprint.
            step_x = 5 if dx >= 0 else -5
            step_y = 3 if dy >= 0 else -3
            build_x = max(1, min(match.match_config.arena_width - 2,
                                 ship.x + step_x))
            build_y = max(1, min(match.match_config.arena_height - 2,
                                 ship.y + step_y))
            build_id = 0
            actions |= 2
            self.next_build_tick = match.tick_count + self.rng.randint(
                120, 240
            )

        return Input(
            sequence=sequence,
            tick=match.tick_count,
            move=move,
            aim=aim,
            actions=actions,
            build_id=build_id,
            build_x=build_x,
            build_y=build_y,
        )


class Match:
    """One authoritative match.  Call :meth:`tick` at 30 Hz."""

    def __init__(
        self,
        match_config: config.MatchConfig | None = None,
        seed: int = 1,
        countdown_s: float = 3.0,
        world: LifeWorld | None = None,
    ) -> None:
        self.match_config = match_config or config.MatchConfig()
        self.seed = seed
        self.rng = random.Random(seed)
        self.world = world or LifeWorld()
        self.tick_count = 0
        self.running_ticks = 0
        self.duration_ticks = self.match_config.duration_s * config.TICK_HZ
        self.countdown_ticks = max(0, int(countdown_s * config.TICK_HZ))
        self.phase = (
            Phase.RUNNING if self.countdown_ticks == 0 else Phase.COUNTDOWN
        )
        self.players: dict[int, Player] = {}
        self.ships: dict[int, Ship] = {}
        self.projectiles: dict[int, Projectile] = {}
        self.structures: dict[int, Structure] = {}
        self.events: list[Event] = []
        self.next_player_id = 0
        self.next_entity_id = 1
        self.spawn_slots = self._make_spawn_slots()
        self.spawn_cursor = 0
        self._closed = False

    # -- lifecycle ---------------------------------------------------------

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

    # -- players -----------------------------------------------------------

    @property
    def arena_width(self) -> int:
        return self.match_config.arena_width

    @property
    def arena_height(self) -> int:
        return self.match_config.arena_height

    def add_player(
        self,
        name: str,
        is_bot: bool = False,
        team: int | None = None,
    ) -> Player:
        if len(self.players) >= self.match_config.max_players:
            raise ValueError("room is full")
        player_id = self.next_player_id
        self.next_player_id += 1
        if team is None:
            if self.match_config.format is config.MatchFormat.TEAMS:
                team = player_id % 2
            else:
                team = 0
        player = Player(
            id=player_id,
            name=name[:24],
            is_bot=is_bot,
            team=team,
        )
        self.players[player_id] = player
        if is_bot:
            player.bot = BotBrain(self.seed * 1000 + player_id)
        self._spawn(player)
        return player

    def add_bots(self, count: int, prefix: str = "Bot") -> list[Player]:
        return [
            self.add_player("%s %d" % (prefix, i + 1), is_bot=True)
            for i in range(count)
        ]

    def _make_spawn_slots(self) -> list[tuple[int, int]]:
        width = self.arena_width
        height = self.arena_height
        fractions = (
            # Prototype: the first player starts near the centre for a better
            # solo opening; the other slots are spread around the arena.
            (0.50, 0.50),
            (0.12, 0.12),
            (0.88, 0.12),
            (0.12, 0.88),
            (0.88, 0.88),
            (0.50, 0.08),
            (0.50, 0.92),
            (0.08, 0.50),
            (0.92, 0.50),
            (0.30, 0.30),
            (0.70, 0.70),
        )
        slots = []
        for fx, fy in fractions:
            x = int(fx * width) - 2
            y = int(fy * height) - 2
            slots.append((
                max(1, min(width - 6, x)),
                max(1, min(height - 6, y)),
            ))
        return slots

    @staticmethod
    def _cells_at(
        cells: tuple[tuple[int, int], ...], x: int, y: int
    ) -> set[tuple[int, int]]:
        return {(x + cx, y + cy) for cx, cy in cells}

    def _ship_cells(self, ship: Ship) -> set[tuple[int, int]]:
        """Actual pattern cells, used for projectile hits and trails."""
        return self._cells_at(config.ARCADE_SHIP_CELLS, ship.x, ship.y)

    def _ship_block_cells(self, ship: Ship) -> set[tuple[int, int]]:
        """Solid 5x5 hull, used for movement and placement collision."""
        return {
            (x, y)
            for x in range(ship.x, ship.x + 5)
            for y in range(ship.y, ship.y + 5)
        }

    def _can_place_ship(self, x: int, y: int, ignore: int | None) -> bool:
        width = self.arena_width
        height = self.arena_height
        if x < 0 or y < 0:
            return False
        if x + 5 > width or y + 5 > height:
            return False
        cells = {
            (cx, cy)
            for cx in range(x, x + 5)
            for cy in range(y, y + 5)
        }
        for structure in self.structures.values():
            if structure.blocks_movement and cells.intersection(
                structure.cells
            ):
                return False
        for player_id, ship in self.ships.items():
            if player_id == ignore:
                continue
            if cells.intersection(self._ship_block_cells(ship)):
                return False
        return True

    def _free_spawn_slot(self) -> tuple[int, int] | None:
        for _ in range(len(self.spawn_slots) * 2):
            x, y = self.spawn_slots[self.spawn_cursor % len(self.spawn_slots)]
            self.spawn_cursor += 1
            if self._can_place_ship(x, y, None):
                return (x, y)
        for y in range(4, self.arena_height - 8, 8):
            for x in range(4, self.arena_width - 8, 8):
                if self._can_place_ship(x, y, None):
                    return (x, y)
        return None

    def _spawn(self, player: Player) -> None:
        slot = self._free_spawn_slot()
        if slot is None:
            raise RuntimeError("no free spawn point")
        player.hp = float(config.SHIP.max_hp)
        player.energy = max(50.0, player.energy)
        player.respawn_ticks = 0
        player.spawn_protection_ticks = int(
            config.SPAWN_PROTECTION_S * config.TICK_HZ
        )
        player.fire_cooldown = 0
        player.build_cooldown = 0
        player.ram_cooldown = 0
        player.ship = Ship(player.id, slot[0], slot[1])
        self.ships[player.id] = player.ship

    def apply_input(self, player_id: int, inp: Input) -> None:
        player = self.players.get(player_id)
        if player is None:
            return
        if inp.sequence <= player.last_sequence:
            return
        player.last_sequence = inp.sequence
        player.input = inp

    # -- main loop ---------------------------------------------------------

    def tick(self) -> None:
        if self.phase is Phase.FINISHED:
            return
        if self.phase is Phase.COUNTDOWN:
            self.countdown_ticks -= 1
            if self.countdown_ticks <= 0:
                self.phase = Phase.RUNNING
            self.tick_count += 1
            return

        self._think_bots()
        for player in list(self.players.values()):
            if player.ship is not None:
                self._apply_player_input(player)
        self._update_projectiles()
        self._update_structures()
        self.world.step()
        self._update_players()
        self.running_ticks += 1
        self.tick_count += 1
        if self.running_ticks >= self.duration_ticks:
            self.phase = Phase.FINISHED
            self._add_event(
                EventKind.GAME_OVER,
                value=self.running_ticks,
                text="Match finished",
            )

    def run_headless(self, ticks: int) -> None:
        for _ in range(ticks):
            self.tick()

    # -- input application -------------------------------------------------

    def _apply_player_input(self, player: Player) -> None:
        ship = player.ship
        assert ship is not None
        inp = player.input

        player.fire_cooldown = max(0, player.fire_cooldown - 1)
        player.build_cooldown = max(0, player.build_cooldown - 1)
        player.ram_cooldown = max(0, player.ram_cooldown - 1)

        ship.aim = inp.aim & 7

        dx = (1 if inp.move & 8 else 0) - (1 if inp.move & 4 else 0)
        dy = (1 if inp.move & 2 else 0) - (1 if inp.move & 1 else 0)
        if dx and dy:
            dy = 0  # Arcade movement is four-directional.
        if dx or dy:
            ship.move_credit += config.SHIP.speed_cells_s / config.TICK_HZ
            while ship.move_credit >= 1.0:
                ship.move_credit -= 1.0
                if not self._move_ship(player, dx, dy):
                    break
        else:
            ship.move_credit = 0.0

        if (inp.actions & 1) and player.fire_cooldown == 0:
            self._fire(player)

        pressed = bool(inp.actions & 2)
        if pressed and not player.last_build_pressed and player.build_cooldown == 0:
            self._build(player, inp)
        player.last_build_pressed = pressed

    def _move_ship(self, player: Player, dx: int, dy: int) -> bool:
        ship = player.ship
        assert ship is not None
        nx = ship.x + dx
        ny = ship.y + dy
        if (nx < 0 or ny < 0 or nx + 5 > self.arena_width
                or ny + 5 > self.arena_height):
            return False
        new_cells = {
            (cx, cy)
            for cx in range(nx, nx + 5)
            for cy in range(ny, ny + 5)
        }

        for structure in self.structures.values():
            if structure.blocks_movement and new_cells.intersection(
                structure.cells
            ):
                if player.ram_cooldown == 0:
                    player.ram_cooldown = 15
                    self._damage_ship(
                        player, 10, structure.owner
                    )
                    self._damage_structure(
                        structure, 10, player.id
                    )
                return False

        for other_id, other in self.ships.items():
            if other_id == player.id:
                continue
            if new_cells.intersection(self._ship_block_cells(other)):
                if player.ram_cooldown == 0:
                    player.ram_cooldown = 15
                    self._damage_ship(player, 10, other.player_id)
                    other_player = self.players.get(other.player_id)
                    if other_player is not None:
                        other_player.ram_cooldown = 15
                        self._damage_ship(other_player, 10, player.id)
                return False

        old_x = ship.x
        old_y = ship.y
        old_cells = self._ship_cells(ship)
        self.world.set_cells(list(old_cells))
        ship.trail_counter += 1
        if ship.trail_counter % 8 == 0:
            # Leave a stable 2x2 block periodically.  The sparse ship pattern
            # alone usually evaporates under B3/S23, which made the M1 arena
            # feel empty after a few seconds.
            block_x = old_x + 2
            block_y = old_y + 2
            self.world.set_cells([
                (block_x, block_y),
                (block_x + 1, block_y),
                (block_x, block_y + 1),
                (block_x + 1, block_y + 1),
            ])
        ship.x = nx
        ship.y = ny
        return True

    def _fire(self, player: Player) -> None:
        ship = player.ship
        assert ship is not None
        if player.energy < config.FIRE_COST:
            return
        player.energy -= config.FIRE_COST
        player.fire_cooldown = max(
            1, int(config.FIRE_COOLDOWN_S * config.TICK_HZ)
        )
        direction = AIM_TO_DIRECTION[ship.aim]
        dx, dy = DIAGONALS[direction]
        center_x = ship.x + 2.5 + dx * 4.0
        center_y = ship.y + 2.5 + dy * 4.0
        projectile_id = self.next_entity_id
        self.next_entity_id += 1
        self.projectiles[projectile_id] = Projectile(
            id=projectile_id,
            owner=player.id,
            x=center_x - 1.5,
            y=center_y - 1.5,
            direction=direction,
        )

    def _build(self, player: Player, inp: Input) -> None:
        if inp.build_id >= len(config.BUILDABLES):
            return
        buildable = config.BUILDABLES[inp.build_id]
        if player.energy < buildable.cost:
            return

        width, height = config.pattern_size(buildable.cells)
        x = inp.build_x
        y = inp.build_y
        if x < 0 or y < 0:
            return
        if x + width > self.arena_width or y + height > self.arena_height:
            return

        ship = player.ship
        assert ship is not None
        center_x = x + width / 2.0
        center_y = y + height / 2.0
        if math.hypot(center_x - (ship.x + 2.5),
                      center_y - (ship.y + 2.5)) > config.BUILD_RANGE_CELLS:
            return

        cells = self._cells_at(buildable.cells, x, y)
        for other in self.ships.values():
            if cells.intersection(self._ship_block_cells(other)):
                return
        for structure in self.structures.values():
            if cells.intersection(structure.cells):
                return

        player.energy -= buildable.cost
        player.build_cooldown = max(
            1, int(config.BUILD_COOLDOWN_S * config.TICK_HZ)
        )
        structure_id = self.next_entity_id
        self.next_entity_id += 1
        structure = Structure(
            id=structure_id,
            owner=player.id,
            build_id=inp.build_id,
            x=x,
            y=y,
            hp=buildable.hp,
            max_hp=buildable.hp,
            blocks_movement=buildable.blocks_movement,
            blocks_projectiles=buildable.blocks_projectiles,
            seed_radius=1.0 if buildable.key == "seed" else 0.0,
        )
        self.structures[structure_id] = structure
        self.world.set_cells(list(cells))
        self._add_event(
            EventKind.BUILD,
            actor=player.id,
            value=buildable.cost,
            text="%s built %s" % (player.name, buildable.label),
        )

    # -- projectiles and structures ---------------------------------------

    def _update_projectiles(self) -> None:
        speed = config.PROJECTILE_SPEED_CELLS_S / config.TICK_HZ
        for projectile_id, projectile in list(self.projectiles.items()):
            dx, dy = DIAGONALS[projectile.direction]
            projectile.x += dx * speed
            projectile.y += dy * speed
            projectile.ttl -= 1

            if (projectile.ttl <= 0
                    or projectile.x < -6 or projectile.y < -6
                    or projectile.x > self.arena_width + 6
                    or projectile.y > self.arena_height + 6):
                self.projectiles.pop(projectile_id, None)
                continue

            cells = self._cells_at(
                config.GLIDER_CELLS,
                int(round(projectile.x)),
                int(round(projectile.y)),
            )

            target = None
            for player in self.players.values():
                if player.ship is None or player.id == projectile.owner:
                    continue
                if (player.team == self.players[projectile.owner].team
                        and self.match_config.format is config.MatchFormat.TEAMS):
                    continue
                if cells.intersection(self._ship_cells(player.ship)):
                    target = player
                    break
            if target is not None:
                self._damage_ship(
                    target, config.PROJECTILE_DAMAGE, projectile.owner
                )
                self.projectiles.pop(projectile_id, None)
                continue

            hit_structure = None
            for structure in self.structures.values():
                if structure.blocks_projectiles and cells.intersection(
                    structure.cells
                ):
                    hit_structure = structure
                    break
            if hit_structure is not None:
                self._damage_structure(
                    hit_structure, 15, projectile.owner
                )
                self.projectiles.pop(projectile_id, None)

    def _update_structures(self) -> None:
        for structure in list(self.structures.values()):
            structure.age += 1
            buildable = structure.buildable
            width, height = config.pattern_size(buildable.cells)
            center_x = structure.x + width / 2.0
            center_y = structure.y + height / 2.0

            if buildable.key == "seed":
                structure.seed_radius = min(
                    10.0, 1.0 + structure.age / 15.0
                )
                for player in self.players.values():
                    if player.id == structure.owner or player.ship is None:
                        continue
                    ship = player.ship
                    distance = max(
                        abs(ship.x + 2.5 - center_x),
                        abs(ship.y + 2.5 - center_y),
                    )
                    if distance <= structure.seed_radius:
                        self._damage_ship(
                            player,
                            config.SEED_DAMAGE_PER_S / config.TICK_HZ,
                            structure.owner,
                        )
            elif buildable.key == "mine":
                for player in self.players.values():
                    if player.id == structure.owner or player.ship is None:
                        continue
                    ship = player.ship
                    if math.hypot(ship.x + 2.5 - center_x,
                                  ship.y + 2.5 - center_y) <= 2.5:
                        self._explode_mine(structure)
                        break
            elif buildable.key == "beacon":
                owner = self.players.get(structure.owner)
                if owner is not None and owner.ship is not None:
                    ship = owner.ship
                    if math.hypot(ship.x + 2.5 - center_x,
                                  ship.y + 2.5 - center_y) <= 4.0:
                        owner.energy = min(
                            float(config.ENERGY_MAX),
                            owner.energy + 2.0 / config.TICK_HZ,
                        )

    def _explode_mine(self, structure: Structure) -> None:
        buildable = structure.buildable
        width, height = config.pattern_size(buildable.cells)
        center_x = structure.x + width / 2.0
        center_y = structure.y + height / 2.0
        for player in self.players.values():
            if player.ship is None:
                continue
            ship = player.ship
            if math.hypot(ship.x + 2.5 - center_x,
                          ship.y + 2.5 - center_y) <= config.MINE_RADIUS_CELLS:
                self._damage_ship(
                    player, config.MINE_DAMAGE, structure.owner
                )
        self._destroy_structure(structure, None, award=False)
        self._add_event(
            EventKind.INFO,
            actor=structure.owner,
            value=config.MINE_DAMAGE,
            text="Mine exploded",
        )

    def _damage_ship(
        self, target: Player, amount: float, attacker_id: int | None
    ) -> None:
        if target.ship is None or target.spawn_protection_ticks > 0:
            return
        target.hp -= amount
        if target.hp <= 0:
            self._kill_ship(target, attacker_id)

    def _kill_ship(self, target: Player, attacker_id: int | None) -> None:
        if target.ship is None:
            return
        target.ship = None
        self.ships.pop(target.id, None)
        target.deaths += 1
        target.hp = 0.0
        target.respawn_ticks = max(
            1, int(config.RESPAWN_S * config.TICK_HZ)
        )
        target.energy *= 0.75

        if attacker_id is not None and attacker_id != target.id:
            attacker = self.players.get(attacker_id)
            if attacker is not None:
                attacker.kills += 1
                attacker.score += config.SCORE_KILL
                attacker.energy = min(
                    float(config.ENERGY_MAX),
                    attacker.energy + config.KILL_ENERGY,
                )
                text = "%s eliminated %s" % (attacker.name, target.name)
            else:
                text = "%s was eliminated" % target.name
            self._add_event(
                EventKind.KILL,
                actor=attacker_id,
                target=target.id,
                value=config.SCORE_KILL,
                text=text,
            )
        else:
            self._add_event(
                EventKind.KILL,
                actor=255,
                target=target.id,
                value=0,
                text="%s was eliminated" % target.name,
            )

    def _damage_structure(
        self,
        structure: Structure,
        amount: int,
        attacker_id: int | None,
    ) -> None:
        if structure.id not in self.structures:
            return
        structure.hp -= amount
        if structure.hp <= 0:
            self._destroy_structure(structure, attacker_id, award=True)

    def _destroy_structure(
        self,
        structure: Structure,
        attacker_id: int | None,
        award: bool,
    ) -> None:
        if self.structures.pop(structure.id, None) is None:
            return
        self.world.set_cells(list(structure.cells), alive=False)
        if award and attacker_id is not None and attacker_id != structure.owner:
            attacker = self.players.get(attacker_id)
            if attacker is not None:
                attacker.score += config.SCORE_STRUCTURE
                attacker.energy = min(
                    float(config.ENERGY_MAX),
                    attacker.energy + config.STRUCTURE_KILL_ENERGY,
                )
        self._add_event(
            EventKind.DESTROY,
            actor=255 if attacker_id is None else attacker_id,
            target=structure.owner,
            value=config.SCORE_STRUCTURE if award else 0,
            text="%s destroyed" % structure.buildable.label,
        )

    def _update_players(self) -> None:
        for player in self.players.values():
            if player.ship is None:
                if player.respawn_ticks > 0:
                    player.respawn_ticks -= 1
                    if player.respawn_ticks == 0:
                        self._spawn(player)
                continue
            player.energy = min(
                float(config.ENERGY_MAX),
                player.energy + config.ENERGY_REGEN_S / config.TICK_HZ,
            )
            player.spawn_protection_ticks = max(
                0, player.spawn_protection_ticks - 1
            )

    def _think_bots(self) -> None:
        for player in self.players.values():
            if player.bot is not None and player.ship is not None:
                player.input = player.bot.think(self, player)

    # -- events and snapshots ---------------------------------------------

    def _add_event(
        self,
        kind: EventKind,
        actor: int = 255,
        target: int = 255,
        value: int = 0,
        text: str = "",
    ) -> None:
        self.events.append(
            Event(
                kind=int(kind),
                actor=actor,
                target=target,
                value=value,
                text=text,
            )
        )
        if len(self.events) > MAX_EVENTS:
            del self.events[0]

    def pop_events(self) -> tuple[Event, ...]:
        events = tuple(self.events)
        self.events.clear()
        return events

    def standings(self) -> list[Player]:
        return sorted(
            self.players.values(),
            key=lambda p: (p.score, p.kills, -p.deaths),
            reverse=True,
        )

    def snapshot(self) -> Snapshot:
        entities: list[EntityState] = []
        for player in self.players.values():
            if player.ship is None:
                continue
            entities.append(
                EntityState(
                    id=player.id,
                    kind=int(EntityKind.SHIP),
                    owner=player.id,
                    shape=0,
                    flags=1 if player.spawn_protection_ticks > 0 else 0,
                    x=player.ship.x + 2.5,
                    y=player.ship.y + 2.5,
                    direction=player.ship.aim,
                    hp_pct=max(0, min(100, int(round(
                        100.0 * player.hp / config.SHIP.max_hp
                    )))),
                )
            )
        for projectile in self.projectiles.values():
            entities.append(
                EntityState(
                    id=projectile.id,
                    kind=int(EntityKind.PROJECTILE),
                    owner=projectile.owner,
                    shape=1,
                    x=projectile.x + 1.5,
                    y=projectile.y + 1.5,
                    direction=projectile.direction,
                    hp_pct=100,
                )
            )
        for structure in self.structures.values():
            buildable = structure.buildable
            width, height = config.pattern_size(buildable.cells)
            entities.append(
                EntityState(
                    id=structure.id,
                    kind=int(EntityKind.STRUCTURE),
                    owner=structure.owner,
                    shape=buildable.shape,
                    flags=0,
                    x=structure.x + width / 2.0,
                    y=structure.y + height / 2.0,
                    direction=0,
                    hp_pct=max(0, min(100, int(round(
                        100.0 * structure.hp / structure.max_hp
                    )))),
                )
            )

        players = tuple(
            PlayerState(
                id=player.id,
                team=player.team,
                hp=max(0, min(0xFFFF, int(round(player.hp)))),
                energy=max(0, min(0xFFFF, int(round(player.energy)))),
                score=max(0, min(0xFFFF, player.score)),
                respawn_ms=max(
                    0,
                    int(player.respawn_ticks * 1000 / config.TICK_HZ),
                ),
                kills=max(0, min(0xFF, player.kills)),
                deaths=max(0, min(0xFF, player.deaths)),
            )
            for player in sorted(self.players.values(), key=lambda p: p.id)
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
