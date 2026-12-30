"""On the Run screen: the chase map, what can be done, the evidence board and the ending."""

import math
import time
from typing import Dict, List, Optional, Tuple, TYPE_CHECKING

import pygame

from game.campaigns.fugitive import (
    ARRESTED,
    BORDER,
    COVER,
    EVENT,
    HEARING,
    HEARING_DAY,
    LOST_CASE,
    PLAYING,
    PROOF_NEEDED,
    SHOWDOWN,
    WON,
    FugitiveSession,
    Option,
)
from game.constants import (
    COLOR_ACCENT_BLUE,
    COLOR_ACCENT_GOLD,
    COLOR_ACCENT_ORANGE,
    COLOR_ACCENT_PURPLE,
    COLOR_ACCENT_TEAL,
    COLOR_BG_DARK,
    COLOR_BG_PANEL,
    COLOR_BG_PANEL_ALT,
    COLOR_BORDER,
    COLOR_DANGER,
    COLOR_DANGER_DARK,
    COLOR_SUCCESS,
    COLOR_SUCCESS_DARK,
    COLOR_TEXT_BLUE,
    COLOR_TEXT_MAIN,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_TEAL,
    COLOR_TEXT_VIOLET,
    GAME_URL,
    SCREEN_WIDTH,
)
from game.core.models import ENTRY_TO_DOC, ENTRY_VISA_FREE
from game.systems.web import copy_text
from game.ui import chase, gfx
from game.ui.drawing import draw_backdrop, draw_flag, draw_plane, draw_world_map, flight_arc, map_pin
from game.ui.effects import ParticleSystem, ease_out_cubic
from game.ui.screens import BaseScreen
from game.ui.screens.chase_scenes import CoverScene, EventScene, QuestionsScene, Scene, ShowdownScene
from game.ui.theme import draw_text_wrapped, fit_text
from game.ui.widgets import Button, Panel, Tooltip

if TYPE_CHECKING:
    from game.app import Game

ENTRY_COLORS = {
    "visa_free": COLOR_SUCCESS,
    "eta": COLOR_TEXT_TEAL,
    "e_visa": COLOR_TEXT_VIOLET,
    "visa_required": COLOR_ACCENT_ORANGE,
}
OPTION_COLORS = {
    "work": COLOR_ACCENT_BLUE,
    "quiet": COLOR_ACCENT_BLUE,
    "hide": COLOR_ACCENT_TEAL,
    "evidence": COLOR_SUCCESS_DARK,
    "visa": COLOR_ACCENT_PURPLE,
    "shady": COLOR_DANGER_DARK,
    "go": COLOR_SUCCESS_DARK,
    "tip": COLOR_BG_PANEL_ALT,
}
OPTION_TIPS = {
    "work": "Good money, but your name is on the papers. Voss will come here.",
    "quiet": "Less money, almost no trace.",
    "hide": "A quiet room. The police lose interest.",
    "evidence": "Put it on the board. You need 100 proof.",
    "visa": "A real visa takes days, but you can wait anywhere. Voss will come here.",
    "shady": "Works at once, but you must remember who you are.",
    "tip": "An anonymous call. Voss flies to the wrong country.",
}
MAP_RECT = pygame.Rect(20, 68, 780, 318)
RANKS = ((1950, "GHOST"), (1700, "PROFESSIONAL"), (1400, "LUCKY AMATEUR"), (0, "BARELY ALIVE"))
FLIGHT_SECONDS = 1.0


def heat_color(heat: float) -> Tuple[int, int, int]:
    """Green, orange, red."""
    return COLOR_SUCCESS if heat < 35 else COLOR_ACCENT_ORANGE if heat < 70 else COLOR_DANGER


def rank_name(session: FugitiveSession) -> str:
    """Title for the final screen."""
    if session.status != WON:
        return "STILL WANTED"
    return next(name for points, name in RANKS if session.score >= points)


