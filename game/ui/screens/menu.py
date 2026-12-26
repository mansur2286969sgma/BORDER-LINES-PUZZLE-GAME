"""Main Menu screen for BORDER LINES."""

from typing import List, TYPE_CHECKING

import pygame

from game.ui import gfx
from game.constants import (
    COLOR_ACCENT_BLUE,
    COLOR_ACCENT_GOLD,
    COLOR_ACCENT_TEAL,
    COLOR_BG_PANEL_ALT,
    COLOR_DANGER_DARK,
    COLOR_TEXT_MAIN,
    COLOR_TEXT_MUTED,
    CONSUL_UNLOCK_TRAVELER_LEVELS,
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
    draw_passport_cover,
)
from game.systems.web import IS_WEB
from game.ui.screens import BaseScreen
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
        cx = 290
        btn_w = 400
        btn_h = 60
        start_y = 270
        gap = 72

        t_done = self.app.progress.completed_traveler_count()
        t_stars = sum(self.app.progress.traveler_stars.values())
        self.buttons.append(
            Button(
                pygame.Rect(cx - btn_w // 2, start_y, btn_w, btn_h),
                "TRAVELER CAMPAIGN",
                on_click=self._on_traveler,
                bg_color=COLOR_ACCENT_BLUE,
                subtitle=f"Plan Visas & Routes ({t_done}/{len(self.app.db.traveler_levels)} done, stars: {t_stars})",
                tooltip="Collect the papers before the deadline.",
            )
        )

        self.buttons.append(
            Button(
                pygame.Rect(cx - btn_w // 2, start_y + gap, btn_w, btn_h),
                "ON THE RUN",
                on_click=self._on_fugitive,
                bg_color=COLOR_DANGER_DARK,
                subtitle="Strategy: find proof, stay free",
                tooltip="Clear your name before the hearing. Every run is different.",
            )
        )

        consul_unlocked = self.app.progress.is_consul_campaign_unlocked()
        c_stars = sum(self.app.progress.consul_stars.values())
        consul_sub = (
            f"Inspect Applicants at the Desk (stars: {c_stars}/{3 * len(self.app.db.consul_shifts)})"
            if consul_unlocked
            else f"Locked — Complete {CONSUL_UNLOCK_TRAVELER_LEVELS} Traveler levels to unlock"
        )
        self.buttons.append(
            Button(
                pygame.Rect(cx - btn_w // 2, start_y + gap * 2, btn_w, btn_h),
                "BORDER OFFICER CAMPAIGN" if consul_unlocked else "BORDER OFFICER (LOCKED)",
                on_click=self._on_consul,
                bg_color=COLOR_ACCENT_TEAL,
                subtitle=consul_sub,
                enabled=consul_unlocked,
                tooltip=(
                    "Check papers at the border."
                    if consul_unlocked
                    else f"Complete the first {CONSUL_UNLOCK_TRAVELER_LEVELS} Traveler Campaign levels to unlock!"
                ),
            )
        )

        self.buttons.append(
            Button(
                pygame.Rect(cx - btn_w // 2, start_y + gap * 3, btn_w, 46),
                "HOW TO PLAY",
                on_click=self._on_howto,
                bg_color=COLOR_BG_PANEL_ALT,
                tooltip="Rules and controls.",
            )
        )

        self.buttons.append(
            Button(
                pygame.Rect(cx - btn_w // 2, start_y + gap * 3 + 58, btn_w, 46),
                "SETTINGS",
                on_click=self._on_settings,
                bg_color=COLOR_BG_PANEL_ALT,
                tooltip="Sound, language, text size.",
            )
        )

        if not IS_WEB:
            self.buttons.append(
                Button(
                    pygame.Rect(cx - btn_w // 2, start_y + gap * 3 + 116, btn_w, 46),
                    "QUIT GAME",
                    on_click=self._on_quit,
                    bg_color=COLOR_BG_PANEL_ALT,
                )
            )

        self.buttons.append(
            Button(
                pygame.Rect(SCREEN_WIDTH - 156, 32, 132, 44),
                "RU / EN  [L]",
                on_click=self._on_language,
                bg_color=COLOR_ACCENT_TEAL,
                tooltip="Switch the game language: English / Russian.",
            )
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
        surface.blit(title, (88, 66))
        gfx.line(surface, COLOR_ACCENT_GOLD, (92, 148), (176, 148), 3)
        draw_text_wrapped(
            surface, GAME_SUBTITLE, fonts.get(18), COLOR_TEXT_MAIN, pygame.Rect(90, 160, 460, 60)
        )

        # Flags of all countries in the game
        for idx, cspec in enumerate(self.app.db.countries.values()):
            draw_flag(surface, pygame.Rect(91 + idx * 33, 222, 27, 18), cspec.flag)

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
        """World map, passport and boarding pass."""
        area = pygame.Rect(560, 110, 700, 420)
        key = ("menu_land",)
        layer = surface.sprites.get(key)
        if layer is None:
            draw_land(surface, area, (44, 68, 98))
            box = surface.box(area)
            surface.sprites[key] = surface.img.subsurface(box).copy()
        else:
            surface.img.blit(layer, surface.box(area).topleft)
        gfx.shadow(surface, pygame.Rect(810, 215, 230, 330), radius=30, blur=34, dy=16, alpha=130)
        draw_passport_cover(surface, (925, 370), -9.0, self.app.fonts)
        gfx.shadow(surface, pygame.Rect(930, 500, 300, 110), radius=30, blur=30, dy=10, alpha=120)
        draw_boarding_pass(surface, (1070, 550), 7.0, self.app.fonts)
