"""Main Menu screen for BORDER LINES."""

from typing import List, TYPE_CHECKING

import pygame

from game.ui import chase, gfx
from game.constants import (
    COLOR_ACCENT_BLUE,
    COLOR_ACCENT_GOLD,
    COLOR_ACCENT_PURPLE,
    COLOR_ACCENT_TEAL,
    COLOR_BG_PANEL_ALT,
    COLOR_DANGER_DARK,
    COLOR_TEXT_MAIN,
    COLOR_TEXT_MUTED,
    GAME_SUBTITLE,
    GAME_TITLE,
    GAME_VERSION,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from game.ui.drawing import (
    draw_backdrop,
    draw_boarding_pass,
    draw_flag,
    draw_land,
)
from game.systems.web import IS_WEB
from game.ui.screens import BaseScreen
from game.ui.screens.fugitive_screen import today
from game.ui.theme import draw_text_wrapped
from game.ui.widgets import Button, Tooltip

if TYPE_CHECKING:
    from game.app import Game


class MainMenuScreen(BaseScreen):
    """Title screen: Traveler and Border Officer campaigns, How to Play, Settings, and Quit."""

    def __init__(self, app: "Game") -> None:
        super().__init__(app)
        self.buttons: List[Button] = []
        self.tooltip = Tooltip()
        self.anim_time: float = 0.0

    def on_enter(self) -> None:
        """Rebuild menu buttons reflecting current campaign unlock status."""
        self._build_buttons()

    def _build_buttons(self) -> None:
        self.buttons.clear()
        progress = self.app.progress
        x, w, half = 90, 420, 205

        def add(rect: pygame.Rect, text: str, on_click, color, subtitle: str = "", tip: str = "") -> None:
            self.buttons.append(Button(rect, text, on_click, color, subtitle=subtitle, tooltip=tip))

        add(
            pygame.Rect(x, 262, w, 78), "PLAY: ON THE RUN", self._on_fugitive, COLOR_DANGER_DARK,
            f"Best: {progress.run_best}" if progress.run_best else "Clear your name. Do not get caught.",
            "A chase around the world. Every run is different.",
        )
        done = progress.daily_scores.get(today())
        add(
            pygame.Rect(x, 352, w, 60), "DAILY CASE", self._on_daily, COLOR_ACCENT_PURPLE,
            f"Your best today: {done}" if done else "A new case every day, the same for everyone",
        )
        t_done = progress.completed_traveler_count()
        add(
            pygame.Rect(x, 434, half, 60), "TRAVELER", self._on_traveler, COLOR_ACCENT_BLUE,
            f"Visa puzzles: {t_done}/{len(self.app.db.traveler_levels)}", "Collect the papers before the deadline.",
        )
        stars = sum(progress.consul_stars.values())
        add(
            pygame.Rect(x + w - half, 434, half, 60), "BORDER OFFICER", self._on_consul, COLOR_ACCENT_TEAL,
            f"Stars: {stars}/{3 * len(self.app.db.consul_shifts)}", "Check papers at the border.",
        )
        add(pygame.Rect(x, 508, half, 46), "HOW TO PLAY", self._on_howto, COLOR_BG_PANEL_ALT, "", "Rules and controls.")
        add(
            pygame.Rect(x + w - half, 508, half, 46), "SETTINGS", self._on_settings, COLOR_BG_PANEL_ALT, "",
            "Sound, language, text size.",
        )
        if not IS_WEB:
            add(pygame.Rect(x, 566, w, 46), "QUIT GAME", self._on_quit, COLOR_BG_PANEL_ALT)
        add(
            pygame.Rect(SCREEN_WIDTH - 156, 32, 132, 44), "RU / EN  [L]", self._on_language, COLOR_ACCENT_TEAL, "",
            "Switch the game language: English / Russian.",
        )

    def _on_language(self) -> None:
        self.app.audio.play("click")
        self.app.toggle_language()

    def _on_traveler(self) -> None:
        self.app.audio.play("click")
        self.app.open_level_select("traveler")

    def _on_fugitive(self) -> None:
        self.app.audio.play("click")
        self.app.start_fugitive_run()

    def _on_daily(self) -> None:
        self.app.audio.play("click")
        self.app.start_fugitive_run(today())

    def _on_consul(self) -> None:
        self.app.audio.play("click")
        self.app.open_level_select("consul")

    def _on_howto(self) -> None:
        self.app.audio.play("click")
        self.app.change_screen("howto")

    def _on_settings(self) -> None:
        self.app.audio.play("click")
        self.app.change_screen("settings")

    def _on_quit(self) -> None:
        self.app.audio.play("click")
        self.app.running = False

    def handle_event(self, event: pygame.event.Event) -> None:
        """Forward events to menu buttons."""
        for b in self.buttons:
            b.handle_event(event)

    def update(self, dt: float) -> None:
        """Update button hover animations."""
        self.anim_time += dt
        for b in self.buttons:
            b.update(dt)

    def draw(self, surface: gfx.Canvas) -> None:
        """Render the title, the menu buttons and the travel artwork on the right."""
        draw_backdrop(surface)
        self._draw_artwork(surface)

        fonts = self.app.fonts
        title = fonts.get(58, serif=True).render(GAME_TITLE, True, COLOR_ACCENT_GOLD)
        surface.blit(title, (88, 56))
        gfx.line(surface, COLOR_ACCENT_GOLD, (92, 138), (176, 138), 3)
        draw_text_wrapped(
            surface, GAME_SUBTITLE, fonts.get(20), COLOR_TEXT_MAIN, pygame.Rect(90, 152, 460, 60)
        )

        # Flags of all countries in the game
        for idx, cspec in enumerate(self.app.db.countries.values()):
            draw_flag(surface, pygame.Rect(91 + idx * 35, 212, 27, 18), cspec.flag)

        hovered_tip = ""
        for b in self.buttons:
            b.draw(surface, fonts)
            if b.hovered and b.tooltip:
                hovered_tip = b.tooltip

        audio_txt = "[M] Audio: MUTED" if self.app.progress.settings.muted else "[M] Audio: ON"
        fullscreen_txt = "" if IS_WEB else "[F11] Fullscreen  •  "
        foot_txt = f"{audio_txt}  •  {fullscreen_txt}rules simplified, checked Dec 2026  •  {GAME_VERSION}"
        foot = fonts.get(13).render(foot_txt, True, COLOR_TEXT_MUTED)
        surface.blit(foot, (92, SCREEN_HEIGHT - 40))

        if hovered_tip:
            self.tooltip.draw(surface, hovered_tip, self.app.mouse_pos(), fonts)

    def _draw_artwork(self, surface: gfx.Canvas) -> None:
        """World map, the hero's poster, Voss, and the red thread between them."""
        area = pygame.Rect(560, 110, 700, 420)
        key = ("menu_land",)
        layer = surface.sprites.get(key)
        if layer is None:
            draw_land(surface, area, (44, 68, 98))
            box = surface.box(area)
            surface.sprites[key] = surface.img.subsurface(box).copy()
        else:
            surface.img.blit(layer, surface.box(area).topleft)
        fonts = self.app.fonts
        gfx.shadow(surface, pygame.Rect(660, 180, 290, 400), radius=8, blur=34, dy=16, alpha=130)
        chase.draw_wanted_poster(surface, fonts, (805, 372), 4.0)
        chase.draw_photo_of_voss(surface, fonts, (1090, 330), -5.0)
        a, b = (805 - 13, 372 - 188), (1090 + 12, 330 - 128)
        chase.draw_string(surface, a, b)
        chase.draw_pin(surface, a)
        chase.draw_pin(surface, b)
        gfx.shadow(surface, pygame.Rect(948, 539, 300, 110), radius=30, blur=30, dy=10, alpha=120)
        draw_boarding_pass(surface, (1098, 590), 7.0, fonts)
