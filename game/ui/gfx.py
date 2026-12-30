"""Resolution-independent drawing layer.

All screens are laid out on a virtual 1280x720 canvas. This module draws the same coordinates
at the real window resolution, so text and shapes stay sharp at 1080p, 1440p and in fullscreen
(nothing is stretched). Function names mirror pygame.draw: rect, line, circle, polygon.
"""

import math
from typing import Dict, Optional, Sequence, Tuple, Union

import pygame
import pygame.gfxdraw

from game.constants import SCREEN_HEIGHT, SCREEN_WIDTH
from game.systems.web import IS_WEB

Color = Tuple[int, ...]
Point = Tuple[float, float]


class Text:
    """Rendered text: physical pixels inside, virtual size outside."""

    def __init__(self, img: pygame.Surface, scale: float) -> None:
        self.img = img
        self.scale = scale

    def get_width(self) -> int:
        return math.ceil(self.img.get_width() / self.scale)

    def get_height(self) -> int:
        return math.ceil(self.img.get_height() / self.scale)

    def get_rect(self, **kwargs: Tuple[int, int]) -> pygame.Rect:
        r = pygame.Rect(0, 0, self.get_width(), self.get_height())
        for key, value in kwargs.items():
            setattr(r, key, value)
        return r


class Canvas:
    """Virtual 1280x720 canvas mapped onto the (letterboxed) window surface."""

    def __init__(self, window: pygame.Surface) -> None:
        w, h = window.get_size()
        self.window_size = (w, h)
        self.scale = max(0.25, min(w / SCREEN_WIDTH, h / SCREEN_HEIGHT))
        pw, ph = min(w, round(SCREEN_WIDTH * self.scale)), min(h, round(SCREEN_HEIGHT * self.scale))
        self.offset = ((w - pw) // 2, (h - ph) // 2)
        self.img = window.subsurface(pygame.Rect(self.offset, (pw, ph)))
        self.sprites: Dict[tuple, pygame.Surface] = {}

    def to_virtual(self, pos: Tuple[int, int]) -> Tuple[int, int]:
        """Convert a window mouse position to canvas coordinates."""
        return (
            int((pos[0] - self.offset[0]) / self.scale),
            int((pos[1] - self.offset[1]) / self.scale),
        )

    def px(self, v: float) -> int:
        return int(round(v * self.scale))

    def box(self, rect: Union[pygame.Rect, Sequence[float]]) -> pygame.Rect:
        """Virtual rect -> physical rect (edges are rounded, so neighbours stay aligned)."""
        x, y, w, h = rect
        left, top = self.px(x), self.px(y)
        return pygame.Rect(left, top, max(1, self.px(x + w) - left), max(1, self.px(y + h) - top))

    def get_size(self) -> Tuple[int, int]:
        return SCREEN_WIDTH, SCREEN_HEIGHT

    def fill(self, color: Color) -> None:
        self.img.fill(color)

    def blit(self, src: Union[Text, pygame.Surface], pos: Point) -> None:
        img = src.img if isinstance(src, Text) else src
        if isinstance(src, Text) and abs(src.scale - self.scale) > 0.001:
            k = self.scale / src.scale
            img = pygame.transform.smoothscale(img, (round(img.get_width() * k), round(img.get_height() * k)))
        self.img.blit(img, (self.px(pos[0]), self.px(pos[1])))

    def set_clip(self, rect: Optional[pygame.Rect]) -> None:
        self.img.set_clip(self.box(rect) if rect is not None else None)

    def dim(self, alpha: int = 190) -> None:
        """Darken everything drawn so far (behind a modal window)."""
        key = ("dim", alpha)
        if key not in self.sprites:
            s = pygame.Surface(self.img.get_size(), pygame.SRCALPHA)
            s.fill((8, 15, 26, alpha))
            self.sprites[key] = s
        self.img.blit(self.sprites[key], (0, 0))


def _disc(cv: Canvas, r: int, width: int, color: Color) -> pygame.Surface:
    """Cached anti-aliased disc (or ring) of physical radius r."""
    key = ("disc", r, width, tuple(color))
    spr = cv.sprites.get(key)
    if spr is None:
        k = 4
        big = pygame.Surface((2 * r * k, 2 * r * k), pygame.SRCALPHA)
        big.fill((*color[:3], 0))
        rgba = (*color[:3], color[3] if len(color) > 3 else 255)
        pygame.draw.circle(big, rgba, (r * k, r * k), r * k)
        if width and width < r:
            pygame.draw.circle(big, (*color[:3], 0), (r * k, r * k), (r - width) * k)
        spr = pygame.transform.smoothscale(big, (2 * r, 2 * r))
        cv.sprites[key] = spr
    return spr


def rect(
    cv: Canvas,
    color: Color,
    area: Union[pygame.Rect, Sequence[float]],
    width: int = 0,
    border_radius: int = 0,
    border_top_left_radius: int = -1,
    border_top_right_radius: int = -1,
    border_bottom_left_radius: int = -1,
    border_bottom_right_radius: int = -1,
) -> None:
    """Filled or outlined rectangle with smooth rounded corners. RGBA colors are blended."""
    b = cv.box(area)
    if len(color) > 3 and color[3] < 255:
        _blend_rect(cv, color, b, max(0, cv.px(border_radius)))
        return
    w = max(1, cv.px(width)) if width else 0
    limit = min(b.width, b.height) // 2
    radii = [
        min(limit, cv.px(border_radius if r < 0 else r))
        for r in (
            border_top_left_radius,
            border_top_right_radius,
            border_bottom_right_radius,
            border_bottom_left_radius,
        )
    ]
    tl, tr, br, bl = radii
    img = cv.img
    if not any(radii):
        pygame.draw.rect(img, color, b, width=w)
        return
    if w:
        img.fill(color, (b.x + tl, b.y, b.width - tl - tr, w))
        img.fill(color, (b.x + bl, b.bottom - w, b.width - bl - br, w))
        img.fill(color, (b.x, b.y + tl, w, b.height - tl - bl))
        img.fill(color, (b.right - w, b.y + tr, w, b.height - tr - br))
    else:
        top, bottom = max(tl, tr), max(bl, br)
        img.fill(color, (b.x, b.y + top, b.width, b.height - top - bottom))
        img.fill(color, (b.x + tl, b.y, b.width - tl - tr, top))
        img.fill(color, (b.x + bl, b.bottom - bottom, b.width - bl - br, bottom))
        if tl != tr:
            img.fill(color, (b.x if tl < tr else b.right - tl, b.y + min(tl, tr), max(tl, tr), abs(tl - tr)))
    for r, x, y, sx, sy in (
        (tl, b.x, b.y, 0, 0),
        (tr, b.right - tr, b.y, 1, 0),
        (br, b.right - br, b.bottom - br, 1, 1),
        (bl, b.x, b.bottom - bl, 0, 1),
    ):
        if r > 0:
            img.blit(_disc(cv, r, w, color), (x, y), (sx * r, sy * r, r, r))


def _blend_rect(cv: Canvas, color: Color, b: pygame.Rect, radius: int) -> None:
    key = ("blend", tuple(color), b.size, radius)
    spr = cv.sprites.get(key)
    if spr is None:
        spr = pygame.Surface(b.size, pygame.SRCALPHA)
        pygame.draw.rect(spr, color, spr.get_rect(), border_radius=radius)
        cv.sprites[key] = spr
    cv.img.blit(spr, b.topleft)


def shadow(cv: Canvas, area: pygame.Rect, radius: int = 12, blur: int = 12, dy: int = 5, alpha: int = 110) -> None:
    """Soft drop shadow under a card, button or panel (cached per size)."""
    b = cv.box(area)
    m = cv.px(blur)
    key = ("shadow", b.size, radius, blur, alpha)
    spr = cv.sprites.get(key)
    if spr is None:
        full = (b.width + 2 * m, b.height + 2 * m)
        base = pygame.Surface(full, pygame.SRCALPHA)
        base.fill((4, 9, 18, 0))
        pygame.draw.rect(base, (4, 9, 18, alpha), (m, m, *b.size), border_radius=cv.px(radius))
        f = max(2, m // 2)
        small = pygame.transform.smoothscale(base, (max(2, full[0] // f), max(2, full[1] // f)))
        spr = pygame.transform.smoothscale(small, full)
        cv.sprites[key] = spr
    # The middle is covered by the object itself, so only the rim has to be blended
    x, y = b.x - m, b.y - m + cv.px(dy)
    w, h = spr.get_size()
    edge = m + cv.px(max(radius, dy)) + 1
    if h <= 2 * edge or w <= 2 * edge:
        cv.img.blit(spr, (x, y))
        return
    for part in (
        (0, 0, w, edge),
        (0, h - edge, w, edge),
        (0, edge, edge, h - 2 * edge),
        (w - edge, edge, edge, h - 2 * edge),
    ):
        cv.img.blit(spr, (x + part[0], y + part[1]), part)


def gradient(cv: Canvas, area: pygame.Rect, top: Color, bottom: Color, radius: int = 0) -> None:
    """Vertical gradient with rounded corners (cached per size and colors)."""
    b = cv.box(area)
    key = ("grad", b.size, tuple(top), tuple(bottom), radius)
    spr = cv.sprites.get(key)
    if spr is None:
        strip = pygame.Surface((1, 2))
        strip.set_at((0, 0), top)
        strip.set_at((0, 1), bottom)
        # sample only the inner half of the stretched strip: that part is a clean linear ramp
        ramp = pygame.transform.smoothscale(strip, (1, b.height * 2)).subsurface((0, b.height // 2, 1, b.height))
        spr = pygame.transform.scale(ramp, b.size).convert_alpha()
        if radius:
            mask = Canvas.__new__(Canvas)
            mask.scale, mask.sprites = cv.scale, {}
            mask.img = pygame.Surface(b.size, pygame.SRCALPHA)
            mask.img.fill((255, 255, 255, 0))
            rect(mask, (255, 255, 255), (0, 0, b.width / cv.scale, b.height / cv.scale), border_radius=radius)
            spr.blit(mask.img, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        cv.sprites[key] = spr
        # Opaque copy of the middle rows: much faster to draw than per-pixel alpha
        cv.sprites[(*key, "body")] = pygame.transform.scale(ramp, b.size).convert()
    r = min(cv.px(radius), b.height // 2)
    if r:
        cv.img.blit(spr, b.topleft, (0, 0, b.width, r))
        cv.img.blit(spr, (b.x, b.bottom - r), (0, b.height - r, b.width, r))
    cv.img.blit(cv.sprites[(*key, "body")], (b.x, b.y + r), (0, r, b.width, b.height - 2 * r))


def circle(cv: Canvas, color: Color, center: Point, radius: float, width: int = 0) -> None:
    """Anti-aliased circle or ring."""
    r = max(1, cv.px(radius))
    w = max(1, cv.px(width)) if width else 0
    cv.img.blit(_disc(cv, r, w, color), (cv.px(center[0]) - r, cv.px(center[1]) - r))


def _fill_polygon(img: pygame.Surface, pts: Sequence[Point], color: Color) -> None:
    if IS_WEB or img.get_flags() & pygame.SRCALPHA:
        # pygame.gfxdraw does not work in the browser build and leaves dots on transparent layers
        pygame.draw.polygon(img, color, pts)
        pygame.draw.aalines(img, color, True, pts)
        return
    pygame.gfxdraw.aapolygon(img, pts, color)
    pygame.gfxdraw.filled_polygon(img, pts, color)


def polygon(cv: Canvas, color: Color, points: Sequence[Point], width: int = 0) -> None:
    """Anti-aliased polygon, filled (width=0) or outlined."""
    pts = [(cv.px(x), cv.px(y)) for x, y in points]
    if width:
        for a, b in zip(points, list(points[1:]) + [points[0]]):
            line(cv, color, a, b, width)
        return
    _fill_polygon(cv.img, pts, color)


def line(cv: Canvas, color: Color, start: Point, end: Point, width: float = 1) -> None:
    """Anti-aliased line of any thickness."""
    x1, y1, x2, y2 = (v * cv.scale for v in (*start, *end))
    w = max(1.0, width * cv.scale)
    if abs(x1 - x2) < 0.5 or abs(y1 - y2) < 0.5:
        pygame.draw.line(cv.img, color, (round(x1), round(y1)), (round(x2), round(y2)), max(1, round(w)))
        return
    if w < 1.6:
        pygame.draw.aaline(cv.img, color, (x1, y1), (x2, y2))
        return
    length = math.hypot(x2 - x1, y2 - y1)
    nx, ny = (y1 - y2) / length * w / 2, (x2 - x1) / length * w / 2
    pts = [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)]
    _fill_polygon(cv.img, pts, color)


def rotated(cv: Canvas, key: tuple, size: Tuple[int, int], center: Point, angle: float, painter, alpha: int = 255, zoom: float = 1.0) -> None:
    """Paint on a transparent virtual-size sprite once, then draw it rotated around center."""
    full = ("rot", key, size, angle, alpha, zoom)
    spr = cv.sprites.get(full)
    if spr is None:
        sub = Canvas.__new__(Canvas)
        # painted at double size and scaled down while rotating: smooth edges
        sub.scale, sub.sprites, sub.offset = cv.scale * 2, {}, (0, 0)
        sub.img = pygame.Surface((sub.px(size[0]), sub.px(size[1])), pygame.SRCALPHA)
        painter(sub)
        spr = pygame.transform.rotozoom(sub.img, angle, zoom / 2)
        if alpha < 255:
            spr.set_alpha(alpha)
        cv.sprites[full] = spr
    cv.img.blit(spr, spr.get_rect(center=(cv.px(center[0]), cv.px(center[1]))))
