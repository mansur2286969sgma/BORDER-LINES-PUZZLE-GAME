"""Typography: bundled fonts, live translation, text fitting and wrapping."""

import os
from typing import Dict, List, Tuple

import pygame

from game.i18n import tr
from game.ui.gfx import Canvas, Text

FONT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "fonts"
)
# PT is a type family made for Russian and other languages of the region (SIL Open Font License)
FONT_FILES: Dict[str, str] = {
    "regular": "PT_Sans-Web-Regular.ttf",
    "bold": "PT_Sans-Web-Bold.ttf",
    "serif": "PT_Serif-Web-Bold.ttf",
    "mono": "PTM55FT.ttf",
}
# PT Sans letters are a little smaller than those of system fonts at the same size
SIZE_FACTOR = 1.1


# PT has no arrows, stars or check marks: use the closest signs it does have
_GLYPHS = str.maketrans({"→": "»", "←": "«", "✓": "+", "✗": "–"})


class UIFont:
    """Font measured in virtual pixels and rendered at the real window resolution."""

    def __init__(self, font: pygame.font.Font, scale: float) -> None:
        self._font = font
        self._scale = scale

    def render(self, text: str, antialias: bool, color: Tuple[int, int, int]) -> Text:
        return Text(self._font.render(tr(text).translate(_GLYPHS), True, color), self._scale)

    def size(self, text: str) -> Tuple[int, int]:
        w, h = self._font.size(tr(text).translate(_GLYPHS))
        return int(w / self._scale), int(h / self._scale)

    def get_linesize(self) -> int:
        return round(self._font.get_linesize() / self._scale)

    def get_height(self) -> int:
        return round(self._font.get_height() / self._scale)


class FontBank:
    """Caches fonts for the current window resolution and UI scale."""

    def __init__(self) -> None:
        self._cache: Dict[Tuple[int, str], UIFont] = {}
        self.ui_scale: float = 1.0
        self.render_scale: float = 1.0

    def get(self, size: int, bold: bool = False, mono: bool = False, serif: bool = False) -> UIFont:
        """Return a cached font of a virtual size."""
        face = "serif" if serif else "mono" if mono else "bold" if bold else "regular"
        key = (size, face)
        if key not in self._cache:
            px = max(8, round(size * SIZE_FACTOR * self.ui_scale * self.render_scale))
            try:
                font = pygame.font.Font(os.path.join(FONT_DIR, FONT_FILES[face]), px)
            except (OSError, pygame.error):
                font = pygame.font.SysFont("segoeui,verdana,arial,dejavusans", px, bold=bold)
            self._cache[key] = UIFont(font, self.render_scale)
        return self._cache[key]

    def set_scale(self, scale: float) -> None:
        """Change the user's text size (0.85 - 1.15)."""
        clamped = max(0.85, min(1.15, round(scale, 2)))
        if abs(clamped - self.ui_scale) > 0.001:
            self.ui_scale = clamped
            self._cache.clear()

    def set_render_scale(self, scale: float) -> None:
        """Called when the window size changes."""
        if abs(scale - self.render_scale) > 0.0001:
            self.render_scale = scale
            self._cache.clear()


def fit_text(text: str, font: UIFont, max_width: int) -> str:
    """Translate text and cut it with an ellipsis so that it fits max_width."""
    text = tr(text)
    if font.size(text)[0] <= max_width:
        return text
    while text and font.size(text + "…")[0] > max_width:
        text = text[:-1]
    return text.rstrip() + "…"


def wrap_text(text: str, font: UIFont, max_width: int) -> List[str]:
    """Translate and word-wrap text into lines that fit max_width."""
    if not text:
        return []
    lines: List[str] = []
    for para in tr(text).split("\n"):
        current = ""
        for word in para.split(" "):
            test = f"{current} {word}".strip() if current else word
            if font.size(test)[0] <= max_width or not current:
                current = test
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def draw_text_wrapped(
    surface: Canvas,
    text: str,
    font: UIFont,
    color: Tuple[int, int, int],
    rect: pygame.Rect,
    line_spacing: int = 4,
    align: str = "left",
) -> int:
    """Render word-wrapped text inside rect and return the bottom Y coordinate."""
    y = rect.top
    step = font.get_linesize() + max(0, line_spacing - 3)
    for line in wrap_text(text, font, rect.width):
        if y + font.get_linesize() > rect.bottom + 4:
            break
        surf = font.render(line, True, color)
        if align == "center":
            x = rect.centerx - surf.get_width() // 2
        elif align == "right":
            x = rect.right - surf.get_width()
        else:
            x = rect.left
        surface.blit(surf, (x, y))
        y += step
    return y
