"""On the Run screen: map, what can be done here, how to reach the next country, evidence."""

from typing import Dict, List, Optional, Tuple, TYPE_CHECKING

import pygame

from game.campaigns.fugitive import (
    ARRESTED,
    HEARING_DAY,
    PLAYING,
    PROOF_NEEDED,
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
    SCREEN_WIDTH,
)
from game.core.models import ENTRY_TO_DOC, ENTRY_VISA_FREE
from game.ui import gfx
from game.ui.drawing import draw_backdrop, draw_flag, draw_world_map
from game.ui.effects import ParticleSystem
from game.ui.screens import BaseScreen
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
}
OPTION_TIPS = {
    "work": "Good money, but your name is on the papers.",
    "quiet": "Less money, almost no trace.",
    "hide": "Pay for a quiet room. The police lose interest.",
    "visa": "Safe at the border, but the application leaves a trace.",
    "shady": "Fast and no trace. Officers often notice it.",
}


def heat_color(heat: float) -> Tuple[int, int, int]:
    """Green, orange, red."""
    return COLOR_SUCCESS if heat < 35 else COLOR_ACCENT_ORANGE if heat < 70 else COLOR_DANGER


class FugitiveScreen(BaseScreen):
    """Interactive screen for one On the Run game."""

    def __init__(self, app: "Game") -> None:
        super().__init__(app)
        self.session: Optional[FugitiveSession] = None
        self.target: str = ""
        self.show_intro: bool = True
        self.option_buttons: List[Button] = []
        self.node_rects: Dict[str, pygame.Rect] = {}
        self.particles = ParticleSystem()
        self.tooltip = Tooltip()
        self.top_buttons = [
            Button(pygame.Rect(1034, 11, 112, 36), "New run [R]", self._on_new_run, COLOR_BG_PANEL_ALT),
            Button(pygame.Rect(1156, 11, 104, 36), "Menu [Esc]", self._on_menu, COLOR_BG_PANEL_ALT),
        ]
        cx = SCREEN_WIDTH // 2
        self.start_button = Button(
            pygame.Rect(cx - 120, 462, 240, 48), "START THE RUN", self._on_start, COLOR_SUCCESS_DARK
        )
        self.end_buttons = [
            Button(pygame.Rect(cx - 250, 462, 240, 48), "NEW RUN", self._on_new_run, COLOR_SUCCESS_DARK),
            Button(pygame.Rect(cx + 10, 462, 240, 48), "BACK TO MENU", self._on_menu, COLOR_BG_PANEL_ALT),
        ]

    def new_run(self) -> None:
        """Start again with new random leads."""
        self.session = FugitiveSession(self.app.engine, self.app.data_dir)
        self.target = next(iter(self.session.leads))
        self.show_intro = True
        self.particles.clear()
        self._rebuild()

    # --------------------------------------------------------------- buttons

    def _rebuild(self) -> None:
        self.option_buttons = []
        if self.session is None:
            return
        for idx, option in enumerate(self.session.local_options()):
            self._add_button(option, 112 + idx * 48, "")
        for idx, option in enumerate(self.session.travel_options(self.target)):
            self._add_button(option, 342 + idx * 48, self.target)

    def _add_button(self, option: Option, y: int, target: str) -> None:
        session = self.session
        assert session is not None
        parts = [f"+{option.days}d", f"+${option.money}" if option.money >= 0 else f"-${-option.money}"]
        if option.heat:
            parts.append(f"wanted +{option.heat}" if option.heat > 0 else f"wanted {option.heat}")
        tip = OPTION_TIPS.get(option.id, "")
        if option.id == "go":
            if session.crosses_border(target):
                parts.append(f"border risk {session.border_risk(target)}%")
                tip = "If you are stopped, you lose days and become more wanted."
            else:
                tip = "No passport control inside the Schengen area."
        elif option.id == "evidence":
            tip = session.leads[session.location].text
        if option.note:
            tip = f"{option.note}\n{tip}"
        self.option_buttons.append(
            Button(
                pygame.Rect(815, y, 430, 43),
                option.label,
                on_click=lambda oid=option.id, t=target: self._on_option(oid, t),
                bg_color=OPTION_COLORS[option.id],
                subtitle="  •  ".join(parts),
                enabled=option.enabled,
                tooltip=tip,
            )
        )

    def _on_option(self, option_id: str, target: str) -> None:
        session = self.session
        if session is None:
            return
        ok = session.act(option_id, target)
        if session.status == WON:
            self.app.audio.play("success")
            self.particles.spawn_confetti(SCREEN_WIDTH // 2, 180, count=60)
        elif session.status != PLAYING or not ok:
            self.app.audio.play("error")
        else:
            sounds = {"work": "coin", "quiet": "coin", "hide": "page"}
            self.app.audio.play(sounds.get(option_id, "stamp"))
        self._rebuild()

    def _on_start(self) -> None:
        self.app.audio.play("click")
        self.show_intro = False

    def _on_new_run(self) -> None:
        self.app.audio.play("page")
        self.new_run()

    def _on_menu(self) -> None:
        self.app.audio.play("click")
        self.app.change_screen("menu")

    def _active_buttons(self) -> List[Button]:
        if self.show_intro:
            return [self.start_button]
        if self.session is not None and self.session.status != PLAYING:
            return self.end_buttons
        return self.top_buttons + self.option_buttons

    # ---------------------------------------------------------------- events

    def handle_event(self, event: pygame.event.Event) -> None:
        """Keyboard shortcuts, buttons and country selection."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._on_menu()
            elif event.key == pygame.K_r:
                self._on_new_run()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE) and self.show_intro:
                self._on_start()
            return
        modal = self._active_buttons()
        for button in modal:
            if button.handle_event(event):
                return  # the list of buttons may have changed
        if self.show_intro or self.session is None or self.session.status != PLAYING:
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
        self.particles.update(dt)
        for button in self._active_buttons():
            button.update(dt)

    # --------------------------------------------------------------- drawing

    def draw(self, surface: gfx.Canvas) -> None:
        """Render the whole screen."""
        draw_backdrop(surface)
        session = self.session
        if session is None:
            return
        fonts = self.app.fonts
        self._draw_top_bar(surface, session)
        self._draw_map(surface, session)

        Panel(pygame.Rect(800, 68, 460, 422)).draw(surface, fonts)
        f_head = fonts.get(16, bold=True)
        here = self.app.engine.country_name(session.location)
        surface.blit(f_head.render(f"HERE: {here}", True, COLOR_ACCENT_GOLD), (816, 80))
        gfx.line(surface, COLOR_BORDER, (814, 306), (1246, 306))
        if self.target == session.location:
            hint = fonts.get(15).render("Click another country on the map.", True, COLOR_TEXT_MUTED)
            surface.blit(hint, (816, 314))
        else:
            name = self.app.engine.country_name(self.target)
            surface.blit(f_head.render(f"NEXT: {name}", True, COLOR_ACCENT_GOLD), (816, 313))

        tip = ""
        for button in self.top_buttons + self.option_buttons:
            button.draw(surface, fonts)
            if button.hovered and button.tooltip:
                tip = button.tooltip
        self._draw_evidence(surface, session)

        if self.show_intro:
            self._draw_intro(surface)
        elif session.status != PLAYING:
            self._draw_ending(surface, session)
        elif tip:
            self.tooltip.draw(surface, tip, self.app.mouse_pos(), fonts)
        self.particles.draw(surface, fonts.get(18, bold=True))

    def _draw_top_bar(self, surface: gfx.Canvas, session: FugitiveSession) -> None:
        fonts = self.app.fonts
        gfx.rect(surface, COLOR_BG_DARK, pygame.Rect(0, 0, SCREEN_WIDTH, 58))
        gfx.line(surface, COLOR_BORDER, (0, 58), (SCREEN_WIDTH, 58), 2)
        surface.blit(fonts.get(20, bold=True).render("ON THE RUN", True, COLOR_ACCENT_GOLD), (24, 16))
        left = HEARING_DAY - session.day
        self._stat(
            surface, 172, 214, f"DAY {session.day} / Hearing D{HEARING_DAY}", COLOR_DANGER if left < 12 else COLOR_TEXT_MAIN
        )
        self._stat(
            surface, 396, 170, f"MONEY: ${session.money}", COLOR_SUCCESS if session.money >= 50 else COLOR_ACCENT_ORANGE
        )
        heat = round(session.heat)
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
        Panel(pygame.Rect(20, 68, 770, 422), title="WORLD MAP (click a country to plan the next move)").draw(
            surface, fonts
        )
        labels = {}
        for cid in self.app.db.countries:
            entry = session.entry_type(cid)
            text = "VISA-FREE" if entry == ENTRY_VISA_FREE else "VISA"
            if entry in ENTRY_TO_DOC and entry != "visa_required":
                text = engine.doc_name(ENTRY_TO_DOC[entry], cid)
            labels[cid] = (text, ENTRY_COLORS.get(entry, COLOR_TEXT_MUTED))
        self.node_rects = draw_world_map(
            surface=surface,
            rect=pygame.Rect(32, 110, 746, 256),
            countries=self.app.db.countries,
            origin_id=session.home,
            destination_id=self.target,
            transit_ids=[],
            font_small=fonts.get(11),
            font_bold=fonts.get(13, bold=True),
            selected_country_id=self.target,
            entry_labels=labels,
            location_id=session.location,
        )
        # Gold dot: evidence is still waiting in this country
        for cid in session.leads:
            if cid not in session.found:
                rect = self.node_rects[cid]
                gfx.circle(surface, COLOR_BG_DARK, (rect.right - 4, rect.y + 3), 8)
                gfx.circle(surface, COLOR_ACCENT_GOLD, (rect.right - 4, rect.y + 3), 6)

        info = pygame.Rect(32, 372, 746, 110)
        gfx.rect(surface, COLOR_BG_DARK, info, border_radius=8)
        gfx.rect(surface, COLOR_BORDER, info, width=1, border_radius=8)
        f_bold, f_small = fonts.get(14, bold=True), fonts.get(13)
        lead = session.leads.get(self.target)
        evidence = "No evidence here."
        if lead is not None and self.target not in session.found:
            evidence = f"Evidence here: {lead.name}  •  strength {lead.proof}"
        quiet = session.days_before_attention()
        if session.location == session.home:
            stay = "You are at home: wanted grows every day."
        elif quiet:
            stay = f"Quiet days left here: {quiet}"
        else:
            stay = "People here ask questions: wanted grows every day."
        rows = [
            (engine.country_name(self.target).upper(), f_bold, COLOR_ACCENT_GOLD),
            (f"{self._entry_text(session)}  •  {evidence}", f_small, COLOR_TEXT_MAIN),
            (stay, f_small, COLOR_TEXT_MUTED if quiet else COLOR_ACCENT_ORANGE),
            (session.log[-1], f_bold, COLOR_TEXT_BLUE),
        ]
        for idx, (text, font, color) in enumerate(rows):
            surface.blit(font.render(fit_text(text, font, info.width - 24), True, color), (info.x + 12, info.y + 8 + idx * 24))

    def _entry_text(self, session: FugitiveSession) -> str:
        if self.target == session.location:
            return "You are here."
        if self.target == session.home:
            return "Entry: this is your home."
        if not session.crosses_border(self.target):
            return "Entry: no control, same zone."
        if session.entry_type(self.target) == ENTRY_VISA_FREE:
            return "Entry: visa-free."
        permit = session.permit_for(self.target)
        if permit is None:
            return "Entry: you need a permit."
        kind = "shady visa," if permit.shady else "permit is ready"
        return f"Entry: {kind} until day {permit.expiry_day}."

    def _draw_evidence(self, surface: gfx.Canvas, session: FugitiveSession) -> None:
        fonts = self.app.fonts
        Panel(pygame.Rect(20, 498, SCREEN_WIDTH - 40, 206), title="EVIDENCE").draw(surface, fonts)
        goal = fonts.get(14).render(
            f"Bring {PROOF_NEEDED} proof home to Kazakhstan before day {HEARING_DAY}. You do not need every piece.",
            True,
            COLOR_TEXT_MUTED,
        )
        surface.blit(goal, (1245 - goal.get_width(), 508))
        f_name, f_text = fonts.get(16, bold=True), fonts.get(14)
        for idx, lead in enumerate(session.leads.values()):
            found = lead.country in session.found
            card = pygame.Rect(32 + idx * 245, 545, 236, 148)
            gfx.rect(surface, COLOR_BG_DARK, card, border_radius=8)
            gfx.rect(surface, COLOR_ACCENT_GOLD if found else COLOR_BORDER, card, width=1, border_radius=8)
            country = self.app.db.countries[lead.country]
            draw_flag(surface, pygame.Rect(card.x + 12, card.y + 12, 27, 18), country.flag)
            f_country = fonts.get(13)
            surface.blit(f_country.render(country.name, True, COLOR_TEXT_MUTED), (card.x + 47, card.y + 12))
            name = f_name.render(fit_text(lead.name, f_name, 212), True, COLOR_ACCENT_GOLD if found else COLOR_TEXT_MAIN)
            surface.blit(name, (card.x + 12, card.y + 38))
            draw_text_wrapped(
                surface, lead.text, f_text, COLOR_TEXT_MUTED, pygame.Rect(card.x + 12, card.y + 62, 212, 54)
            )
            status = "FOUND" if found else f"+{lead.days}d  •  -${lead.cost}"
            surface.blit(
                f_text.render(status, True, COLOR_SUCCESS if found else COLOR_TEXT_MAIN), (card.x + 12, card.y + 121)
            )
            strength = f_text.render(f"strength {lead.proof}", True, COLOR_ACCENT_GOLD)
            surface.blit(strength, (card.right - 12 - strength.get_width(), card.y + 121))

    def _draw_intro(self, surface: gfx.Canvas) -> None:
        surface.dim()
        box = pygame.Rect(SCREEN_WIDTH // 2 - 330, 200, 660, 335)
        Panel(box, title="THE CASE AGAINST YOU").draw(surface, self.app.fonts)
        texts = (
            (
                "Your partner Viktor cheated the clients, took the money and left your signature on every paper. "
                "Now the police want you.",
                COLOR_TEXT_MAIN,
                76,
            ),
            ("Travel, find evidence and bring it home before the hearing.", COLOR_ACCENT_GOLD, 58),
            ("Everything official leaves a trace. At 100% wanted you are arrested.", COLOR_TEXT_MAIN, 58),
        )
        y = box.y + 54
        for text, color, height in texts:
            draw_text_wrapped(
                surface, text, self.app.fonts.get(17), color, pygame.Rect(box.x + 28, y, box.width - 56, height)
            )
            y += height
        self.start_button.draw(surface, self.app.fonts)

    def _draw_ending(self, surface: gfx.Canvas, session: FugitiveSession) -> None:
        surface.dim()
        box = pygame.Rect(SCREEN_WIDTH // 2 - 330, 200, 660, 335)
        Panel(box).draw(surface, self.app.fonts)
        title, text, color = {
            WON: (
                "YOUR NAME IS CLEAR",
                "The judge reads the papers twice. Then he asks where Viktor is.",
                COLOR_SUCCESS,
            ),
            ARRESTED: ("ARRESTED", "Two people in plain clothes. They already know your name.", COLOR_DANGER),
        }.get(
            session.status,
            ("TOO LATE", "The hearing was held without you. Viktor sent flowers.", COLOR_ACCENT_ORANGE),
        )
        title_s = self.app.fonts.get(34, serif=True).render(title, True, color)
        surface.blit(title_s, (box.centerx - title_s.get_width() // 2, box.y + 36))
        draw_text_wrapped(
            surface, text, self.app.fonts.get(18), COLOR_TEXT_MAIN, pygame.Rect(box.x + 60, box.y + 106, 540, 60)
        )
        stats = f"Days: {session.day}  •  Proof: {session.proof}  •  Wanted: {round(session.heat)}%"
        stats_s = self.app.fonts.get(17, bold=True).render(stats, True, COLOR_ACCENT_GOLD)
        surface.blit(stats_s, (box.centerx - stats_s.get_width() // 2, box.y + 192))
        for button in self.end_buttons:
            button.draw(surface, self.app.fonts)
