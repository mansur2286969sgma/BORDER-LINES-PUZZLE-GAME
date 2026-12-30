"""How to Play screen with illustrated procedural explanations of both campaigns."""

from typing import Sequence, TYPE_CHECKING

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
from game.ui.drawing import draw_backdrop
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
        """Render the three guide columns."""
        draw_backdrop(surface)
        self.back_button.draw(surface, self.app.fonts)

        f_hdr = self.app.fonts.get(28, serif=True)
        f_sec = self.app.fonts.get(18, bold=True)
        f_body = self.app.fonts.get(14)
        f_point = self.app.fonts.get(16)
        f_mono = self.app.fonts.get(12, bold=True, mono=True)

        title_s = f_hdr.render("HOW TO PLAY", True, COLOR_ACCENT_GOLD)
        surface.blit(title_s, (SCREEN_WIDTH // 2 - title_s.get_width() // 2, 30))

        def points(texts: Sequence[str], x: int, y: int, gap: int) -> int:
            for text in texts:
                y = draw_text_wrapped(
                    surface, text, f_point, COLOR_TEXT_MAIN, pygame.Rect(x, y, 348, 95), line_spacing=4
                ) + gap
            return y

        # Column 1: On the Run
        Panel(pygame.Rect(36, 95, 385, 585), title="1. ON THE RUN").draw(surface, self.app.fonts)
        points(
            (
                "• GOAL: bring 100 proof home before day 60.",
                "• VOSS: the big number shows when she is here. Leave in time!",
                "• BORDER: officers ask about your trip or your fake name.",
                "• TRACES: open work and real visas call Voss. You can use that to trick her.",
                "• FIRE: Viktor burns two pieces of evidence. Look at the red tags.",
                "• CAUGHT? Run, pay the driver or show her 60 proof.",
                "• COURT: remember where you found what.",
            ),
            54, 148, 14,
        )

        # Column 2: the two classic campaigns
        Panel(pygame.Rect(446, 95, 385, 585), title="2. TRAVELER AND BORDER OFFICER").draw(surface, self.app.fonts)
        surface.blit(f_sec.render("TRAVELER", True, COLOR_TEXT_TEAL), (464, 142))
        y = points(
            (
                "• Collect the papers and fly out before the deadline.",
                "• Click a country to see what you need to enter.",
                "• The faster and cheaper, the more stars.",
            ),
            464, 170, 9,
        )
        surface.blit(f_sec.render("BORDER OFFICER", True, COLOR_TEXT_TEAL), (464, y + 12))
        points(
            (
                "• CHECK the papers against the rulebook [Tab].",
                "• MISTAKES: click a wrong field to mark it. You get a bonus for that!",
                "• DENY: a document is wrong.",
                "• REQUEST: a document is missing.",
                "• 3 wrong decisions and the shift is over.",
            ),
            464, y + 40, 9,
        )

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
