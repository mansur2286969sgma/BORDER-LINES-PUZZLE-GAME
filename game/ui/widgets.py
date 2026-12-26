"""Reusable modern flat UI widgets: Button, Panel, Slider, Tooltip, and DocumentCard."""

import math
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import pygame

from game.i18n import get_language
from game.ui import gfx, wear
from game.ui.theme import UIFont
from game.constants import (
    COLOR_ACCENT_BLUE,
    COLOR_ACCENT_GOLD,
    COLOR_BG_DARK,
    COLOR_BG_PANEL,
    COLOR_BORDER,
    COLOR_DANGER,
    COLOR_TEXT_INK,
    COLOR_TEXT_MAIN,
    DOC_HEADER_COLORS,
)
from game.core.models import CountrySpec, DocumentInstance, DocumentSpec, PortraitSpec
from game.ui.drawing import draw_flag, draw_guilloche, draw_official_seal, draw_portrait
from game.ui.theme import FontBank, fit_text, wrap_text


class Button:
    """Modern flat rounded button with smooth hover/press animation and optional subtitle badge."""

    def __init__(
        self,
        rect: pygame.Rect,
        text: str,
        on_click: Optional[Callable[[], None]] = None,
        bg_color: Tuple[int, int, int] = COLOR_ACCENT_BLUE,
        text_color: Tuple[int, int, int] = COLOR_TEXT_MAIN,
        subtitle: str = "",
        enabled: bool = True,
        tooltip: str = "",
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.text = text
        self.on_click = on_click
        self.bg_color = bg_color
        self.text_color = text_color
        self.subtitle = subtitle
        self.enabled = enabled
        self.tooltip = tooltip
        self.hovered: bool = False
        self.pressed: bool = False
        self.hover_anim: float = 0.0

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Process mouse hover and click events. Returns True if clicked."""
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.enabled and self.rect.collidepoint(event.pos):
                self.pressed = True
                return False
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            was_pressed = self.pressed
            self.pressed = False
            if was_pressed and self.enabled and self.rect.collidepoint(event.pos):
                if self.on_click:
                    self.on_click()
                return True
        return False

    def update(self, dt: float) -> None:
        """Animate hover brightness smoothly."""
        target = 1.0 if (self.hovered and self.enabled) else 0.0
        self.hover_anim += (target - self.hover_anim) * min(1.0, dt * 14.0)

    def draw(self, surface: gfx.Canvas, fonts: FontBank) -> None:
        """Render the button: soft shadow, gentle gradient, one highlight line, hover lift."""
        lift = -round(2 * self.hover_anim) if self.enabled else 0
        r = self.rect.move(0, 2 if (self.pressed and self.enabled) else lift)

        if self.enabled:
            # The hover animation is quantized so that only a few gradients are cached
            boost = round(self.hover_anim * 4) * 5
            top = tuple(min(255, c + 16 + boost) for c in self.bg_color)
            bottom = tuple(max(0, c - 8 + boost) for c in self.bg_color)
            gfx.shadow(surface, r, radius=9, blur=8, dy=4, alpha=95)
            gfx.gradient(surface, r, top, bottom, radius=9)
            light = tuple(min(255, c + 32 + boost) for c in self.bg_color)
            gfx.line(surface, light, (r.x + 9, r.y + 1), (r.right - 9, r.y + 1))
            if self.hover_anim > 0.5:
                gfx.rect(surface, COLOR_ACCENT_GOLD, r, width=1, border_radius=9)
        else:
            gfx.rect(surface, (37, 54, 78), r, border_radius=9)
            gfx.rect(surface, (52, 71, 98), r, width=1, border_radius=9)

        fg = self.text_color if self.enabled else (126, 142, 164)
        max_w = r.width - 16
        if self.subtitle:
            s_main = self._fit(fonts, self.text, 16, max_w, fg)
            sub_col = (255, 232, 184) if self.enabled else (104, 120, 144)
            if self.enabled and sum(self.text_color) < 300:
                sub_col = self.text_color
            s_sub = self._fit(fonts, self.subtitle, 13, max_w, sub_col, bold=False)
            gap = -3
            y = r.centery - (s_main.get_height() + s_sub.get_height() + gap) // 2
            surface.blit(s_main, (r.centerx - s_main.get_width() // 2, y))
            surface.blit(s_sub, (r.centerx - s_sub.get_width() // 2, y + s_main.get_height() + gap))
        else:
            s_main = self._fit(fonts, self.text, 17, max_w, fg)
            surface.blit(s_main, (r.centerx - s_main.get_width() // 2, r.centery - s_main.get_height() // 2))

    @staticmethod
    def _fit(
        fonts: FontBank,
        text: str,
        size: int,
        max_w: int,
        color: Tuple[int, int, int],
        bold: bool = True,
    ) -> gfx.Text:
        """Render text, shrinking the font (down to 11px) until it fits max_w."""
        surf = fonts.get(size, bold=bold).render(text, True, color)
        while surf.get_width() > max_w and size > 11:
            size -= 1
            surf = fonts.get(size, bold=bold).render(text, True, color)
        return surf


class Panel:
    """Rounded flat container panel with optional header bar."""

    def __init__(
        self,
        rect: pygame.Rect,
        title: str = "",
        bg_color: Tuple[int, int, int] = COLOR_BG_PANEL,
        border_color: Tuple[int, int, int] = COLOR_BORDER,
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.title = title
        self.bg_color = bg_color
        self.border_color = border_color

    def draw(self, surface: gfx.Canvas, fonts: FontBank) -> None:
        """Render the panel: soft shadow, gradient body, title with a thin gold rule."""
        top = tuple(min(255, c + 7) for c in self.bg_color)
        bottom = tuple(max(0, c - 5) for c in self.bg_color)
        gfx.shadow(surface, self.rect, radius=12, blur=16, dy=6)
        gfx.gradient(surface, self.rect, top, bottom, radius=12)
        gfx.rect(surface, self.border_color, self.rect, width=1, border_radius=12)
        if self.title:
            f_hdr = fonts.get(16, bold=True)
            t_surf = f_hdr.render(fit_text(self.title, f_hdr, self.rect.width - 30), True, COLOR_ACCENT_GOLD)
            surface.blit(t_surf, (self.rect.x + 15, self.rect.y + 19 - t_surf.get_height() // 2))
            y = self.rect.y + 36
            gfx.line(surface, COLOR_BORDER, (self.rect.x + 14, y), (self.rect.right - 14, y))
            wear.rough_line(surface, COLOR_ACCENT_GOLD, (self.rect.x + 14, y), (self.rect.x + 64, y), 2.2)


class Slider:
    """Horizontal numeric slider widget for audio volume or UI scale settings."""

    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        value: float,
        min_val: float = 0.0,
        max_val: float = 1.0,
        on_change: Optional[Callable[[float], None]] = None,
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.label = label
        self.value = value
        self.min_val = min_val
        self.max_val = max_val
        self.on_change = on_change
        self.dragging = False

    def _track_rect(self) -> pygame.Rect:
        return pygame.Rect(self.rect.x, self.rect.bottom - 16, self.rect.width, 10)

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Handle mouse drag on the slider track."""
        track = self._track_rect().inflate(10, 14)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if track.collidepoint(event.pos):
                self.dragging = True
                self._update_from_x(event.pos[0])
                return True
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self._update_from_x(event.pos[0])
            return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.dragging:
                self.dragging = False
                return True
        return False

    def _update_from_x(self, mouse_x: int) -> None:
        track = self._track_rect()
        ratio = max(0.0, min(1.0, (mouse_x - track.left) / max(1, track.width)))
        self.value = self.min_val + ratio * (self.max_val - self.min_val)
        if self.on_change:
            self.on_change(self.value)

    def draw(self, surface: gfx.Canvas, fonts: FontBank) -> None:
        """Render label, percentage, track, and thumb."""
        f_lbl = fonts.get(16, bold=True)
        pct = int(round(((self.value - self.min_val) / max(0.001, self.max_val - self.min_val)) * 100))
        lbl_surf = f_lbl.render(f"{self.label}: {pct}%", True, COLOR_TEXT_MAIN)
        surface.blit(lbl_surf, (self.rect.x, self.rect.y))

        track = self._track_rect()
        gfx.rect(surface, COLOR_BG_DARK, track, border_radius=5)
        ratio = (self.value - self.min_val) / max(0.001, self.max_val - self.min_val)
        fill_w = int(track.width * max(0.0, min(1.0, ratio)))
        if fill_w > 0:
            gfx.rect(
                surface,
                COLOR_ACCENT_BLUE,
                pygame.Rect(track.x, track.y, fill_w, track.height),
                border_radius=5,
            )
        gfx.rect(surface, COLOR_BORDER, track, width=1, border_radius=5)
        thumb_x = track.x + fill_w
        gfx.circle(surface, COLOR_ACCENT_GOLD, (thumb_x, track.centery), 9)
        gfx.circle(surface, COLOR_BG_DARK, (thumb_x, track.centery), 9, width=2)


class Tooltip:
    """Floating tooltip box that renders near the cursor when hovering interactive elements."""

    def draw(
        self,
        surface: gfx.Canvas,
        text: str,
        pos: Tuple[int, int],
        fonts: FontBank,
    ) -> None:
        """Render a multi-line tooltip near pos, clamped inside screen bounds."""
        if not text:
            return
        font = fonts.get(14)
        lines = wrap_text(text, font, 280)
        if not lines:
            return
        w = max(font.size(line)[0] for line in lines) + 20
        h = len(lines) * (font.get_linesize() + 2) + 14

        sw, sh = surface.get_size()
        x = min(sw - w - 10, max(10, pos[0] + 14))
        y = min(sh - h - 10, max(10, pos[1] + 14))
        box = pygame.Rect(x, y, w, h)

        gfx.shadow(surface, box, radius=7, blur=9, dy=3)
        gfx.rect(surface, COLOR_BG_DARK, box, border_radius=7)
        gfx.rect(surface, COLOR_ACCENT_GOLD, box, width=1, border_radius=7)

        cy = box.top + 7
        for line in lines:
            s = font.render(line, True, COLOR_TEXT_MAIN)
            surface.blit(s, (box.left + 10, cy))
            cy += font.get_linesize() + 2


class DocumentCard:
    """Procedural paper document card on the Consul or Traveler desk with clickable fields."""

    def __init__(
        self,
        rect: pygame.Rect,
        doc: DocumentInstance,
        doc_spec: DocumentSpec,
        countries: Dict[str, CountrySpec],
        portrait: Optional[PortraitSpec] = None,
        interactive_fields: bool = True,
        engine: Optional[Any] = None,
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.doc = doc
        self.doc_spec = doc_spec
        self.countries = countries
        self.portrait = portrait
        self.interactive_fields = interactive_fields
        self.engine = engine
        self.compact = self.rect.width < 200
        # Papers never lie perfectly straight
        self._seed = (doc.owner_name, doc.doc_type, doc.target_country, doc.expiry_day)
        rng = wear.seeded("tilt", *self._seed)
        self.angle = rng.uniform(0.5, 1.5) * rng.choice((-1, 1)) * (0.7 if self.compact else 1.0)
        self._sprite: Optional[pygame.Surface] = None
        self._sprite_key: tuple = ()
        self.field_rects: Dict[str, Tuple[pygame.Rect, str]] = {}

    def _country_name(self, cid: str) -> str:
        if not cid:
            return "All Zones"
        c = self.countries.get(cid)
        return c.name if c else cid.title()

    def get_hovered_field(self, pos: Tuple[int, int]) -> Optional[Tuple[str, str]]:
        """Return (field_name, tooltip_text) if pos is over a clickable document field."""
        # Turn the mouse position back by the tilt of the paper
        a = math.radians(self.angle)
        dx, dy = pos[0] - self.rect.centerx, pos[1] - self.rect.centery
        pos = (
            round(self.rect.centerx + dx * math.cos(a) - dy * math.sin(a)),
            round(self.rect.centery + dx * math.sin(a) + dy * math.cos(a)),
        )
        if not self.rect.collidepoint(pos):
            return None
        for fname, (frect, tip) in self.field_rects.items():
            if frect.collidepoint(pos):
                return fname, tip
        return None

    def draw(
        self,
        surface: gfx.Canvas,
        fonts: FontBank,
        flagged_fields: Optional[Set[Tuple[str, str]]] = None,
        current_day: int = 1,
    ) -> None:
        """Draw the card. The tilted paper is painted once and repainted only when it changes."""
        flags = flagged_fields or set()
        mine = tuple(sorted(f for f in flags if f[0] == self.doc.doc_type))
        key = (surface.scale, fonts.ui_scale, get_language(), mine, self.doc.expiry_day < current_day)
        if self._sprite is None or self._sprite_key != key:
            self._sprite, self._sprite_key = self._paint(surface, fonts, flags, current_day), key
        gfx.shadow(surface, self.rect, radius=8, blur=9, dy=4, alpha=120)
        center = (surface.px(self.rect.centerx), surface.px(self.rect.centery))
        surface.img.blit(self._sprite, self._sprite.get_rect(center=center))

    def _paint(
        self, surface: gfx.Canvas, fonts: FontBank, flags: Set[Tuple[str, str]], current_day: int
    ) -> pygame.Surface:
        """Paint the paper at double size, then tilt it and scale it down: the text stays sharp."""
        big = surface.sprites.setdefault(("paper-kit",), (FontBank(), {}))  # type: ignore[arg-type]
        big_fonts, big_sprites = big  # type: ignore[misc]
        big_fonts.set_scale(fonts.ui_scale)
        big_fonts.set_render_scale(surface.scale * 2)
        margin = 4
        sub = gfx.Canvas.__new__(gfx.Canvas)
        sub.scale, sub.sprites, sub.offset = surface.scale * 2, big_sprites, (0, 0)
        sub.img = pygame.Surface(
            (sub.px(self.rect.width + 2 * margin), sub.px(self.rect.height + 2 * margin)), pygame.SRCALPHA
        )
        place = self.rect.topleft
        self.rect.topleft = (margin, margin)
        self._paint_content(sub, big_fonts, flags, current_day)
        wear.dog_ear(sub, self.rect, wear.seeded("ear", *self._seed))
        self.rect.topleft = place
        dx, dy = place[0] - margin, place[1] - margin
        self.field_rects = {k: (r.move(dx, dy), tip) for k, (r, tip) in self.field_rects.items()}
        return pygame.transform.rotozoom(sub.img, self.angle, 0.5)

    def _paint_content(
        self, surface: gfx.Canvas, fonts: FontBank, flags: Set[Tuple[str, str]], current_day: int
    ) -> None:
        """Header ribbon, fields, stamp seal, signature, and discrepancy flags."""
        self.field_rects.clear()
        rng = wear.seeded("paper", *self._seed)

        # Paper base: every sheet has its own shade
        warm = rng.randint(-7, 3)
        gfx.gradient(surface, self.rect, (252 + min(0, warm), 249 + warm, 240 + 2 * warm), (242, 234 + warm, 216 + 2 * warm), radius=5)
        draw_guilloche(surface, pygame.Rect(self.rect.x, self.rect.y + 30, self.rect.width, self.rect.height - 32))
        wear.paper(surface, self.rect, rng)

        # Colored header bar
        hdr_color = DOC_HEADER_COLORS.get(self.doc.doc_type, (60, 80, 110))
        hdr_rect = pygame.Rect(self.rect.x, self.rect.y, self.rect.width, 30)
        gfx.rect(
            surface,
            hdr_color,
            hdr_rect,
            border_top_left_radius=5,
            border_top_right_radius=5,
        )

        f_lbl = fonts.get(12, bold=False)
        f_val = fonts.get(13, bold=True)
        f_mono = fonts.get(11, bold=True, mono=True)

        title = self.doc_spec.name
        issuer = self.doc_spec.issuer
        if self.engine is not None:
            title = self.engine.doc_name(self.doc.doc_type, self.doc.target_country)
            issuer = self.engine.doc_issuer(self.doc.doc_type, self.doc.target_country)
            if self.doc.doc_type == "passport" and self.doc.nationality in self.countries:
                title = f"{self.countries[self.doc.nationality].name} Passport"
        title_max = hdr_rect.width - (14 if self.compact else 50)
        size = 13 if self.compact else 14
        title_surf = fonts.get(size, bold=True).render(title.upper(), True, COLOR_TEXT_MAIN)
        while title_surf.get_width() > title_max and size > 9:
            size -= 1
            title_surf = fonts.get(size, bold=True).render(title.upper(), True, COLOR_TEXT_MAIN)
        if title_surf.get_width() > title_max:
            f_title = fonts.get(size, bold=True)
            title_surf = f_title.render(fit_text(title.upper(), f_title, title_max), True, COLOR_TEXT_MAIN)
        surface.blit(title_surf, (hdr_rect.x + 8, hdr_rect.centery - title_surf.get_height() // 2))
        if self.compact:
            f_lbl = fonts.get(11, bold=False)
            f_val = fonts.get(12, bold=True)

        # Optional small flag in header
        flag_cid = self.doc.target_country or self.doc.nationality
        if flag_cid in self.countries and not self.compact:
            f_rect = pygame.Rect(hdr_rect.right - 34, hdr_rect.y + 6, 26, 17)
            draw_flag(surface, f_rect, self.countries[flag_cid].flag)

        content_x = self.rect.x + 10
        content_y = hdr_rect.bottom + 8

        # If passport and portrait is provided, draw miniature photo on left
        if self.doc.doc_type == "passport" and self.portrait is not None:
            p_rect = pygame.Rect(content_x, content_y, 52, 64)
            draw_portrait(surface, p_rect, self.portrait)
            content_x += 60

        # Build fields list: (field_key, display_label, display_value, tooltip)
        rows: List[Tuple[str, str, str, str]] = [
            (
                "owner_name",
                "Holder:",
                self.doc.owner_name,
                "Click to flag if the document holder's name does not match the applicant.",
            ),
        ]

        if self.doc_spec.target_country_specific:
            target_txt = self._country_name(self.doc.target_country)
            tc = self.countries.get(self.doc.target_country)
            if self.doc.doc_type == "visa" and tc is not None and tc.zone == "schengen":
                target_txt = f"Schengen ({tc.short_code})" if self.compact else f"Schengen Area (by {tc.name})"
            rows.append(
                (
                    "target_country",
                    "Valid For:",
                    target_txt,
                    "Click to flag if this document was issued for the wrong destination/transit country.",
                )
            )
        else:
            rows.append(
                (
                    "nationality",
                    "Origin:",
                    self._country_name(self.doc.nationality),
                    "Issuing nationality of the document holder.",
                )
            )

        rows.append(
            (
                "expiry_day",
                "Expires:",
                f"Day {self.doc.expiry_day}" if (self.compact or self.doc.issue_day < 1) else f"Day {self.doc.expiry_day} (Issued D{self.doc.issue_day})",
                "Click to flag if expired or if passport validity buffer is too short.",
            )
        )

        if self.doc.doc_type == "bank_statement":
            bal = self.doc.extra_data.get("balance", 0)
            rows.append(
                (
                    "balance",
                    "Balance:",
                    f"${bal:,}",
                    "Click to flag if bank balance is below the destination country's minimum.",
                )
            )
        if self.doc.doc_type == "travel_insurance":
            cov = int(self.doc.extra_data.get("coverage", 0))
            rows.append(
                (
                    "coverage",
                    "Coverage:",
                    f"EUR {cov:,}",
                    "Click to flag if medical coverage is below the required minimum (Schengen: EUR 30,000).",
                )
            )
        if self.compact:
            rows = [r for r in rows if r[0] != "owner_name"]
        label_w = 62
        if self.compact:
            # Narrow cards: just enough room for the longest label
            label_w = max(48, 8 + max(f_lbl.size(row[1])[0] for row in rows))
        row_step = 21 if self.compact else 19 if (len(rows) >= 4 and self.rect.height < 170) else 24

        row_w = self.rect.right - content_x - 8
        for f_key, lbl, val, tip in rows:
            r_rect = pygame.Rect(content_x, content_y, row_w, 20 if row_step < 24 else 22)
            self.field_rects[f_key] = (r_rect, tip)

            is_flagged = (self.doc.doc_type, f_key) in flags
            if is_flagged:
                gfx.rect(surface, (254, 215, 215), r_rect, border_radius=4)
                gfx.rect(surface, COLOR_DANGER, r_rect, width=1, border_radius=4)

            lbl_s = f_lbl.render(lbl, True, (100, 110, 125))
            surface.blit(lbl_s, (r_rect.x + 2, r_rect.y + 3))

            val_color = COLOR_DANGER if is_flagged else COLOR_TEXT_INK
            if f_key == "expiry_day" and self.doc.expiry_day < current_day and not self.interactive_fields:
                val_color = COLOR_DANGER
            val_s = f_val.render(fit_text(val, f_val, r_rect.width - label_w), True, val_color)
            surface.blit(val_s, (r_rect.x + label_w, r_rect.y + 2))
            content_y += row_step

        # Stamp / Seal box in bottom-right corner
        stamp_rect = pygame.Rect(self.rect.right - 92, self.rect.bottom - 44, 84, 38)
        if self.compact:
            stamp_rect = pygame.Rect(self.rect.right - 50, self.rect.bottom - 40, 44, 34)
        if not self.doc_spec.requires_stamp:
            badge = f_mono.render("ONLINE", True, (60, 110, 170))
            b_rect = badge.get_rect(center=stamp_rect.center)
            gfx.rect(surface, (220, 232, 246), b_rect.inflate(10, 8), border_radius=4)
            gfx.rect(surface, (60, 110, 170), b_rect.inflate(10, 8), width=1, border_radius=4)
            surface.blit(badge, b_rect)
            self._draw_signature(surface, f_lbl, issuer)
            gfx.rect(surface, (196, 184, 160), self.rect, width=1, border_radius=5)
            return
        self.field_rects["stamped"] = (
            stamp_rect,
            "Official authentication stamp. Click to flag if the stamp is missing!",
        )
        stamp_flagged = (self.doc.doc_type, "stamped") in flags
        if stamp_flagged:
            gfx.rect(surface, (254, 215, 215), stamp_rect, border_radius=5)
            gfx.rect(surface, COLOR_DANGER, stamp_rect, width=2, border_radius=5)

        if self.doc.stamped:
            draw_official_seal(
                surface,
                stamp_rect.center,
                17,
                self.doc_spec.short_name,
                hdr_color,
                f_mono,
                wear.seeded("stamp", *self._seed),
            )
        else:
            gfx.rect(surface, (196, 160, 150), stamp_rect, width=1, border_radius=4)
            no_s = f_mono.render("NO STAMP", True, (165, 95, 95))
            surface.blit(no_s, (stamp_rect.centerx - no_s.get_width() // 2, stamp_rect.centery - no_s.get_height() // 2))

        self._draw_signature(surface, f_lbl, issuer)
        gfx.rect(surface, (196, 184, 160), self.rect, width=1, border_radius=5)

    def _draw_signature(self, surface: gfx.Canvas, font: UIFont, issuer: str) -> None:
        """Signature line with the issuing authority on the bottom-left."""
        if self.compact:
            return
        sig_y = self.rect.bottom - 19
        gfx.line(surface, (170, 165, 155), (self.rect.x + 12, sig_y), (self.rect.right - 102, sig_y), 1)
        max_w = self.rect.width - 116
        sig_txt = font.render(fit_text(issuer, font, max_w), True, (120, 125, 135))
        surface.blit(sig_txt, (self.rect.x + 17, sig_y + 1))
        rng = wear.seeded("signature", issuer, self.doc.doc_type)
        wear.signature(surface, pygame.Rect(self.rect.x + 18, sig_y - 16, rng.randint(52, 80), 18), rng)
