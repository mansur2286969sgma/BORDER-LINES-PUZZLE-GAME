"""Main Game controller, Pygame window setup, and screen state machine for BORDER LINES."""

import asyncio
import os
import sys
from typing import Dict, Optional, Tuple

import pygame

from game.campaigns.consul import ConsulSession
from game.campaigns.traveler import TravelerSession
from game.constants import (
    FPS,
    FUGITIVE_MUSIC,
    GAME_TITLE,
    LEVEL_MUSIC,
    MENU_MUSIC,
    OFFICER_MUSIC,
    RESOLUTIONS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    WEB_RESOLUTION,
)
from game.core.loader import GameDatabase, load_game_database
from game.core.rules import RuleEngine
from game.i18n import load_translations, set_language
from game.systems.audio import AudioManager
from game.systems.progress import ProgressManager
from game.systems.web import IS_WEB
from game.ui.gfx import Canvas
from game.ui.screens import BaseScreen
from game.ui.screens.consul_screen import ConsulScreen
from game.ui.screens.fugitive_screen import FugitiveScreen
from game.ui.screens.howto import HowToPlayScreen
from game.ui.screens.level_select import LevelSelectScreen
from game.ui.screens.menu import MainMenuScreen
from game.ui.screens.results import ResultsScreen
from game.ui.screens.settings import SettingsScreen
from game.ui.screens.traveler_screen import TravelerScreen
from game.ui.theme import FontBank