class FugitiveScreen(BaseScreen):
    """Interactive screen for one On the Run game."""

    def __init__(self, app: "Game") -> None:
        super().__init__(app)
        self.session: Optional[FugitiveSession] = None
        self.daily: str = ""
        self.target: str = ""
        self.show_intro: bool = True
        self.scene: Optional[Scene] = None
        self.option_buttons: List[Button] = []
        self.dangerous: List[Button] = []
        self.node_rects: Dict[str, pygame.Rect] = {}
        self.particles = ParticleSystem()
        self.tooltip = Tooltip()
        self.time = 0.0
        self.beat = 0.0
        self.shake = 0.0
        self.flight = 0.0  # seconds of the flight animation left
        self.flight_path: Tuple[str, str] = ("", "")
        self.end_time = 0.0
        self.shown_day = 1.0
        self.shown_heat = 0.0
        self.hero_pos: Tuple[float, float] = (0.0, 0.0)
        self.voss_pos: Tuple[float, float] = (0.0, 0.0)
        self.is_record = False
        self.copied = ""
        self.top_buttons = [
            Button(pygame.Rect(1034, 11, 112, 36), "New run [R]", self._on_new_run, COLOR_BG_PANEL_ALT),
            Button(pygame.Rect(1156, 11, 104, 36), "Menu [Esc]", self._on_menu, COLOR_BG_PANEL_ALT),
        ]
        self.start_button = Button(
            pygame.Rect(640, 520, 330, 60), "RUN!", self._on_start, COLOR_DANGER_DARK
        )
        self.end_buttons = [
            Button(pygame.Rect(800, 452, 380, 62), "TRY AGAIN", self._on_new_run, COLOR_SUCCESS_DARK),
            Button(pygame.Rect(800, 526, 380, 50), "COPY RESULT", self._on_copy, COLOR_ACCENT_BLUE),
            Button(pygame.Rect(800, 588, 380, 50), "BACK TO MENU", self._on_menu, COLOR_BG_PANEL_ALT),
        ]

    # ------------------------------------------------------------------- run

    def new_run(self, daily: str = "") -> None:
        """Start again. daily: a date like 2026-12-31; everybody gets the same case that day."""
        self.daily = daily
        seed = int(daily.replace("-", "")) if daily else None
        # A daily case has to be equal for everyone, so only normal runs get the easy start
        easy = not daily and self.app.progress.run_count < 2
        self.session = FugitiveSession(self.app.engine, self.app.data_dir, seed, easy)
        self.target = min(
            self.session.leads, key=lambda c: (self.session.entry_type(c) != ENTRY_VISA_FREE, c)  # type: ignore[union-attr]
        )
        self.show_intro = True
        self.scene = None
        self.flight = 0.0
        self.end_time = 0.0
        self.shown_day = 1.0
        self.shown_heat = self.session.heat
        self.copied = ""
        self.particles.clear()
        self.hero_pos = map_pin(self.session.location, MAP_RECT)
        self.voss_pos = map_pin(self.session.hunter.at, MAP_RECT)
        self._rebuild()

    def _coach(self) -> str:
        """Short advice during the first games."""
        s = self.session
        if s is None or self.app.progress.run_count >= 2:
            return ""
        if s.proof >= PROOF_NEEDED:
            return "Enough proof! Fly home to Kazakhstan."
        if s.location in s.leads and s.location not in s.found | s.burned:
            return "Get the evidence before Voss arrives."
        if s.eta() <= 3:
            return "Voss is close. Leave the country!"
        if len(s.route) == 1:
            return "Gold dots are evidence. Green countries need no visa. Pick one and fly."
        if s.money < 100:
            return "No money? Work quietly, Voss will not notice."
        return "Orange countries need a visa: a real one is slow, a fake one is risky."

    # --------------------------------------------------------------- buttons

    def _rebuild(self) -> None:
        self.option_buttons = []
        self.dangerous = []
        if self.session is None:
            return
        for idx, option in enumerate(self.session.local_options()):
            self._add_button(option, 101 + idx * 45, "")
        for idx, option in enumerate(self.session.travel_options(self.target)):
            self._add_button(option, 314 + idx * 45, self.target)

    def _add_button(self, option: Option, y: int, target: str) -> None:
        session = self.session
        assert session is not None
        parts = [f"+{option.days}d", f"+${option.money}" if option.money >= 0 else f"-${-option.money}"]
        if option.heat:
            parts.append(f"wanted +{option.heat}" if option.heat > 0 else f"wanted {option.heat}")
        tip = OPTION_TIPS.get(option.id, "")
        if option.id == "go":
            if session.crosses_border(target):
                parts.append(f"border check {session.border_risk(target)}%")
                tip = "The officer may ask questions. Pay attention to your own trip."
            else:
                tip = "No passport control inside the Schengen area."
        elif option.id == "visa" and option.enabled:
            parts.append(option.note)
        if option.danger and option.enabled:
            parts = parts[:2] + (["VOSS IS THERE!"] if option.id == "go" else ["VOSS ARRIVES FIRST!"])
        if option.note:
            tip = f"{option.note}\n{tip}"
            if not option.enabled:
                parts = [option.note]
        button = Button(
            pygame.Rect(826, y, 420, 41),
            option.label,
            on_click=lambda oid=option.id, t=target: self._on_option(oid, t),
            bg_color=OPTION_COLORS[option.id],
            subtitle="  •  ".join(parts),
            enabled=option.enabled,
            tooltip=tip,
        )
        self.option_buttons.append(button)
        if option.danger and option.enabled:
            self.dangerous.append(button)

    def _on_option(self, option_id: str, target: str) -> None:
        session = self.session
        if session is None or self.flight > 0:
            return
        start = session.location
        session.act(option_id, target)
        if option_id == "go":
            self.app.audio.play("whoosh")
            self.flight = FLIGHT_SECONDS
            self.flight_path = (start, target)
        else:
            sounds = {"work": "coin", "quiet": "coin", "hide": "page", "tip": "click"}
            self.app.audio.play(sounds.get(option_id, "stamp"))
            if option_id == "evidence" and session.location in session.found:
                index = list(session.leads).index(session.location)
                self.particles.spawn_confetti(142 + index * 247, 600, count=26)
                self.shake = 0.5
            self._continue()
        self._rebuild()

    def _continue(self) -> None:
        """Open the scene the rules are waiting for, or the ending."""
        session = self.session
        if session is None:
            return
        self.scene = None
        app, name = self.app, self.app.engine.country_name
        if session.status != PLAYING:
            self._finish()
        elif session.pending == COVER and session.cover is not None:
            self.scene = CoverScene(app, self._cover_done, session.cover)
        elif session.pending == BORDER:
            goal = session._going_to
            permit = session.permit_for(goal)
            seconds = 8.0 if permit is not None and permit.shady else 9.0
            if app.progress.run_count < 2:
                seconds += 4.0
            self.scene = QuestionsScene(
                app, self._border_done, session.questions, session.mistakes_allowed, seconds,
                f"BORDER CONTROL: {name(goal)}", goal, chase.officer_portrait(goal, session.day),
            )
        elif session.pending == HEARING:
            self.scene = QuestionsScene(
                app, self._court_done, session.questions, len(session.questions), 14.0,
                "THE COURT", session.home, chase.JUDGE, court=True,
            )
        elif session.pending == SHOWDOWN:
            app.audio.play("alarm")
            self.scene = ShowdownScene(app, self._showdown_done, session)
        elif session.pending == EVENT:
            app.audio.play("page")
            self.scene = EventScene(app, self._continue_and_rebuild, session)
        if self.target == session.location and session.status == PLAYING:
            open_leads = [c for c in session.leads if c not in session.found | session.burned and c != session.location]
            if session.proof >= PROOF_NEEDED and session.location != session.home:
                self.target = session.home
            elif open_leads:
                self.target = open_leads[0]
        self._rebuild()

    def _continue_and_rebuild(self) -> None:
        self._continue()

    def _cover_done(self) -> None:
        assert self.session is not None
        self.session.pending = ""
        self._continue()

    def _border_done(self, mistakes: int) -> None:
        assert self.session is not None
        self.session.resolve_border(mistakes <= self.session.mistakes_allowed)
        self._continue()

    def _court_done(self, mistakes: int) -> None:
        assert self.session is not None
        self.session.resolve_court(mistakes)
        self._continue()

    def _showdown_done(self, choice: str, success: bool) -> None:
        session = self.session
        assert session is not None
        start = session.location
        session.resolve_showdown(choice, success)
        self.scene = None
        if session.status == PLAYING:
            self.flight, self.flight_path = FLIGHT_SECONDS, (start, session.location)
            self.app.audio.play("whoosh")
        else:
            self._continue()
        self._rebuild()

    def _finish(self) -> None:
        session = self.session
        assert session is not None
        self.end_time = 0.0
        self.shake = 0.7
        won = session.status == WON
        self.is_record = self.app.progress.record_run(session.score, won, self.daily)
        self.end_buttons[0].text = "NEXT CASE" if won and not self.daily else "TRY AGAIN"
        self.app.audio.play("success" if won else "alarm")
        if won:
            self.particles.spawn_confetti(980, 200, count=90)

    def _on_start(self) -> None:
        self.app.audio.play("stamp")
        self.show_intro = False
        self.shake = 0.5

    def _on_new_run(self) -> None:
        self.app.audio.play("page")
        self.new_run(self.daily)
        self.show_intro = False

    def _on_menu(self) -> None:
        self.app.audio.play("click")
        self.app.change_screen("menu")

    def share_text(self) -> str:
        """Result for a comment or a chat."""
        s = self.session
        assert s is not None
        codes = [self.app.db.countries[c].short_code for c in s.route]
        flags = "→".join("".join(chr(0x1F1E6 + ord(ch) - 65) for ch in code) for code in codes)
        title = f"Daily case {self.daily}" if self.daily else "On the Run"
        result = f"CLEARED on day {s.day}" if s.status == WON else f"Failed on day {s.day}, proof {s.proof}/100"
        lines = [f"BORDER LINES | {title}", f"{result} | {rank_name(s)} | {s.score} points", flags]
        if s.near_miss:
            lines.append(f"Voss missed me by {s.near_miss} day{'s' if s.near_miss > 1 else ''}")
        return "\n".join(lines + [GAME_URL])

    def _on_copy(self) -> None:
        self.app.audio.play("click")
        self.copied = "Copied! Paste it in the comments." if copy_text(self.share_text()) else "The browser blocked copying."

    def _active_buttons(self) -> List[Button]:
        if self.show_intro:
            return [self.start_button]
        if self.session is not None and self.session.status != PLAYING:
            return self.end_buttons if self.end_time > 0.6 else []
        if self.flight > 0:
            return self.top_buttons
        return self.top_buttons + self.option_buttons

    # ---------------------------------------------------------------- events

    def handle_event(self, event: pygame.event.Event) -> None:
        """Keyboard shortcuts, scenes, buttons and country selection."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._on_menu()
            return
        if self.scene is not None:
            self.scene.handle_event(event)
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r and not self.show_intro:
                self._on_new_run()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE) and self.show_intro:
                self._on_start()
            return
        for button in self._active_buttons():
            if button.handle_event(event):
                return  # the list of buttons may have changed
        if self.show_intro or self.session is None or self.session.status != PLAYING or self.flight > 0:
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for cid, rect in self.node_rects.items():
                if rect.collidepoint(event.pos):
                    self.target = cid
                    self.app.audio.play("click")
                    self._rebuild()
                    break

    def update(self, dt: float) -> None:
        """Advance animations."""
        self.time += dt
        self.shake = max(0.0, self.shake - dt * 2.0)
        self.particles.update(dt)
        session = self.session
        if session is None:
            return
        if self.flight > 0:
            self.flight -= dt
            if self.flight <= 0:
                self.flight = 0.0
                self._continue()
        elif self.scene is not None:
            self.scene.update(dt)
        if session.status != PLAYING and self.flight <= 0:
            self.end_time += dt
        k = min(1.0, dt * 5.0)
        self.shown_day += max(-60.0, min(12.0 * dt, session.day - self.shown_day))
        self.shown_heat += (session.heat - self.shown_heat) * k
        goal = self._voss_goal(session)
        self.voss_pos = (self.voss_pos[0] + (goal[0] - self.voss_pos[0]) * k, self.voss_pos[1] + (goal[1] - self.voss_pos[1]) * k)
        self.beat -= dt
        calm = self.show_intro or self.scene is not None or session.status != PLAYING
        if not calm and session.eta() <= 2 and self.beat <= 0:
            self.beat = 1.6
            self.app.audio.play("heartbeat")
        for button in self._active_buttons():
            button.update(dt)

    @staticmethod
    def _voss_goal(session: FugitiveSession) -> Tuple[float, float]:
        """Where Voss is on the map; between two countries while she flies."""
        h = session.hunter
        if not h.flying:
            return map_pin(h.at, MAP_RECT)
        path = flight_arc(map_pin(h.at, MAP_RECT), map_pin(h.dest, MAP_RECT))
        return path[round((1 - h.left / max(1, h.total)) * (len(path) - 1))]

    # --------------------------------------------------------------- drawing

    def draw(self, surface: gfx.Canvas) -> None:
        """Render the whole screen."""
        session = self.session
        if session is None:
            draw_backdrop(surface)
            return
        if self.scene is not None and self.scene.full_screen:
            self.scene.draw(surface)
            return
        draw_backdrop(surface)
        fonts = self.app.fonts
        if session.status != PLAYING and self.flight <= 0:
            self._draw_ending(surface, session)
            self.particles.draw(surface, fonts.get(18, bold=True))
            chase.shake(surface, self.shake)
            return
        if self.show_intro:
            self._draw_intro(surface)
            return
        self._draw_top_bar(surface, session)
        self._draw_map(surface, session)
        self._draw_voss_strip(surface, session)
        self._draw_actions(surface, session)
        self._draw_evidence(surface, session)
        if session.eta() <= 2 and self.scene is None:
            chase.danger_edges(surface, 0.45 + 0.4 * math.sin(self.time * 4))
        if self.scene is not None:
            self.scene.draw(surface)
        elif self.flight <= 0:
            tip = next((b.tooltip for b in self.top_buttons + self.option_buttons if b.hovered and b.tooltip), "")
            if tip:
                self.tooltip.draw(surface, tip, self.app.mouse_pos(), fonts)
        self.particles.draw(surface, fonts.get(18, bold=True))
        chase.shake(surface, self.shake)

    def _draw_top_bar(self, surface: gfx.Canvas, session: FugitiveSession) -> None:
        fonts = self.app.fonts
        gfx.rect(surface, COLOR_BG_DARK, pygame.Rect(0, 0, SCREEN_WIDTH, 58))
        gfx.line(surface, COLOR_BORDER, (0, 58), (SCREEN_WIDTH, 58), 2)
        title = "DAILY CASE" if self.daily else "ON THE RUN"
        surface.blit(fonts.get(20, bold=True).render(title, True, COLOR_ACCENT_GOLD), (24, 16))
        day = int(self.shown_day + 0.001)
        left = HEARING_DAY - day
        self._stat(
            surface, 172, 214, f"DAY {day} / Hearing D{HEARING_DAY}", COLOR_DANGER if left < 12 else COLOR_TEXT_MAIN,
            day * 100 / HEARING_DAY, COLOR_DANGER if left < 12 else COLOR_ACCENT_BLUE,
        )
        self._stat(
            surface, 396, 170, f"MONEY: ${session.money}", COLOR_SUCCESS if session.money >= 60 else COLOR_ACCENT_ORANGE
        )
        heat = round(self.shown_heat)
        self._stat(surface, 576, 220, f"WANTED {heat}%", COLOR_TEXT_MAIN, heat, heat_color(heat))
        self._stat(
            surface, 806, 210, f"PROOF {session.proof} / {PROOF_NEEDED}", COLOR_TEXT_MAIN, session.proof, COLOR_ACCENT_GOLD
        )

    def _stat(self, surface: gfx.Canvas, x: int, width: int, text: str, color, value: float = -1, bar=None) -> None:
        """A box in the top bar, with a progress line at the bottom if bar is a color."""
        box = pygame.Rect(x, 10, width, 38)
        gfx.rect(surface, COLOR_BG_PANEL, box, border_radius=6)
        if bar is not None:
            fill = round((width - 16) * min(100, max(0, value)) / 100)
            gfx.rect(surface, COLOR_BG_DARK, pygame.Rect(x + 8, 38, width - 16, 5), border_radius=2)
            if fill >= 4:
                gfx.rect(surface, bar, pygame.Rect(x + 8, 38, fill, 5), border_radius=2)
        gfx.rect(surface, COLOR_BORDER, box, width=1, border_radius=6)
        font = self.app.fonts.get(16, bold=True)
        text_s = font.render(fit_text(text, font, width - 12), True, color)
        y = box.centery - text_s.get_height() // 2 - (4 if bar is not None else 0)
        surface.blit(text_s, (box.centerx - text_s.get_width() // 2, y))

    def _draw_map(self, surface: gfx.Canvas, session: FugitiveSession) -> None:
        fonts, engine = self.app.fonts, self.app.engine
        labels = {}
        for cid in self.app.db.countries:
            entry = session.entry_type(cid)
            text = "VISA-FREE" if entry == ENTRY_VISA_FREE else "VISA"
            if entry in ENTRY_TO_DOC and entry != "visa_required":
                text = engine.doc_name(ENTRY_TO_DOC[entry], cid)
            color = ENTRY_COLORS.get(entry, COLOR_TEXT_MUTED)
            waiting = session.permit_in_process(cid)
            if entry != ENTRY_VISA_FREE and session.permit_for(cid):
                text, color = "OPEN", COLOR_SUCCESS
            elif waiting:
                text, color = f"READY D{waiting.ready_day}", COLOR_TEXT_BLUE
            labels[cid] = (text, color)
        flying = self.flight > 0
        self.node_rects = draw_world_map(
            surface=surface,
            rect=MAP_RECT,
            countries=self.app.db.countries,
            origin_id=session.home,
            destination_id=session.location if flying else self.target,
            transit_ids=[],
            font_small=fonts.get(11),
            font_bold=fonts.get(13, bold=True),
            selected_country_id=None if flying else self.target,
            entry_labels=labels,
            location_id=session.location,
        )
        pulse = round((self.time * 0.9) % 1.0 * 10) / 10
        for cid in session.leads:
            if cid not in session.found | session.burned:
                rect = self.node_rects[cid]
                urgent = cid in session.burn_day and session.burn_day[cid] - session.day <= 8
                color = COLOR_DANGER if urgent and pulse < 0.5 else COLOR_ACCENT_GOLD
                gfx.circle(surface, COLOR_BG_DARK, (rect.right - 4, rect.y + 3), 9)
                gfx.circle(surface, color, (rect.right - 4, rect.y + 3), 7)

        # Voss and her way
        h = session.hunter
        if h.flying:
            path = flight_arc(map_pin(h.at, MAP_RECT), map_pin(h.dest, MAP_RECT))
            shift = int(self.time * 8) % 2
            for i in range(shift, len(path) - 1, 2):
                gfx.line(surface, (236, 84, 74), path[i], path[i + 1], 2.5)
        self._draw_hero(surface, session, pulse)
        chase.draw_token(surface, self.voss_pos, (222, 52, 46), True, pulse)

        # One line of news at the bottom of the map
        coach = self._coach()
        text = coach or session.log[-1]
        font = fonts.get(15, bold=True)
        img = font.render(fit_text(text, font, 520), True, COLOR_BG_DARK if coach else COLOR_TEXT_MAIN)
        box = pygame.Rect(MAP_RECT.right - img.get_width() - 34, MAP_RECT.bottom - 38, img.get_width() + 24, 28)
        gfx.rect(surface, COLOR_ACCENT_GOLD if coach else COLOR_BG_DARK, box, border_radius=6)
        surface.blit(img, (box.x + 12, box.centery - img.get_height() // 2))

    def _draw_hero(self, surface: gfx.Canvas, session: FugitiveSession, pulse: float) -> None:
        if self.flight <= 0:
            self.hero_pos = map_pin(session.location, MAP_RECT)
            chase.draw_token(surface, self.hero_pos, COLOR_ACCENT_GOLD, False, pulse)
            return
        a, b = (map_pin(c, MAP_RECT) for c in self.flight_path)
        path = flight_arc(a, b, 60)
        t = ease_out_cubic(1 - self.flight / FLIGHT_SECONDS)
        i = min(len(path) - 2, int(t * (len(path) - 1)))
        for p, q in zip(path[: i + 1], path[1 : i + 1]):
            gfx.line(surface, COLOR_ACCENT_GOLD, p, q, 2.5)
        angle = math.atan2(path[i + 1][1] - path[i][1], path[i + 1][0] - path[i][0])
        draw_plane(surface, path[i], angle, 19, (255, 250, 236))

    def _draw_voss_strip(self, surface: gfx.Canvas, session: FugitiveSession) -> None:
        """The number that matters most: in how many days Voss is here."""
        fonts, name = self.app.fonts, self.app.engine.country_name
        box = pygame.Rect(20, 394, 780, 106)
        eta = session.eta()
        hot = eta <= 3
        top, bottom = ((104, 34, 40), (66, 24, 34)) if hot else ((46, 50, 72), (32, 36, 56))
        gfx.shadow(surface, box, 12, 14, 5)
        gfx.gradient(surface, box, top, bottom, radius=12)
        gfx.rect(surface, COLOR_DANGER if hot else COLOR_BORDER, box, width=1, border_radius=12)
        chase.draw_voss(surface, pygame.Rect(32, 402, 78, 90))
        surface.blit(fonts.get(18, bold=True).render("INSPECTOR VOSS", True, COLOR_ACCENT_GOLD), (126, 404))
        h = session.hunter
        if h.flying:
            line = f"Flying to {name(h.dest)}: lands in {h.left}d"
        else:
            line = f"Searching {name(h.at)}: {h.left}d more"
        surface.blit(fonts.get(17).render(line, True, COLOR_TEXT_MAIN), (126, 432))
        rows = session.log[-1] if self._coach() else (session.log[-2] if len(session.log) > 1 else "")
        f_small = fonts.get(14)
        surface.blit(f_small.render(fit_text(rows, f_small, 400), True, COLOR_TEXT_MUTED), (126, 462))
        label = fonts.get(14, bold=True).render("SHE IS HERE IN", True, COLOR_TEXT_MUTED)
        cx = 676
        surface.blit(label, (cx - label.get_width() // 2, 402))
        color = COLOR_DANGER if hot else COLOR_ACCENT_ORANGE if eta <= 6 else COLOR_SUCCESS
        if hot and math.sin(self.time * 6) > 0.2:
            color = (255, 190, 176)
        number = fonts.get(50, serif=True).render(str(eta), True, color)
        word = fonts.get(18, bold=True).render("days" if eta != 1 else "day", True, color)
        x = cx - (number.get_width() + 10 + word.get_width()) // 2
        surface.blit(number, (x, 418))
        surface.blit(word, (x + number.get_width() + 10, 450))

    def _draw_actions(self, surface: gfx.Canvas, session: FugitiveSession) -> None:
        fonts, name = self.app.fonts, self.app.engine.country_name
        Panel(pygame.Rect(812, 68, 448, 432)).draw(surface, fonts)
        f_head = fonts.get(16, bold=True)
        surface.blit(f_head.render(f"HERE: {name(session.location)}", True, COLOR_ACCENT_GOLD), (828, 75))
        gfx.line(surface, COLOR_BORDER, (826, 286), (1246, 286))
        if self.target == session.location:
            hint = fonts.get(15).render("Click another country on the map.", True, COLOR_TEXT_MUTED)
            surface.blit(hint, (828, 292))
        else:
            surface.blit(f_head.render(f"NEXT: {name(self.target)}", True, COLOR_ACCENT_GOLD), (828, 289))
        for button in self.top_buttons + self.option_buttons:
            button.draw(surface, fonts)
        if math.sin(self.time * 6) > -0.3:
            for button in self.dangerous:
                gfx.rect(surface, (255, 96, 84), button.rect.inflate(4, 4), width=2, border_radius=10)

    def _draw_evidence(self, surface: gfx.Canvas, session: FugitiveSession) -> None:
        fonts = self.app.fonts
        board = pygame.Rect(20, 508, SCREEN_WIDTH - 40, 204)
        chase.draw_cork(surface, board)
        pins = []
        for idx, lead in enumerate(session.leads.values()):
            cid = lead.country
            state = "found" if cid in session.found else "burned" if cid in session.burned else "open"
            center = (146 + idx * 247, 612 + (idx % 2) * 5)
            angle = (-1.6, 1.1, -0.7, 1.8, -1.2)[idx]
            tag = f"Burns on day {session.burn_day[cid]}" if cid in session.burn_day else ""
            country = self.app.db.countries[cid]
            chase.draw_evidence_card(
                surface, fonts, lead, state, tag, lambda cv, r, c=country: draw_flag(cv, r, c.flag), country.name,
                center, (232, 164), angle,
            )
            pin = (center[0] - 8, center[1] - 78)
            pins.append((pin, state))
        found = [p for p, state in pins if state == "found"]
        for a, b in zip(found, found[1:]):
            chase.draw_string(surface, a, b)
        for pin, state in pins:
            chase.draw_pin(surface, pin, chase.RED if state != "open" else (66, 110, 160))

    # ------------------------------------------------------ start and ending

    def _draw_intro(self, surface: gfx.Canvas) -> None:
        fonts = self.app.fonts
        chase.draw_wanted_poster(surface, fonts, (400, 372), 3.0, size=(330, 455))
        x = 640
        title = "DAILY CASE" if self.daily else "ON THE RUN"
        surface.blit(fonts.get(50, serif=True).render(title, True, COLOR_ACCENT_GOLD), (x, 128))
        if self.daily:
            note = "One case a day, the same for everyone."
            surface.blit(fonts.get(17).render(note, True, COLOR_TEXT_MUTED), (x + 2, 196))
        texts = (
            ("Viktor stole the money and signed your name.", COLOR_TEXT_MAIN),
            ("Collect 100 proof around the world and bring it home before day 60.", COLOR_TEXT_MAIN),
            ("Inspector Voss is already on the plane.", (255, 142, 128)),
        )
        y = 232
        for text, color in texts:
            y = draw_text_wrapped(surface, text, fonts.get(24, serif=True), color, pygame.Rect(x, y, 500, 110)) + 18
        self.start_button.draw(surface, fonts)

    def _draw_ending(self, surface: gfx.Canvas, session: FugitiveSession) -> None:
        fonts, name = self.app.fonts, self.app.engine.country_name
        headline, story = {
            WON: ("WRONG MAN CLEARED", "The judge read the papers twice. Then he asked where Viktor is."),
            ARRESTED: (f"CAUGHT: {name(session.location)}", "Two people in plain clothes. They already knew his name."),
            LOST_CASE: ("JUDGE LAUGHS AT THE EVIDENCE", "The accused could not remember where he found it."),
        }.get(session.status, ("GUILTY WITHOUT A WORD", "The hearing was held without him. Viktor sent flowers."))
        facts = [f"Countries visited: {len(set(session.route))}", f"Proof: {max(0, session.proof)}"]
        if session.near_miss:
            facts.append(f"Closest call: Voss was {session.near_miss}d late")
        if session.escapes + session.fails:
            facts.append(f"Meetings with Voss: {session.escapes + session.fails}")
        t = ease_out_cubic(min(1.0, self.end_time / 0.5))
        center = (400, 360 + (1 - t) * 700)
        chase.draw_newspaper(
            surface, fonts, center, 1.6, headline, story, facts, f"Day {min(session.day, HEARING_DAY)} of {HEARING_DAY}",
            session.status == WON,
        )
        if self.end_time < 0.6:
            return
        rank = fonts.get(30, serif=True).render(
            rank_name(session), True, COLOR_ACCENT_GOLD if session.status == WON else (255, 142, 128)
        )
        surface.blit(rank, (800, 116))
        shown = round(session.score * min(1.0, (self.end_time - 0.6) / 0.9))
        surface.blit(fonts.get(76, serif=True).render(str(shown), True, COLOR_TEXT_MAIN), (798, 152))
        best = self.app.progress.daily_scores.get(self.daily, 0) if self.daily else self.app.progress.run_best
        line = "NEW RECORD!" if self.is_record and session.score else f"Best: {best}"
        color = COLOR_SUCCESS if self.is_record else COLOR_TEXT_MUTED
        surface.blit(fonts.get(20, bold=True).render(line, True, color), (802, 254))
        left = [x for x in session.leads.values() if x.country not in session.found]
        need = PROOF_NEEDED - session.proof
        if session.status != WON and 0 < need <= 45 and left:
            close = fonts.get(18).render(f"So close: only {need} proof missing.", True, COLOR_ACCENT_ORANGE)
            surface.blit(close, (802, 290))
        # The way around the world
        for i, cid in enumerate(session.route[:22]):
            draw_flag(surface, pygame.Rect(802 + (i % 11) * 34, 330 + (i // 11) * 28, 27, 18), self.app.db.countries[cid].flag)
        for button in self.end_buttons:
            button.draw(surface, fonts)
        if self.copied:
            surface.blit(fonts.get(15).render(self.copied, True, COLOR_TEXT_MUTED), (802, 646))


def today() -> str:
    """Date of the daily case."""
    return time.strftime("%Y-%m-%d")
