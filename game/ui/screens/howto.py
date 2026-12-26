"""How to Play screen with illustrated procedural explanations of both campaigns."""

from typing import TYPE_CHECKING

import pygame

from game.ui import gfx
from game.constants import (
    COLOR_ACCENT_GOLD,
    COLOR_BG_DARK,
    COLOR_BG_PANEL,
    COLOR_BORDER,
    COLOR_TEXT_MAIN,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_TEAL,
    SCREEN_WIDTH,
)
from game.core.models import DocumentInstance, PortraitSpec
from game.ui.drawing import draw_backdrop, draw_star
from game.systems.web import IS_WEB
from game.ui.screens import BaseScreen
from game.ui.theme import draw_text_wrapped
from game.ui.widgets import Button, DocumentCard, Panel

if TYPE_CHECKING:
    from game.app import Game


class HowToPlayScreen(BaseScreen):
    """Illustrated handbook screen explaining Traveler planning, Consul inspection, and the Rules Engine."""

    def __init__(self, app: "Game") -> None:
        super().__init__(app)
        self.back_button = Button(
            pygame.Rect(40, 26, 150, 42),
            "← Main Menu",
            on_click=self._on_back,
            bg_color=COLOR_BG_PANEL,
        )
        self.sample_card: DocumentCard = self._make_sample_card()

    def _make_sample_card(self) -> DocumentCard:
        sample_doc = DocumentInstance(
            doc_type="passport",
            owner_name="Aigerim Nurlanova",
            nationality="kazakhstan",
            target_country="",
            issue_day=-400,
            expiry_day=1500,
            stamped=True,
        )
        sample_portrait = PortraitSpec(
            skin_color=(242, 211, 188),
            hair_color=(112, 74, 46),
            shirt_color=(59, 105, 152),
            hair_style=2,
            has_glasses=True,
            has_mustache=False,
            eye_style=0,
        )
        return DocumentCard(
            rect=pygame.Rect(885, 155, 290, 175),
            doc=sample_doc,
            doc_spec=self.app.db.documents["passport"],
            countries=self.app.db.countries,
            portrait=sample_portrait,
            interactive_fields=False,
            engine=self.app.engine,
        )

    def _on_back(self) -> None:
        self.app.audio.play("click")
        self.app.change_screen("menu")

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle mouse click on Back button or Esc key."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._on_back()
            return
        self.back_button.handle_event(event)

    def update(self, dt: float) -> None:
        """Update button hover state."""
        self.back_button.update(dt)

    def draw(self, surface: gfx.Canvas) -> None:
        """Render the 3 illustrated guide columns."""
        draw_backdrop(surface)
        self.back_button.draw(surface, self.app.fonts)

        f_hdr = self.app.fonts.get(28, serif=True)
        f_sec = self.app.fonts.get(18, bold=True)
        f_body = self.app.fonts.get(14)
        f_point = self.app.fonts.get(16)
        f_mono = self.app.fonts.get(12, bold=True, mono=True)

        title_s = f_hdr.render("HOW TO PLAY", True, COLOR_ACCENT_GOLD)
        surface.blit(title_s, (SCREEN_WIDTH // 2 - title_s.get_width() // 2, 30))

        # Column 1: Traveler Campaign
        col1 = Panel(pygame.Rect(36, 95, 385, 585), title="1. TRAVELER (PLANNING)")
        col1.draw(surface, self.app.fonts)

        t_points = [
            "• GOAL: collect the papers and fly out before the deadline.",
            "• MAP: click a country to see what you need to enter.",
            "• PASSPORT: it must stay valid for months after arrival. If not, renew it first.",
            "• VISA: form, then interview or fingerprints, then the visa itself.",
            "• STARS: the faster and cheaper, the better.",
        ]
        y = 148
        for pt in t_points:
            y = draw_text_wrapped(
                surface,
                pt,
                f_point,
                COLOR_TEXT_MAIN,
                pygame.Rect(54, y, 348, 95),
                line_spacing=4,
            )
            y += 16

        for i in range(3):
            draw_star(surface, (165 + i * 48, 632), 16, True)

        # Column 2: Consul Campaign
        col2 = Panel(pygame.Rect(446, 95, 385, 585), title="2. BORDER OFFICER (INSPECTION)")
        col2.draw(surface, self.app.fonts)

        c_points = [
            "• OPENS after 3 Traveler levels.",
            "• CHECK the papers against the rulebook [Tab].",
            "• MISTAKES: click a wrong field to mark it. You get a bonus for that!",
            "• APPROVE: everything is there and correct.",
            "• DENY: a document is wrong.",
            "• REQUEST: a document is missing.",
            "• 3 wrong decisions and the shift is over.",
        ]
        y = 148
        for pt in c_points:
            y = draw_text_wrapped(
                surface,
                pt,
                f_point,
                COLOR_TEXT_MAIN,
                pygame.Rect(464, y, 348, 170),
                line_spacing=4,
            )
            y += 16

        # Column 3: Anatomy of a Document & Shortcuts
        col3 = Panel(pygame.Rect(856, 95, 388, 585), title="3. DOCUMENT ANATOMY & CONTROLS")
        col3.draw(surface, self.app.fonts)

        self.sample_card.draw(surface, self.app.fonts, current_day=10)

        anat_text = (
            "• The name matches the person.\n"
            "• The passport is valid long enough.\n"
            "• The round stamp is there."
        )
        draw_text_wrapped(
            surface,
            anat_text,
            f_body,
            COLOR_TEXT_MUTED,
            pygame.Rect(876, 350, 348, 90),
            line_spacing=4,
        )

        # Keyboard shortcuts box
        kb_box = pygame.Rect(874, 445, 352, 215)
        gfx.rect(surface, COLOR_BG_DARK, kb_box, border_radius=8)
        gfx.rect(surface, COLOR_BORDER, kb_box, width=1, border_radius=8)

        kb_hdr = f_sec.render("KEYBOARD SHORTCUTS", True, COLOR_TEXT_TEAL)
        surface.blit(kb_hdr, (kb_box.x + 16, kb_box.y + 12))

        shortcuts = [
            ("Left Click", "Interact / Flag Discrepancy"),
            ("Esc", "Pause Menu / Back"),
            ("R", "Instant Restart Level / Shift"),
            ("H", "Reveal Hint (Traveler Mode)"),
            ("Tab", "Toggle Rulebook"),
            ("M", "Mute / Unmute Audio"),
            ("L", "Language: English / Russian"),
            ("F11", "Toggle Fullscreen"),
        ]
        if IS_WEB:
            shortcuts.pop()  # the page has its own fullscreen button
        sy = kb_box.y + 44
        for key_str, desc_str in shortcuts:
            ks = f_mono.render(f"[{key_str}]", True, COLOR_ACCENT_GOLD)
            ds = f_body.render(desc_str, True, COLOR_TEXT_MAIN)
            surface.blit(ks, (kb_box.x + 16, sy))
            surface.blit(ds, (kb_box.x + 122, sy - 1))
            sy += 20
