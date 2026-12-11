"""Life Arena — playable desktop prototype (M1).

Run from the repository root::

    python clients/desktop/main.py

The prototype runs the authoritative simulation in-process against bots.  M2
will replace the in-process match with the WebSocket server; the rendering and
input layers are already structured around protocol snapshots.

Controls:
    ZQSD / WASD      move
    mouse            aim
    left click/space fire
    right click      place the selected structure
    1 / 2 / 3        block / eater / seed
    C                toggle follow / overview camera
    wheel            zoom (follow camera)
    P                pause
    R                restart
    Esc              quit
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server" / "src"))

try:
    import pygame
except ImportError as exc:  # pragma: no cover - user-facing message
    raise SystemExit(
        "pygame is required: python -m pip install pygame"
    ) from exc

from life_arena import config  # noqa: E402
from life_arena.protocol import (  # noqa: E402
    EntityKind,
    Input,
    Phase,
)
from life_arena.purist import PuristMatch  # noqa: E402
from life_arena.simulation import Match, aim_for_vector  # noqa: E402

WINDOW_W = 1280
WINDOW_H = 800

BG = (8, 10, 15)
ARENA_BG = (12, 16, 23)
ARENA_BORDER = (38, 48, 64)
LIFE_COLOR = (54, 132, 108)
TEXT = (226, 234, 244)
MUTED = (132, 148, 168)
ACCENT = (86, 214, 170)
DANGER = (255, 96, 96)
PANEL = (12, 16, 24, 190)

PLAYER_COLORS = (
    (255, 96, 96),
    (92, 196, 255),
    (120, 238, 150),
    (255, 208, 96),
    (204, 132, 255),
    (255, 152, 72),
    (86, 238, 220),
    (255, 128, 204),
    (164, 188, 255),
    (210, 240, 120),
)

BUILD_BY_KEY = {
    pygame.K_1: config.BUILD_ID_BY_KEY["block"],
    pygame.K_2: config.BUILD_ID_BY_KEY["eater"],
    pygame.K_3: config.BUILD_ID_BY_KEY["seed"],
}


def player_color(player_id: int) -> tuple[int, int, int]:
    return PLAYER_COLORS[player_id % len(PLAYER_COLORS)]


def palette() -> list[tuple[int, int, int]]:
    colors = [(0, 0, 0)] * 256
    colors[0] = ARENA_BG
    colors[1] = LIFE_COLOR
    return colors


class Game:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.mode = args.mode
        self.width = args.width
        self.height = args.height
        self.zoom = args.zoom
        self.overview = args.overview
        self.cam_x = 0.0
        self.cam_y = 0.0
        self.cam_zoom = self.zoom
        self.last_human_center = None
        self.sequence = 0
        self.paused = False
        self.build_click = False
        self.selected_build = config.BUILD_ID_BY_KEY["block"]
        self.feed: list[list[float | str]] = []
        self.show_help = True
        self.help_until = 8.0
        self.elapsed = 0.0
        self.frames = 0

        pygame.init()
        pygame.display.set_caption("Life Arena — M1 prototype")
        self.screen = pygame.display.set_mode((self.width, self.height))
        self.clock = pygame.time.Clock()
        self.font_small = pygame.font.SysFont("consolas", 15)
        self.font = pygame.font.SysFont("consolas", 19)
        self.font_big = pygame.font.SysFont("consolas", 44, bold=True)

        self.snapshot = None
        self.life_surface = None
        self.life_scaled = None
        self.life_tick = -1
        self.life_zoom = -1.0
        self.match: Match | PuristMatch | None = None
        self.human = None
        self.new_match()

    # -- match lifecycle ---------------------------------------------------

    def new_match(self) -> None:
        if self.match is not None:
            self.match.close()
        self.sequence = 0
        self.feed.clear()
        self.paused = False
        self.build_click = False
        self._accumulator = 0.0
        self.overview = self.args.overview
        self.life_surface = None
        self.life_scaled = None
        self.life_tick = -1

        if self.mode == "purist":
            cfg = config.MatchConfig.for_players(
                2,
                pilot_mode=config.PilotMode.PURIST,
                duration_s=self.args.duration,
            )
            self.match = PuristMatch(
                cfg,
                seed=self.args.seed,
                countdown_s=self.args.countdown,
            )
            self.human = self.match.add_player("You")
        else:
            players = max(2, self.args.bots + 1)
            cfg = config.MatchConfig.for_players(
                players, duration_s=self.args.duration
            )
            self.match = Match(
                cfg,
                seed=self.args.seed,
                countdown_s=self.args.countdown,
            )
            self.human = self.match.add_player("You")
            self.match.add_bots(self.args.bots)

        self.snapshot = self.match.snapshot()
        self.last_human_center = (
            self.match.arena_width / 2.0,
            self.match.arena_height / 2.0,
        )
        self.update_camera(self.snapshot)

    # -- geometry ----------------------------------------------------------

    def clamp_camera(
        self, value: float, arena_px: float, screen_px: float
    ) -> float:
        if arena_px <= screen_px:
            return (arena_px - screen_px) / 2.0
        return max(0.0, min(arena_px - screen_px, value))

    def update_camera(self, snapshot) -> None:
        if snapshot is None:
            return
        arena_w = snapshot.arena_w
        arena_h = snapshot.arena_h
        if self.overview:
            self.cam_zoom = min(
                self.width / arena_w, self.height / arena_h
            ) * 0.94
        else:
            self.cam_zoom = self.zoom

        human_entity = None
        for entity in snapshot.entities:
            if entity.kind == int(EntityKind.SHIP) and entity.owner == 0:
                human_entity = entity
                break
        if human_entity is not None:
            self.last_human_center = (human_entity.x, human_entity.y)
        center_x, center_y = self.last_human_center or (
            arena_w / 2.0, arena_h / 2.0
        )

        if self.overview:
            self.cam_x = (
                arena_w * self.cam_zoom - self.width
            ) / 2.0
            self.cam_y = (
                arena_h * self.cam_zoom - self.height
            ) / 2.0
        else:
            self.cam_x = self.clamp_camera(
                center_x * self.cam_zoom - self.width / 2.0,
                arena_w * self.cam_zoom,
                self.width,
            )
            self.cam_y = self.clamp_camera(
                center_y * self.cam_zoom - self.height / 2.0,
                arena_h * self.cam_zoom,
                self.height,
            )

    def screen_to_world(self, mx: int, my: int) -> tuple[float, float]:
        return (
            (mx + self.cam_x) / max(0.001, self.cam_zoom),
            (my + self.cam_y) / max(0.001, self.cam_zoom),
        )

    # -- input -------------------------------------------------------------

    def make_input(self) -> Input:
        keys = pygame.key.get_pressed()
        move = 0
        if keys[pygame.K_w] or keys[pygame.K_z]:
            move |= 1
        if keys[pygame.K_s]:
            move |= 2
        if keys[pygame.K_a] or keys[pygame.K_q]:
            move |= 4
        if keys[pygame.K_d]:
            move |= 8

        mouse = pygame.mouse.get_pos()
        world_x, world_y = self.screen_to_world(*mouse)
        human = self.human
        ship = human.ship if human is not None else None
        if ship is not None:
            aim = aim_for_vector(
                world_x - (ship.x + 2.5),
                world_y - (ship.y + 2.5),
            )
        else:
            aim = 0

        actions = 0
        if pygame.mouse.get_pressed()[0] or keys[pygame.K_SPACE]:
            actions |= 1

        build_x = 0
        build_y = 0
        if self.build_click and ship is not None:
            buildable = config.BUILDABLES[self.selected_build]
            pattern_w, pattern_h = config.pattern_size(buildable.cells)
            build_x = int(round(world_x - pattern_w / 2.0))
            build_y = int(round(world_y - pattern_h / 2.0))
            actions |= 2
        self.build_click = False

        self.sequence += 1
        return Input(
            sequence=self.sequence,
            tick=self.match.tick_count if self.match else 0,
            move=move,
            aim=aim,
            actions=actions,
            build_id=self.selected_build,
            build_x=build_x,
            build_y=build_y,
        )

    # -- simulation --------------------------------------------------------

    def step_simulation(self, dt: float) -> None:
        if self.match is None or self.paused:
            return
        if self.snapshot is not None and self.snapshot.phase == int(
            Phase.FINISHED
        ):
            return
        accumulator = getattr(self, "_accumulator", 0.0) + dt
        step = 1.0 / config.TICK_HZ
        steps = 0
        while accumulator >= step and steps < 5:
            if self.mode == "purist":
                self.match.tick()
            else:
                self.match.apply_input(self.human.id, self.make_input())
                self.match.tick()
            for event in self.match.pop_events():
                if event.text:
                    self.feed.append([event.text, 6.0])
            accumulator -= step
            steps += 1
        self._accumulator = accumulator
        if steps:
            self.snapshot = self.match.snapshot()
            self.update_camera(self.snapshot)

    # -- rendering ---------------------------------------------------------

    def build_life_surface(self, snapshot) -> None:
        if (
            self.life_tick == snapshot.tick
            and self.life_zoom == self.cam_zoom
            and self.life_scaled is not None
        ):
            return
        if self.life_tick != snapshot.tick or self.life_surface is None:
            surface = pygame.image.frombuffer(
                snapshot.world,
                (snapshot.arena_w, snapshot.arena_h),
                "P",
            )
            surface.set_palette(palette())
            self.life_surface = surface.convert()
            self.life_tick = snapshot.tick
        self.life_zoom = self.cam_zoom
        size = (
            max(1, int(snapshot.arena_w * self.cam_zoom)),
            max(1, int(snapshot.arena_h * self.cam_zoom)),
        )
        self.life_scaled = pygame.transform.scale(
            self.life_surface, size
        )

    def draw_entity(self, entity, snapshot) -> None:
        color = player_color(entity.owner) if entity.owner != 255 else MUTED
        if entity.kind == int(EntityKind.SHIP) and self.mode == "purist":
            cx = int(entity.x * self.cam_zoom - self.cam_x)
            cy = int(entity.y * self.cam_zoom - self.cam_y)
            radius = int(max(10, self.cam_zoom * 4.0))
            pygame.draw.circle(self.screen, ACCENT, (cx, cy), radius, 2)
            direction = (1, 1)
            if self.match is not None and getattr(self.match, "glider", None):
                direction = self.match.glider.direction
            pygame.draw.line(
                self.screen,
                ACCENT,
                (cx, cy),
                (
                    cx + int(direction[0] * radius * 1.4),
                    cy + int(direction[1] * radius * 1.4),
                ),
                2,
            )
            return
        if entity.kind == int(EntityKind.SHIP):
            shape = config.PATTERNS.get(entity.shape, ())
            pattern_w, pattern_h = config.pattern_size(shape)
            left = entity.x - pattern_w / 2.0
            top = entity.y - pattern_h / 2.0
            for cx, cy in shape:
                rx = (left + cx) * self.cam_zoom - self.cam_x
                ry = (top + cy) * self.cam_zoom - self.cam_y
                pygame.draw.rect(
                    self.screen,
                    color,
                    (
                        int(rx),
                        int(ry),
                        max(1, int(self.cam_zoom)),
                        max(1, int(self.cam_zoom)),
                    ),
                )
            pygame.draw.rect(
                self.screen,
                (255, 255, 255) if entity.owner == 0 else color,
                (
                    int(left * self.cam_zoom - self.cam_x),
                    int(top * self.cam_zoom - self.cam_y),
                    int(pattern_w * self.cam_zoom),
                    int(pattern_h * self.cam_zoom),
                ),
                2 if entity.owner == 0 else 1,
            )
            if entity.flags & 1:
                pygame.draw.circle(
                    self.screen,
                    ACCENT,
                    (
                        int(entity.x * self.cam_zoom - self.cam_x),
                        int(entity.y * self.cam_zoom - self.cam_y),
                    ),
                    int(max(6, self.cam_zoom * 3.5)),
                    2,
                )
        elif entity.kind == int(EntityKind.PROJECTILE):
            cx = int(entity.x * self.cam_zoom - self.cam_x)
            cy = int(entity.y * self.cam_zoom - self.cam_y)
            radius = max(3, int(self.cam_zoom * 0.9))
            pygame.draw.circle(self.screen, (255, 255, 255), (cx, cy), radius)
            pygame.draw.circle(self.screen, color, (cx, cy), radius + 2, 2)
        elif entity.kind == int(EntityKind.STRUCTURE):
            shape = config.PATTERNS.get(entity.shape, ())
            pattern_w, pattern_h = config.pattern_size(shape)
            left = entity.x - pattern_w / 2.0
            top = entity.y - pattern_h / 2.0
            for cx, cy in shape:
                rx = (left + cx) * self.cam_zoom - self.cam_x
                ry = (top + cy) * self.cam_zoom - self.cam_y
                pygame.draw.rect(
                    self.screen,
                    color,
                    (
                        int(rx),
                        int(ry),
                        max(1, int(self.cam_zoom)),
                        max(1, int(self.cam_zoom)),
                    ),
                )
            pygame.draw.rect(
                self.screen,
                color,
                (
                    int(left * self.cam_zoom - self.cam_x),
                    int(top * self.cam_zoom - self.cam_y),
                    int(pattern_w * self.cam_zoom),
                    int(pattern_h * self.cam_zoom),
                ),
                1,
            )
            bar_w = max(10, int(pattern_w * self.cam_zoom))
            bar_x = int(left * self.cam_zoom - self.cam_x)
            bar_y = int((top - 0.35) * self.cam_zoom - self.cam_y)
            pygame.draw.rect(
                self.screen, (40, 24, 24), (bar_x, bar_y, bar_w, 3)
            )
            pygame.draw.rect(
                self.screen,
                (220, 80, 80),
                (bar_x, bar_y, int(bar_w * entity.hp_pct / 100), 3),
            )

    def draw_build_preview(self, snapshot) -> None:
        if self.mode != "arcade":
            return
        human = self.human
        if human is None or human.ship is None or self.match is None:
            return
        buildable = config.BUILDABLES[self.selected_build]
        pattern_w, pattern_h = config.pattern_size(buildable.cells)
        world_x, world_y = self.screen_to_world(*pygame.mouse.get_pos())
        left = int(round(world_x - pattern_w / 2.0))
        top = int(round(world_y - pattern_h / 2.0))
        valid = (
            0 <= left
            and 0 <= top
            and left + pattern_w <= snapshot.arena_w
            and top + pattern_h <= snapshot.arena_h
            and math.hypot(
                left + pattern_w / 2.0 - (human.ship.x + 2.5),
                top + pattern_h / 2.0 - (human.ship.y + 2.5),
            ) <= config.BUILD_RANGE_CELLS
            and human.energy >= buildable.cost
        )
        color = (ACCENT if valid else DANGER)
        ghost = pygame.Surface(
            (
                max(1, int(pattern_w * self.cam_zoom)),
                max(1, int(pattern_h * self.cam_zoom)),
            ),
            pygame.SRCALPHA,
        )
        for cx, cy in buildable.cells:
            pygame.draw.rect(
                ghost,
                (*color, 110),
                (
                    int(cx * self.cam_zoom),
                    int(cy * self.cam_zoom),
                    max(1, int(self.cam_zoom)),
                    max(1, int(self.cam_zoom)),
                ),
            )
        self.screen.blit(
            ghost,
            (
                int(left * self.cam_zoom - self.cam_x),
                int(top * self.cam_zoom - self.cam_y),
            ),
        )

    def draw_purist_ghost(self) -> None:
        if self.mode != "purist" or self.match is None:
            return
        cells = self.match.ghost_cells()
        if not cells:
            return
        size = max(1, int(self.cam_zoom))
        for x, y in cells:
            rx = int(x * self.cam_zoom - self.cam_x)
            ry = int(y * self.cam_zoom - self.cam_y)
            pygame.draw.rect(self.screen, (34, 94, 80), (rx, ry, size, size))
            pygame.draw.rect(self.screen, ACCENT, (rx, ry, size, size), 1)

    def draw_hud(self, snapshot) -> None:
        if self.mode == "purist":
            self.draw_purist_hud(snapshot)
            return
        human = next(
            (p for p in snapshot.players if p.id == 0), None
        )
        panel = pygame.Surface((330, 116), pygame.SRCALPHA)
        panel.fill(PANEL)
        self.screen.blit(panel, (16, 16))

        if human is not None:
            hp_ratio = max(0.0, min(1.0, human.hp / config.SHIP.max_hp))
            energy_ratio = max(
                0.0, min(1.0, human.energy / config.ENERGY_MAX)
            )
            self.text("HP", 28, 26, MUTED, self.font_small)
            pygame.draw.rect(self.screen, (44, 24, 28), (70, 27, 250, 12))
            pygame.draw.rect(
                self.screen, DANGER, (70, 27, int(250 * hp_ratio), 12)
            )
            self.text("EN", 28, 48, MUTED, self.font_small)
            pygame.draw.rect(self.screen, (22, 36, 48), (70, 49, 250, 12))
            pygame.draw.rect(
                self.screen,
                (86, 196, 255),
                (70, 49, int(250 * energy_ratio), 12),
            )
            self.text(
                "SCORE %d" % human.score,
                28,
                72,
                TEXT,
                self.font,
            )
            self.text(
                "K %d  D %d" % (human.kills, human.deaths),
                180,
                74,
                MUTED,
                self.font_small,
            )
            if human.respawn_ms > 0:
                self.text(
                    "RESPAWN %.1fs" % (human.respawn_ms / 1000.0),
                    28,
                    98,
                    DANGER,
                    self.font_small,
                )

        seconds = snapshot.time_left_ms // 1000
        timer = "%02d:%02d" % (seconds // 60, seconds % 60)
        timer_surface = self.font_big.render(timer, True, TEXT)
        self.screen.blit(
            timer_surface,
            (self.width // 2 - timer_surface.get_width() // 2, 18),
        )

        buildable = config.BUILDABLES[self.selected_build]
        self.text(
            "BUILD: %s  (%d EN)" % (buildable.label, buildable.cost),
            20,
            self.height - 42,
            ACCENT,
            self.font_small,
        )
        self.text(
            "ZQSD move  ·  mouse aim  ·  click fire  ·  right-click build  "
            "·  1/2/3  ·  C camera  ·  P pause  ·  R restart",
            20,
            self.height - 22,
            MUTED,
            self.font_small,
        )

        feed_y = 96
        for text, ttl in self.feed[-5:]:
            alpha_color = TEXT if ttl > 2.0 else MUTED
            self.text(str(text), 20, feed_y, alpha_color, self.font_small)
            feed_y += 20

        if snapshot.phase == int(Phase.COUNTDOWN) and self.match:
            remaining = max(
                1, math.ceil(self.match.countdown_ticks / config.TICK_HZ)
            )
            label = self.font_big.render(
                "GET READY  %d" % remaining, True, ACCENT
            )
            self.screen.blit(
                label,
                (
                    self.width // 2 - label.get_width() // 2,
                    self.height // 2 - 40,
                ),
            )
        elif snapshot.phase == int(Phase.FINISHED) and self.match:
            overlay = pygame.Surface(
                (self.width, self.height), pygame.SRCALPHA
            )
            overlay.fill((0, 0, 0, 170))
            self.screen.blit(overlay, (0, 0))
            title = self.font_big.render("MATCH OVER", True, TEXT)
            self.screen.blit(
                title,
                (self.width // 2 - title.get_width() // 2, 200),
            )
            y = 280
            for rank, player in enumerate(
                self.match.standings()[:10], start=1
            ):
                line = self.font.render(
                    "%d. %-12s  %4d  (%d kills)"
                    % (rank, player.name, player.score, player.kills),
                    True,
                    player_color(player.id),
                )
                self.screen.blit(
                    line, (self.width // 2 - line.get_width() // 2, y)
                )
                y += 28
            hint = self.font.render(
                "Press R to play again", True, ACCENT
            )
            self.screen.blit(
                hint,
                (self.width // 2 - hint.get_width() // 2, y + 24),
            )

        if self.paused:
            overlay = pygame.Surface(
                (self.width, self.height), pygame.SRCALPHA
            )
            overlay.fill((0, 0, 0, 140))
            self.screen.blit(overlay, (0, 0))
            label = self.font_big.render("PAUSED", True, TEXT)
            self.screen.blit(
                label,
                (
                    self.width // 2 - label.get_width() // 2,
                    self.height // 2 - 40,
                ),
            )

        if self.show_help and self.elapsed < self.help_until:
            help_panel = pygame.Surface((470, 92), pygame.SRCALPHA)
            help_panel.fill((0, 0, 0, 170))
            self.screen.blit(
                help_panel, (self.width - 490, self.height - 112)
            )
            self.text(
                "Prototype M1 — vous êtes le vaisseau rouge.",
                self.width - 474,
                self.height - 102,
                TEXT,
                self.font_small,
            )
            self.text(
                "Tirez des gliders, posez des blocs et des graines,",
                self.width - 474,
                self.height - 82,
                MUTED,
                self.font_small,
            )
            self.text(
                "et survivez aux bots. Bonne chance.",
                self.width - 474,
                self.height - 62,
                MUTED,
                self.font_small,
            )

    def draw_purist_hud(self, snapshot) -> None:
        match = self.match
        if match is None:
            return
        player = snapshot.players[0] if snapshot.players else None
        alive = match.glider is not None and match.glider.alive

        panel = pygame.Surface((390, 136), pygame.SRCALPHA)
        panel.fill(PANEL)
        self.screen.blit(panel, (16, 16))
        self.text("PURIST — REAL GLIDER", 28, 24, ACCENT, self.font)
        self.text(
            "DIR %s   PHASE %d/4   TURNS %d"
            % (match.direction_name(), match.glider_phase() + 1,
               match.turns),
            28,
            52,
            TEXT,
            self.font_small,
        )
        self.text("TURN", 28, 78, MUTED, self.font_small)
        energy_ratio = max(
            0.0, min(1.0, match.energy / config.ENERGY_MAX)
        )
        pygame.draw.rect(self.screen, (22, 36, 48), (78, 79, 310, 12))
        pygame.draw.rect(
            self.screen,
            (86, 196, 255),
            (78, 79, int(310 * energy_ratio), 12),
        )
        if not alive:
            status = "GLIDER LOST — RESPAWNING"
            status_color = DANGER
        elif match.pending_side is not None:
            status = "TURN QUEUED"
            status_color = ACCENT
        elif match.cooldown_ticks > 0:
            status = "COOLDOWN %.1fs" % (
                match.cooldown_ticks / config.TICK_HZ
            )
            status_color = MUTED
        elif match.energy < config.TURN_COST:
            status = "LOW ENERGY"
            status_color = DANGER
        else:
            status = "TURN READY  [D / E]"
            status_color = ACCENT
        self.text(status, 28, 102, status_color, self.font_small)
        if player is not None and player.respawn_ms > 0:
            self.text(
                "RESPAWN %.1fs" % (player.respawn_ms / 1000.0),
                28,
                124,
                DANGER,
                self.font_small,
            )

        seconds = snapshot.time_left_ms // 1000
        timer = "%02d:%02d" % (seconds // 60, seconds % 60)
        timer_surface = self.font_big.render(timer, True, TEXT)
        self.screen.blit(
            timer_surface,
            (self.width // 2 - timer_surface.get_width() // 2, 18),
        )

        feed_y = 150
        for text, ttl in self.feed[-5:]:
            self.text(
                str(text),
                20,
                feed_y,
                TEXT if ttl > 2.0 else MUTED,
                self.font_small,
            )
            feed_y += 20

        if snapshot.phase == int(Phase.COUNTDOWN):
            remaining = max(
                1, math.ceil(match.countdown_ticks / config.TICK_HZ)
            )
            label = self.font_big.render(
                "GET READY  %d" % remaining, True, ACCENT
            )
            self.screen.blit(
                label,
                (
                    self.width // 2 - label.get_width() // 2,
                    self.height // 2 - 40,
                ),
            )
        elif snapshot.phase == int(Phase.FINISHED):
            overlay = pygame.Surface(
                (self.width, self.height), pygame.SRCALPHA
            )
            overlay.fill((0, 0, 0, 170))
            self.screen.blit(overlay, (0, 0))
            title = self.font_big.render("FLIGHT OVER", True, TEXT)
            self.screen.blit(
                title,
                (self.width // 2 - title.get_width() // 2, 250),
            )
            line = self.font.render(
                "Turns completed: %d" % match.turns, True, ACCENT
            )
            self.screen.blit(
                line,
                (self.width // 2 - line.get_width() // 2, 330),
            )
            hint = self.font.render(
                "Press R to fly again", True, TEXT
            )
            self.screen.blit(
                hint,
                (self.width // 2 - hint.get_width() // 2, 380),
            )

        if self.paused:
            overlay = pygame.Surface(
                (self.width, self.height), pygame.SRCALPHA
            )
            overlay.fill((0, 0, 0, 140))
            self.screen.blit(overlay, (0, 0))
            label = self.font_big.render("PAUSED", True, TEXT)
            self.screen.blit(
                label,
                (
                    self.width // 2 - label.get_width() // 2,
                    self.height // 2 - 40,
                ),
            )

        if self.show_help and self.elapsed < self.help_until:
            help_panel = pygame.Surface((520, 112), pygame.SRCALPHA)
            help_panel.fill((0, 0, 0, 170))
            self.screen.blit(
                help_panel, (self.width - 540, self.height - 132)
            )
            self.text(
                "PURIST M1 — vous êtes un vrai glider.",
                self.width - 524,
                self.height - 122,
                TEXT,
                self.font_small,
            )
            self.text(
                "D/E quand TURN READY : le jeu pose une fin de 3 cellules",
                self.width - 524,
                self.height - 102,
                MUTED,
                self.font_small,
            )
            self.text(
                "à la génération exacte. Bon timing = virage à 90°.",
                self.width - 524,
                self.height - 82,
                MUTED,
                self.font_small,
            )
            self.text(
                "Mauvais timing = débris. Évitez les blocs.",
                self.width - 524,
                self.height - 62,
                MUTED,
                self.font_small,
            )

        self.text(
            "D/E turn right  ·  C camera  ·  wheel zoom  ·  "
            "P pause  ·  R restart",
            20,
            self.height - 24,
            MUTED,
            self.font_small,
        )

    def draw_minimap(self, snapshot) -> None:
        mini_w = 180
        mini_h = int(mini_w * snapshot.arena_h / snapshot.arena_w)
        x = self.width - mini_w - 18
        y = 18
        pygame.draw.rect(self.screen, (16, 20, 28), (x, y, mini_w, mini_h))
        pygame.draw.rect(
            self.screen, (52, 64, 82), (x, y, mini_w, mini_h), 1
        )
        for entity in snapshot.entities:
            if entity.kind != int(EntityKind.SHIP):
                continue
            px = x + int(entity.x / snapshot.arena_w * mini_w)
            py = y + int(entity.y / snapshot.arena_h * mini_h)
            pygame.draw.circle(
                self.screen,
                player_color(entity.owner),
                (px, py),
                3 if entity.owner == 0 else 2,
            )

    def text(
        self,
        value: str,
        x: int,
        y: int,
        color: tuple[int, int, int] = TEXT,
        font=None,
    ) -> None:
        surface = (font or self.font).render(value, True, color)
        self.screen.blit(surface, (x, y))

    def render(self) -> None:
        snapshot = self.snapshot
        if snapshot is None:
            return
        self.build_life_surface(snapshot)
        self.screen.fill(BG)
        if self.life_scaled is not None:
            self.screen.blit(
                self.life_scaled,
                (int(-self.cam_x), int(-self.cam_y)),
            )
        pygame.draw.rect(
            self.screen,
            ARENA_BORDER,
            (
                int(-self.cam_x),
                int(-self.cam_y),
                int(snapshot.arena_w * self.cam_zoom),
                int(snapshot.arena_h * self.cam_zoom),
            ),
            2,
        )

        for entity in snapshot.entities:
            if entity.kind == int(EntityKind.STRUCTURE):
                self.draw_entity(entity, snapshot)
        for entity in snapshot.entities:
            if entity.kind in (
                int(EntityKind.SHIP),
                int(EntityKind.PROJECTILE),
            ):
                self.draw_entity(entity, snapshot)
        if self.mode == "arcade":
            self.draw_build_preview(snapshot)
        else:
            self.draw_purist_ghost()
        pygame.draw.circle(
            self.screen,
            (255, 255, 255),
            pygame.mouse.get_pos(),
            4,
            1,
        )
        self.draw_minimap(snapshot)
        self.draw_hud(snapshot)
        pygame.display.flip()

    # -- main loop ---------------------------------------------------------

    def run(self) -> int:
        running = True
        screenshot = self.args.screenshot
        frame_limit = self.args.frames
        if screenshot and frame_limit == 0:
            frame_limit = 3
        while running:
            dt = self.clock.tick(60) / 1000.0
            self.elapsed += dt

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_r:
                        self.new_match()
                    elif event.key == pygame.K_p:
                        self.paused = not self.paused
                    elif event.key == pygame.K_c:
                        self.overview = not self.overview
                        self.life_scaled = None
                        self.update_camera(self.snapshot)
                    elif (self.mode == "purist"
                          and event.key in (pygame.K_d, pygame.K_e)):
                        if self.match is not None:
                            self.match.queue_turn("right")
                    elif (self.mode == "arcade"
                          and event.key in BUILD_BY_KEY):
                        self.selected_build = BUILD_BY_KEY[event.key]
                    elif event.key == pygame.K_F1:
                        self.show_help = not self.show_help
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 3 and self.mode == "arcade":
                        self.build_click = True
                    elif event.button == 4:
                        self.zoom = min(16.0, self.zoom + 0.5)
                        self.life_scaled = None
                        self.update_camera(self.snapshot)
                    elif event.button == 5:
                        self.zoom = max(3.0, self.zoom - 0.5)
                        self.life_scaled = None
                        self.update_camera(self.snapshot)

            self.step_simulation(dt)
            self.feed = [
                [text, float(ttl) - dt]
                for text, ttl in self.feed
                if float(ttl) - dt > 0
            ]
            self.render()
            self.frames += 1
            if frame_limit and self.frames >= frame_limit:
                running = False

        if screenshot:
            pygame.image.save(self.screen, screenshot)
        if self.match is not None:
            self.match.close()
        pygame.quit()
        return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Life Arena desktop prototype")
    parser.add_argument("--mode", choices=("arcade", "purist"),
                        default="arcade",
                        help="arcade shooter or real-glider Purist sandbox")
    parser.add_argument("--bots", type=int, default=3,
                        help="number of Arcade bots (default: 3)")
    parser.add_argument("--duration", type=int, default=300,
                        choices=config.DURATIONS_S)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--countdown", type=float, default=3.0)
    parser.add_argument("--width", type=int, default=WINDOW_W)
    parser.add_argument("--height", type=int, default=WINDOW_H)
    parser.add_argument("--zoom", type=float, default=6.0)
    parser.add_argument("--overview", action="store_true",
                        help="start with the overview camera")
    parser.add_argument("--frames", type=int, default=0,
                        help="quit after N rendered frames (testing)")
    parser.add_argument("--screenshot", default=None,
                        help="save the last frame to this PNG")
    args = parser.parse_args(argv)
    if not 0 <= args.bots <= 9:
        parser.error("--bots must be between 0 and 9")
    if args.width < 640 or args.height < 480:
        parser.error("window must be at least 640x480")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    game = Game(args)
    return game.run()


if __name__ == "__main__":
    raise SystemExit(main())