def _use_real_pixels() -> None:
    """Windows: draw in real pixels instead of letting the system stretch (blur) the window."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


class Game:
    """Top-level application class owning the main loop, state machine, database, and systems."""

    def __init__(
        self,
        project_root: str,
        unlock_all: bool = False,
        reset_progress: bool = False,
    ) -> None:
        """Initialize Pygame, load JSON database, set up audio/progress, and create screens."""
        self.project_root: str = project_root
        self.data_dir: str = os.path.join(project_root, "data")

        # Load data and initialize pure-Python rules engine first
        self.db: GameDatabase = load_game_database(self.data_dir)
        self.engine: RuleEngine = RuleEngine(self.db.countries, self.db.documents)

        # Load user progress & settings
        self.progress: ProgressManager = ProgressManager(project_root)
        if reset_progress:
            self.progress.reset_progress()
        if unlock_all:
            self.progress.unlock_all()

        # Text is translated when it is drawn, so only the active language is stored
        load_translations(self.data_dir)
        set_language(self.progress.settings.language)

        # Initialize Pygame display & font bank
        _use_real_pixels()
        pygame.init()
        pygame.display.set_caption(GAME_TITLE)
        self.clock: pygame.time.Clock = pygame.time.Clock()
        self.fonts: FontBank = FontBank()
        self.fonts.set_scale(self.progress.settings.ui_scale)
        info = pygame.display.Info()
        self.desktop_size: Tuple[int, int] = (
            (info.current_w, info.current_h) if info.current_w > 0 else (SCREEN_WIDTH, SCREEN_HEIGHT)
        )
        self._create_window()

        # Initialize procedural audio
        self.audio: AudioManager = AudioManager(self.progress.settings, os.path.join(self.data_dir, "music"))
        self.audio.play_music(MENU_MUSIC)

        # Register screens in the state machine
        self.screens: Dict[str, BaseScreen] = {
            "menu": MainMenuScreen(self),
            "level_select": LevelSelectScreen(self),
            "traveler": TravelerScreen(self),
            "consul": ConsulScreen(self),
            "fugitive": FugitiveScreen(self),
            "results": ResultsScreen(self),
            "howto": HowToPlayScreen(self),
            "settings": SettingsScreen(self),
        }
        self.current_screen_name: str = "menu"
        self.current_screen: BaseScreen = self.screens["menu"]
        self.current_screen.on_enter()
        self.running: bool = True
        if self.progress.run_count == 0 and self.progress.run_level == 1:
            self.start_fugitive_run()  # a new player starts with the game, not with a menu

    def _create_window(self) -> None:
        """Open the window at the chosen resolution (or the desktop size in fullscreen)."""
        settings = self.progress.settings
        if IS_WEB:
            # Fixed canvas; the page itself scales it to the size of the browser window
            self._attach_canvas(pygame.display.set_mode(WEB_RESOLUTION))
            return
        if settings.fullscreen:
            size, flags = self.desktop_size, pygame.FULLSCREEN
        else:
            size, flags = settings.resolution, pygame.RESIZABLE
            # Never open a window larger than the monitor
            if size[0] > self.desktop_size[0] or size[1] > self.desktop_size[1]:
                fitting = [
                    s for s in RESOLUTIONS if s[0] <= self.desktop_size[0] and s[1] <= self.desktop_size[1]
                ]
                size = max(fitting) if fitting else RESOLUTIONS[0]
        os.environ.setdefault("SDL_VIDEO_CENTERED", "1")
        try:
            window = pygame.display.set_mode(size, flags)
        except pygame.error:
            # A failed set_mode leaves the old window half-destroyed: restart the display module
            pygame.display.quit()
            pygame.display.init()
            pygame.display.set_caption(GAME_TITLE)
            window = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self._attach_canvas(window)

    def _attach_canvas(self, window: pygame.Surface) -> None:
        """Bind the virtual 1280x720 canvas to the current window surface."""
        window.fill((10, 18, 30))
        self.canvas: Canvas = Canvas(window)
        self.fonts.set_render_scale(self.canvas.scale)

    def mouse_pos(self) -> Tuple[int, int]:
        """Mouse position in canvas coordinates."""
        return self.canvas.to_virtual(pygame.mouse.get_pos())

    def toggle_fullscreen(self) -> None:
        """Switch between windowed and fullscreen mode."""
        if IS_WEB:
            return  # the itch.io page has its own fullscreen button
        self.progress.settings.fullscreen = not self.progress.settings.fullscreen
        self._create_window()
        self.progress.save()

    def cycle_resolution(self) -> None:
        """Choose the next window resolution that fits the monitor."""
        settings = self.progress.settings
        options = [
            s for s in RESOLUTIONS if s[0] <= self.desktop_size[0] and s[1] <= self.desktop_size[1]
        ] or [RESOLUTIONS[0]]
        idx = options.index(settings.resolution) if settings.resolution in options else -1
        settings.resolution = options[(idx + 1) % len(options)]
        settings.fullscreen = False
        self._create_window()
        self.progress.save()

    def toggle_language(self) -> None:
        """Switch between English and Russian and remember the choice."""
        settings = self.progress.settings
        settings.language = "en" if settings.language == "ru" else "ru"
        set_language(settings.language)
        self.progress.save()

    def change_screen(self, name: str) -> None:
        """Transition from the current screen to the named screen."""
        if name not in self.screens:
            raise ValueError(f"Unknown screen '{name}'")
        self.current_screen.on_exit()
        if name in ("menu", "level_select"):
            self.audio.play_music(MENU_MUSIC)
        self.current_screen_name = name
        self.current_screen = self.screens[name]
        self.current_screen.on_enter()

    def open_level_select(self, campaign_mode: str) -> None:
        """Open the level/shift selector for 'traveler' or 'consul'."""
        ls = self.screens["level_select"]
        if isinstance(ls, LevelSelectScreen):
            ls.set_campaign(campaign_mode)
        self.change_screen("level_select")

    def start_traveler_level(self, level_id: int) -> None:
        """Load and transition into Traveler level_id."""
        lvl = next((l for l in self.db.traveler_levels if l.id == level_id), None)
        if lvl is None:
            return
        ts = self.screens["traveler"]
        if isinstance(ts, TravelerScreen):
            ts.load_level(lvl)
        self.audio.play_music(LEVEL_MUSIC.get(level_id, "night_layover"))
        self.change_screen("traveler")

    def start_consul_shift(self, shift_id: int) -> None:
        """Load and transition into Consul shift_id."""
        sh = next((s for s in self.db.consul_shifts if s.id == shift_id), None)
        if sh is None:
            return
        cs = self.screens["consul"]
        if isinstance(cs, ConsulScreen):
            cs.load_shift(sh)
        self.audio.play_music(OFFICER_MUSIC)
        self.change_screen("consul")

    def start_fugitive_run(self, daily: str = "") -> None:
        """Start On the Run: a random case, or the case of the day (daily = its date)."""
        fs = self.screens["fugitive"]
        if isinstance(fs, FugitiveScreen):
            fs.new_run(daily)
        self.audio.play_music(FUGITIVE_MUSIC)
        self.change_screen("fugitive")

    def show_traveler_results(self, session: TravelerSession) -> None:
        """Transition to the Results screen for a completed Traveler level attempt."""
        rs = self.screens["results"]
        if isinstance(rs, ResultsScreen):
            rs.set_traveler_result(session)
        self.change_screen("results")

    def show_consul_results(self, session: ConsulSession) -> None:
        """Transition to the Results screen for a completed Consul shift."""
        rs = self.screens["results"]
        if isinstance(rs, ResultsScreen):
            rs.set_consul_result(session)
        self.change_screen("results")

    def step_frame(self, dt: Optional[float] = None) -> None:
        """Process events, update active screen, and render a single frame."""
        frame_dt = dt if dt is not None else min(0.1, self.clock.tick(FPS) / 1000.0)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.VIDEORESIZE:
                window = pygame.display.get_surface()
                if window is not None and window.get_size() != self.canvas.window_size:
                    self._attach_canvas(window)
                continue
            if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                event = pygame.event.Event(
                    event.type, {**event.dict, "pos": self.canvas.to_virtual(event.pos)}
                )
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    self.audio.toggle_mute()
                    self.progress.save()
                    if self.current_screen_name == "settings":
                        self.current_screen.on_enter()
                    continue
                if event.key == pygame.K_l:
                    self.toggle_language()
                    continue
                if event.key == pygame.K_F11:
                    self.toggle_fullscreen()
                    if self.current_screen_name == "settings":
                        self.current_screen.on_enter()
                    continue
            self.current_screen.handle_event(event)

        self.current_screen.update(frame_dt)
        self.current_screen.draw(self.canvas)
        pygame.display.flip()

    async def run(self) -> None:
        """Run the main 60 FPS game loop until quit."""
        while self.running:
            self.step_frame()
            await asyncio.sleep(0)  # gives the browser a chance to show the frame
        self.progress.save()
        pygame.quit()
