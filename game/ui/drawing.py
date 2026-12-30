"""Procedural drawing utilities for flags, portraits, stamps, stars, and world maps."""

import json
import math
import random
import os
from typing import Dict, List, Optional, Tuple

import pygame

from game.i18n import tr
from game.ui import gfx, wear
from game.ui.theme import FontBank, UIFont, fit_text
from game.constants import (
    COLOR_ACCENT_GOLD,
    COLOR_ACCENT_ORANGE,
    COLOR_ACCENT_TEAL,
    COLOR_BG_DARK,
    COLOR_BORDER,
    COLOR_TEXT_BLUE,
    COLOR_TEXT_MAIN,
    COLOR_TEXT_MUTED,
)
from game.core.models import CountrySpec, FlagSpec, PortraitSpec


def _star_points(cx: float, cy: float, r: float, rot_deg: float = -90.0) -> List[Tuple[float, float]]:
    """Return the 10 vertices of a five-pointed star."""
    pts: List[Tuple[float, float]] = []
    for i in range(10):
        angle = math.radians(rot_deg + i * 36)
        rad = r if i % 2 == 0 else r * 0.42
        pts.append((cx + math.cos(angle) * rad, cy + math.sin(angle) * rad))
    return pts


def _draw_real_flag(surface: gfx.Canvas, rect: pygame.Rect, flag: FlagSpec) -> bool:
    """Draw a simplified real-world flag. Returns False if the style is not a known real flag."""
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
    c = flag.colors
    st = flag.style

    if st == "kazakhstan":
        gfx.rect(surface, c[0], rect)
        cx, cy = x + w // 2, y + int(h * 0.45)
        r = max(2, int(h * 0.17))
        for a in range(0, 360, 30):
            rad = math.radians(a)
            gfx.line(
                surface, c[1], (cx, cy),
                (cx + int(math.cos(rad) * r * 1.7), cy + int(math.sin(rad) * r * 1.7)), 1,
            )
        gfx.circle(surface, c[1], (cx, cy), r)
        # steppe eagle under the sun (simplified as a flat chevron)
        ew = int(w * 0.36)
        ey = y + int(h * 0.74)
        gfx.polygon(surface, c[1], [(cx - ew // 2, ey - 2), (cx, ey + 2), (cx + ew // 2, ey - 2), (cx, ey - 1)])
        # national ornament on the hoist side
        orn_w = max(2, w // 14)
        for i in range(0, h, max(3, h // 6)):
            gfx.rect(surface, c[1], (x + max(1, w // 30), y + i + 1, orn_w, max(1, h // 12)))
        return True

    if st == "usa":
        stripe_h = h / 13.0
        for i in range(13):
            col = c[0] if i % 2 == 0 else c[1]
            y0 = y + int(round(i * stripe_h))
            y1 = y + int(round((i + 1) * stripe_h))
            gfx.rect(surface, col, (x, y0, w, max(1, y1 - y0)))
        cw, ch = int(w * 0.4), int(round(stripe_h * 7))
        gfx.rect(surface, c[2], (x, y, cw, ch))
        if w >= 40:
            for row in range(5):
                for col_i in range(6):
                    sx = x + int((col_i + 0.5 + (0.5 if row % 2 else 0)) * cw / 6.5)
                    sy = y + int((row + 0.6) * ch / 5.4)
                    gfx.circle(surface, c[1], (sx, sy), 1)
        return True

    if st == "china":
        gfx.rect(surface, c[0], rect)
        unit = h / 20.0
        gfx.polygon(surface, c[1], _star_points(x + 5 * unit, y + 5 * unit, 3 * unit))
        for sx, sy in ((10, 2), (12, 4), (12, 7), (10, 9)):
            gfx.polygon(surface, c[1], _star_points(x + sx * unit, y + sy * unit, max(1.2, unit)))
        return True

    if st == "japan":
        gfx.rect(surface, c[0], rect)
        gfx.circle(surface, c[1], rect.center, max(2, int(h * 0.3)))
        return True

    if st == "south_korea":
        gfx.rect(surface, c[0], rect)
        cx, cy = rect.center
        r = max(3, int(h * 0.25))
        gfx.circle(surface, c[2], (cx, cy), r)
        surface.set_clip(pygame.Rect(cx - r, cy - r, 2 * r, r))
        gfx.circle(surface, c[1], (cx, cy), r)
        surface.set_clip(rect)
        gfx.circle(surface, c[1], (cx - r // 2, cy), r // 2)
        gfx.circle(surface, c[2], (cx + r // 2, cy), r // 2)
        # trigrams in the four corners
        tw, th = max(3, w // 9), max(1, h // 16)
        for (tx, ty) in ((x + w // 8, y + h // 8), (x + w - w // 8 - tw, y + h // 8),
                         (x + w // 8, y + h - h // 8 - 3 * th * 2), (x + w - w // 8 - tw, y + h - h // 8 - 3 * th * 2)):
            for k in range(3):
                gfx.rect(surface, c[3], (tx, ty + k * th * 2, tw, th))
        return True

    if st == "uk":
        gfx.rect(surface, c[0], rect)
        thick_w = max(2, h // 5)
        gfx.line(surface, c[1], (x, y), (x + w, y + h), thick_w)
        gfx.line(surface, c[1], (x + w, y), (x, y + h), thick_w)
        gfx.line(surface, c[2], (x, y), (x + w, y + h), max(1, thick_w // 3))
        gfx.line(surface, c[2], (x + w, y), (x, y + h), max(1, thick_w // 3))
        cross_w = max(3, h // 3)
        gfx.rect(surface, c[1], (x, rect.centery - cross_w // 2, w, cross_w))
        gfx.rect(surface, c[1], (rect.centerx - cross_w // 2, y, cross_w, h))
        red_w = max(2, cross_w * 3 // 5)
        gfx.rect(surface, c[2], (x, rect.centery - red_w // 2, w, red_w))
        gfx.rect(surface, c[2], (rect.centerx - red_w // 2, y, red_w, h))
        return True

    if st == "spain":
        gfx.rect(surface, c[0], rect)
        gfx.rect(surface, c[1], (x, y + h // 4, w, h - 2 * (h // 4)))
        return True

    if st == "turkey":
        gfx.rect(surface, c[0], rect)
        cx, cy = x + int(w * 0.38), rect.centery
        r = max(3, int(h * 0.25))
        gfx.circle(surface, c[1], (cx, cy), r)
        gfx.circle(surface, c[0], (cx + max(1, int(r * 0.3)), cy), int(r * 0.8))
        gfx.polygon(surface, c[1], _star_points(cx + r * 1.05, cy, max(1.5, r * 0.45), 180.0))
        return True

    if st == "uae":
        band = max(3, w // 4)
        h3 = h // 3
        gfx.rect(surface, c[1], (x, y, w, h3))
        gfx.rect(surface, c[2], (x, y + h3, w, h3))
        gfx.rect(surface, c[3], (x, y + 2 * h3, w, h - 2 * h3))
        gfx.rect(surface, c[0], (x, y, band, h))
        return True

    return False


def draw_flag(surface: gfx.Canvas, rect: pygame.Rect, flag: FlagSpec) -> None:
    """Draw a country flag inside rect from simple shapes and colors."""
    colors = flag.colors
    c0 = colors[0] if len(colors) > 0 else (60, 80, 120)
    c1 = colors[1] if len(colors) > 1 else (230, 235, 240)
    c2 = colors[2] if len(colors) > 2 else c0

    surface.set_clip(rect)
    if _draw_real_flag(surface, rect, flag):
        surface.set_clip(None)
        gfx.rect(surface, (150, 160, 175), rect, width=1)
        return

    gfx.rect(surface, c0, rect)
    if flag.style == "tricolor_h":
        h3 = rect.height // 3
        gfx.rect(surface, c0, (rect.x, rect.y, rect.width, h3))
        gfx.rect(surface, c1, (rect.x, rect.y + h3, rect.width, h3))
        gfx.rect(surface, c2, (rect.x, rect.y + 2 * h3, rect.width, rect.height - 2 * h3))
    elif flag.style == "tricolor_v":
        w3 = rect.width // 3
        gfx.rect(surface, c0, (rect.x, rect.y, w3, rect.height))
        gfx.rect(surface, c1, (rect.x + w3, rect.y, w3, rect.height))
        gfx.rect(surface, c2, (rect.x + 2 * w3, rect.y, rect.width - 2 * w3, rect.height))
    elif flag.style == "bicolor_h":
        h2 = rect.height // 2
        gfx.rect(surface, c0, (rect.x, rect.y, rect.width, h2))
        gfx.rect(surface, c1, (rect.x, rect.y + h2, rect.width, rect.height - h2))
    surface.set_clip(None)
    gfx.rect(surface, (150, 160, 175), rect, width=1)


def draw_backdrop(surface: gfx.Canvas) -> None:
    """Navy background with the fine wavy lines used as security print in passports."""
    key = ("backdrop",)
    spr = surface.sprites.get(key)
    if spr is None:
        gfx.gradient(surface, pygame.Rect(0, 0, *surface.get_size()), (30, 50, 76), (17, 29, 46))
        waves = pygame.Surface(surface.img.get_size(), pygame.SRCALPHA)
        w, h = waves.get_size()
        for i in range(-6, 30):
            pts = []
            for x in range(0, w + 13, 12):
                t = x / w * math.tau
                y = h * (i / 24 + 0.05 * math.sin(t * 1.5 + i * 0.22) + 0.02 * math.sin(t * 4 - i * 0.3))
                pts.append((x, y))
            pygame.draw.aalines(waves, (150, 185, 225, 20), False, pts)
        surface.img.blit(waves, (0, 0))
        spr = surface.img.copy()
        surface.sprites[key] = spr
    surface.img.blit(spr, (0, 0))


def draw_guilloche(surface: gfx.Canvas, rect: pygame.Rect) -> None:
    """Pale wave pattern on document paper."""
    b = surface.box(rect)
    key = ("guilloche", b.size)
    spr = surface.sprites.get(key)
    if spr is None:
        spr = pygame.Surface(b.size, pygame.SRCALPHA)
        spr.fill((190, 170, 130, 0))
        w, h = b.size
        step = max(4, surface.px(7))
        for i in range(-2, h // step + 3):
            for phase in (0.0, math.pi):
                pts = [
                    (x, i * step + step * 1.1 * math.sin(x / max(1, step) * 0.42 + phase))
                    for x in range(0, w + 5, 4)
                ]
                pygame.draw.aalines(spr, (190, 170, 130, 34), False, pts)
        surface.sprites[key] = spr
    surface.img.blit(spr, b.topleft)


def draw_portrait(
    surface: gfx.Canvas,
    rect: pygame.Rect,
    spec: PortraitSpec,
    background: Tuple[Tuple[int, int, int], Tuple[int, int, int]] = ((226, 234, 241), (196, 209, 221)),
) -> None:
    """Draw a passport-photo style portrait; everything scales with the photo height."""
    gfx.gradient(surface, rect, *background, radius=5)
    surface.set_clip(rect)
    u = min(rect.width / 0.86, rect.height) / 100.0
    cx = float(rect.centerx)
    top = rect.bottom - 100 * u
    skin, hair, shirt = spec.skin_color, spec.hair_color, spec.shirt_color

    def dark(c: Tuple[int, int, int], k: float) -> Tuple[int, int, int]:
        return (int(c[0] * k), int(c[1] * k), int(c[2] * k))

    def box(x: float, y: float, w: float, h: float) -> Tuple[float, float, float, float]:
        return cx + x * u, top + y * u, w * u, h * u

    def at(x: float, y: float) -> Tuple[float, float]:
        return cx + x * u, top + y * u

    # Hair behind the head
    if spec.hair_style == 2:
        gfx.rect(surface, dark(hair, 0.85), box(-24, 24, 48, 52), border_radius=round(20 * u))
    elif spec.hair_style == 3:
        gfx.circle(surface, dark(hair, 0.9), at(0, 13), 9 * u)

    # Shoulders, neck, collar
    gfx.rect(surface, shirt, box(-36, 76, 72, 40), border_radius=round(17 * u))
    gfx.rect(surface, dark(skin, 0.86), box(-8, 60, 16, 22), border_radius=round(6 * u))
    gfx.polygon(surface, (246, 244, 238), [at(-15, 76), at(-6, 73), at(0, 86), at(-7, 93)])
    gfx.polygon(surface, (246, 244, 238), [at(15, 76), at(6, 73), at(0, 86), at(7, 93)])

    # Ears and head
    for side in (-1, 1):
        gfx.circle(surface, dark(skin, 0.92), at(side * 20, 46), 4.5 * u)
    gfx.rect(surface, skin, box(-20, 21, 40, 48), border_radius=round(19 * u))

    # Hair on top
    gfx.rect(
        surface, hair, box(-21, 16, 42, 17),
        border_top_left_radius=round(17 * u), border_top_right_radius=round(17 * u),
        border_bottom_left_radius=round(3 * u), border_bottom_right_radius=round(3 * u),
    )
    if spec.hair_style == 0:  # side parting
        gfx.polygon(surface, hair, [at(-21, 30), at(10, 30), at(-14, 38), at(-21, 44)])
    elif spec.hair_style == 1:  # short sides
        gfx.rect(surface, hair, box(-21, 28, 4, 14), border_radius=round(2 * u))
        gfx.rect(surface, hair, box(17, 28, 4, 14), border_radius=round(2 * u))
    elif spec.hair_style == 2:  # long hair framing the face
        gfx.rect(surface, hair, box(-23, 24, 7, 38), border_radius=round(3 * u))
        gfx.rect(surface, hair, box(16, 24, 7, 38), border_radius=round(3 * u))
    else:  # fringe
        gfx.polygon(surface, hair, [at(-20, 30), at(20, 30), at(12, 36), at(-12, 36)])

    # Face: nobody is symmetrical
    rng = wear.seeded("face", skin, hair, shirt, spec.hair_style, spec.has_glasses, spec.has_mustache)
    ink = (46, 44, 52)
    eye_drop = rng.uniform(-0.9, 0.9)
    brow = [rng.uniform(-1.0, 0.9), rng.uniform(-1.0, 0.9)]
    nose = rng.choice((-1, 1)) * rng.uniform(1.0, 2.4)
    mouth = rng.uniform(-0.9, 2.3)
    look = rng.uniform(-0.8, 0.8)
    if rng.random() < 0.55:  # tired eyes
        for side in (-1, 1):
            gfx.line(surface, dark(skin, 0.86), at(side * 8.5 - 3, 50), at(side * 8.5 + 3, 50.4), 1.1 * u)
    if rng.random() < 0.3:  # freckles
        for _ in range(9):
            side = rng.choice((-1, 1))
            gfx.circle(surface, dark(skin, 0.8), at(side * rng.uniform(6, 14), rng.uniform(51, 56)), 0.6 * u)
    if rng.random() < 0.35:  # a mole
        gfx.circle(surface, dark(skin, 0.5), at(rng.choice((-1, 1)) * rng.uniform(7, 13), rng.uniform(54, 62)), 0.9 * u)
    for side in (-1, 1):
        ex = side * 8.5
        gfx.circle(surface, (252, 252, 250), at(ex, 45 + side * eye_drop * 0.5), 3.4 * u)
        gfx.circle(surface, ink, at(ex + look, 45.3 + side * eye_drop * 0.5), 2.1 * u)
        gfx.line(surface, dark(hair, 0.8), at(ex - 4.5, 39.3 + brow[side > 0]), at(ex + 4.5, 39.3 - brow[side > 0] * 0.6), 1.7 * u)
    gfx.line(surface, dark(skin, 0.8), at(0, 47), at(nose, 53), 1.3 * u)
    gfx.line(surface, dark(skin, 0.8), at(nose, 53), at(-nose * 0.6, 53.5), 1.3 * u)
    if spec.has_mustache:
        gfx.rect(surface, dark(hair, 0.95), box(-7.5, 55.5, 15, 3.6), border_radius=round(2 * u))
    lips = [at(-5, 61 - mouth * 0.5), at(-1.5, 61 + mouth * 0.5), at(2, 61 + mouth * 0.4), at(5, 61 - mouth * rng.uniform(0.1, 0.8))]
    for a, b in zip(lips, lips[1:]):
        gfx.line(surface, (164, 88, 80), a, b, 1.6 * u)
    if spec.has_glasses:
        frame = (58, 62, 76)
        for side in (-1, 1):
            gfx.circle(surface, frame, at(side * 8.5, 45.3), 6.8 * u, width=max(1, round(1.2 * u)))
        gfx.line(surface, frame, at(-2, 45), at(2, 45), 1.2 * u)

    surface.set_clip(None)
    gfx.rect(surface, (148, 162, 180), rect, width=1, border_radius=5)


def draw_official_seal(
    surface: gfx.Canvas,
    center: Tuple[int, int],
    radius: int,
    label: str,
    color: Tuple[int, int, int],
    font: UIFont,
    rng: random.Random,
) -> None:
    """Draw a round ink stamp the way a tired clerk leaves it."""
    txt = font.render(label, True, color)
    size = max(radius * 2 + 8, txt.get_width() + 10)

    def paint(cv: gfx.Canvas) -> None:
        mid = size / 2
        gfx.circle(cv, color, (mid, mid), radius + 2, width=2)
        gfx.circle(cv, color, (mid, mid), radius - 2, width=1)
        band = pygame.Rect(0, 0, txt.get_width() + 6, 13)
        band.center = (int(mid), int(mid))
        cv.img.fill((0, 0, 0, 0), cv.box(band))
        for dy in (-7, 6):
            gfx.line(cv, color, (band.x, mid + dy), (band.right, mid + dy), 1)
        cv.blit(txt, (mid - txt.get_width() / 2, mid - txt.get_height() / 2))

    wear.ink_stamp(surface, center, size, paint, rng)


def draw_star(
    surface: gfx.Canvas,
    center: Tuple[int, int],
    radius: int,
    filled: bool,
    fill_color: Tuple[int, int, int] = COLOR_ACCENT_GOLD,
) -> None:
    """Draw a 5-pointed rating star."""
    pts = []
    for i in range(10):
        angle = math.radians(i * 36 - 90)
        r = radius if i % 2 == 0 else radius * 0.46
        pts.append((center[0] + math.cos(angle) * r, center[1] + math.sin(angle) * r))
    gfx.polygon(surface, fill_color if filled else (58, 80, 110), pts)
    if filled:
        # lighter left facets give the star a little volume
        light = tuple(min(255, c + 28) for c in fill_color)
        for i in (0, 2, 4, 6, 8):
            gfx.polygon(surface, light, [center, pts[i], pts[i - 1]])


# --------------------------------------------------------------------- world map

MAP_SIZE = (746, 256)  # country label positions ("map_pos") are given in this space
_MAP_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "world_map.json"
)
_map_data: Dict[str, object] = {}


def _world() -> Dict[str, object]:
    """Real coastlines and country shapes (Natural Earth, public domain), loaded once."""
    if not _map_data:
        try:
            with open(_MAP_FILE, encoding="utf-8") as f:
                _map_data.update(json.load(f))
        except (OSError, ValueError):
            _map_data.update({"land": [], "countries": {}})
    return _map_data


def _project(lon: float, lat: float, rect: pygame.Rect) -> Tuple[float, float]:
    """Longitude/latitude -> position inside rect (mid-latitudes are stretched as in an atlas)."""
    return rect.x + (lon + 128.0) / 280.0 * rect.width, rect.y + (72.0 - lat) / 78.0 * rect.height


def map_pin(cid: str, rect: pygame.Rect) -> Tuple[float, float]:
    """Where the capital of a country is on a map drawn inside rect."""
    lon, lat = _world()["countries"][cid]["capital"]  # type: ignore[index]
    return _project(lon, lat, rect)


def draw_land(surface: gfx.Canvas, rect: pygame.Rect, color: Tuple[int, int, int]) -> None:
    """Draw all land masses inside rect."""
    for shape in _world()["land"]:  # type: ignore[union-attr]
        gfx.polygon(surface, color, [_project(x, y, rect) for x, y in shape])


def flight_arc(p1: Tuple[float, float], p2: Tuple[float, float], steps: int = 28) -> List[Tuple[float, float]]:
    """Curved flight path between two points."""
    lift = min(46.0, 0.22 * math.hypot(p2[0] - p1[0], p2[1] - p1[1]))
    mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 - 2 * lift
    out = []
    for i in range(steps + 1):
        t = i / steps
        out.append(
            (
                (1 - t) ** 2 * p1[0] + 2 * t * (1 - t) * mx + t * t * p2[0],
                (1 - t) ** 2 * p1[1] + 2 * t * (1 - t) * my + t * t * p2[1],
            )
        )
    return out


def draw_plane(surface: gfx.Canvas, pos: Tuple[float, float], angle: float, size: float, color) -> None:
    """Small top-view airplane; angle in radians, 0 = flying right."""
    outline = [(1, 0), (.75, .1), (.3, .12), (-.15, .85), (-.35, .85), (-.12, .12), (-.6, .1), (-.82, .38), (-.95, .38), (-.85, 0)]
    pts = outline + [(x, -y) for x, y in reversed(outline)]
    ca, sa = math.cos(angle), math.sin(angle)
    gfx.polygon(surface, color, [(pos[0] + (x * ca - y * sa) * size, pos[1] + (x * sa + y * ca) * size) for x, y in pts])


def draw_world_map(
    surface: gfx.Canvas,
    rect: pygame.Rect,
    countries: Dict[str, CountrySpec],
    origin_id: str,
    destination_id: str,
    transit_ids: List[str],
    font_small: UIFont,
    font_bold: UIFont,
    selected_country_id: Optional[str] = None,
    entry_labels: Optional[Dict[str, Tuple[str, Tuple[int, int, int]]]] = None,
    location_id: Optional[str] = None,
) -> Dict[str, pygame.Rect]:
    """Draw the real world map with a label for every country and return the clickable label rects.

    entry_labels maps country id -> (short status text, color): what the traveler's passport
    needs to enter that country. The country is tinted in the same color.
    location_id: where the hero is now, if that is not the origin; the route starts there.
    """
    shapes: Dict[str, Dict[str, list]] = _world()["countries"]  # type: ignore[assignment]
    b = surface.box(rect)
    key = ("map", b.size, origin_id, tr("SCHENGEN AREA"), len(countries))
    layer = surface.sprites.get(key)
    if layer is None:
        gfx.gradient(surface, rect, (30, 62, 92), (20, 42, 66), radius=8)
        surface.set_clip(rect)
        for lon in range(-120, 151, 30):
            x = _project(lon, 0, rect)[0]
            gfx.line(surface, (36, 68, 98), (x, rect.y), (x, rect.bottom))
        for lat in range(0, 71, 20):
            y = _project(0, lat, rect)[1]
            gfx.line(surface, (36, 68, 98), (rect.x, y), (rect.right, y))
        draw_land(surface, rect, (62, 88, 112))
        for cid, spec in countries.items():
            tint = COLOR_TEXT_BLUE if cid == origin_id else (entry_labels or {}).get(cid, ("", COLOR_TEXT_MUTED))[1]
            fill = tuple(int(c * 0.62 + base * 0.38) for c, base in zip(tint, (40, 66, 92)))
            for shape in shapes.get(cid, {}).get("shape", []):
                pts = [_project(x, y, rect) for x, y in shape]
                gfx.polygon(surface, fill, pts)
                if spec.zone == "schengen":
                    gfx.polygon(surface, (150, 190, 245), pts, width=1)
        if any(spec.zone == "schengen" for spec in countries.values()):
            gfx.rect(surface, (110, 150, 205), (rect.x + 12, rect.bottom - 20, 12, 10), width=1, border_radius=2)
            lbl = font_small.render("SCHENGEN AREA", True, (170, 200, 240))
            surface.blit(lbl, (rect.x + 30, rect.bottom - 15 - lbl.get_height() // 2))
        surface.set_clip(None)
        surface.sprites[key] = surface.img.subsurface(b.clip(surface.img.get_rect())).copy()
    else:
        surface.img.blit(layer, b.topleft)

    def pin(cid: str) -> Optional[Tuple[float, float]]:
        geo = shapes.get(cid, {}).get("capital")
        return _project(geo[0], geo[1], rect) if geo else None

    def label_center(cid: str) -> Tuple[int, int]:
        mx, my = countries[cid].map_pos
        return (rect.x + round(mx / MAP_SIZE[0] * rect.width), rect.y + round(my / MAP_SIZE[1] * rect.height))

    # Thin leader lines from labels to capitals
    for cid in countries:
        p = pin(cid)
        if p:
            gfx.line(surface, (120, 146, 172), p, label_center(cid))
            gfx.circle(surface, (232, 238, 244), p, 2.5)

    # Flight route
    chain = [c for c in [location_id or origin_id, *transit_ids, destination_id] if pin(c)]
    for a, c in zip(chain, chain[1:]):
        path = flight_arc(pin(a), pin(c))  # type: ignore[arg-type]
        for i in range(0, len(path) - 1, 2):
            gfx.line(surface, COLOR_ACCENT_GOLD, path[i], path[i + 1], 2)
        mid = len(path) // 2
        p1, p2 = path[mid - 1], path[mid + 1]
        draw_plane(surface, path[mid], math.atan2(p2[1] - p1[1], p2[0] - p1[0]), 10, COLOR_ACCENT_GOLD)
    for cid in chain:
        gfx.circle(surface, COLOR_ACCENT_GOLD, pin(cid), 4.5)  # type: ignore[arg-type]
        gfx.circle(surface, COLOR_BG_DARK, pin(cid), 2)  # type: ignore[arg-type]

    node_rects: Dict[str, pygame.Rect] = {}
    for cid, cspec in countries.items():
        cx, cy = label_center(cid)
        box = pygame.Rect(cx - 53, cy - 18, 106, 36)
        node_rects[cid] = box

        status, status_col = (entry_labels or {}).get(cid, ("", COLOR_TEXT_MUTED))
        border = COLOR_BORDER
        if cid == location_id:
            status, status_col, border = "YOU ARE HERE", COLOR_ACCENT_GOLD, COLOR_ACCENT_GOLD
        elif cid == origin_id:
            status, status_col, border = "HOME", COLOR_TEXT_BLUE, COLOR_TEXT_BLUE
        elif cid == destination_id:
            border = COLOR_ACCENT_GOLD
        elif cid in transit_ids:
            status = "TRANSIT"
            border = COLOR_ACCENT_ORANGE

        gfx.shadow(surface, box, radius=7, blur=6, dy=2, alpha=90)
        gfx.rect(surface, COLOR_BG_DARK, box, border_radius=7)
        gfx.rect(surface, border, box, width=1, border_radius=7)
        if cid == selected_country_id:
            gfx.rect(surface, COLOR_ACCENT_GOLD, box.inflate(4, 4), width=2, border_radius=9)

        draw_flag(surface, pygame.Rect(box.x + 6, box.y + 5, 21, 14), cspec.flag)
        name = {"uk": "UK", "south_korea": "S. Korea"}.get(cid, cspec.name)
        name_s = font_bold.render(fit_text(name, font_bold, box.width - 36), True, COLOR_TEXT_MAIN)
        surface.blit(name_s, (box.x + 31, box.y + 12 - name_s.get_height() // 2))
        if status:
            st = font_small.render(fit_text(status, font_small, box.width - 10), True, status_col)
            surface.blit(st, (box.x + 6, box.bottom - 10 - st.get_height() // 2))

    gfx.rect(surface, COLOR_BORDER, rect, width=1, border_radius=8)
    return node_rects


# ------------------------------------------------------------------ menu artwork


def draw_passport_cover(surface: gfx.Canvas, center: Tuple[int, int], angle: float, fonts: FontBank) -> None:
    """Closed passport with gold foil print (an invented design, not any country's real one)."""
    w, h = 250, 350

    def paint(cv: gfx.Canvas) -> None:
        body = pygame.Rect(0, 0, w, h)
        gfx.gradient(cv, body, (38, 66, 104), (24, 43, 72), radius=16)
        gfx.rect(cv, (16, 30, 52), (0, 16, 10, h - 32))
        gold = COLOR_ACCENT_GOLD
        gfx.rect(cv, gold, body.inflate(-34, -34), width=1, border_radius=10)
        top = fonts.get(22, serif=True).render("BORDER LINES", True, gold)
        cv.blit(top, (w // 2 - top.get_width() // 2, 46))
        gx, gy, gr = w // 2, 168, 58
        gfx.circle(cv, gold, (gx, gy), gr, width=2)
        for k in (0.35, 0.75):
            pts = [(gx + math.sin(t / 24 * math.tau) * gr * k, gy + math.cos(t / 24 * math.tau) * gr) for t in range(25)]
            for a, c in zip(pts, pts[1:]):
                gfx.line(cv, gold, a, c, 1.3)
        gfx.line(cv, gold, (gx, gy - gr), (gx, gy + gr), 1.3)
        for k in (-0.5, 0.0, 0.5):
            half = math.sqrt(1 - k * k) * gr
            gfx.line(cv, gold, (gx - half, gy + k * gr), (gx + half, gy + k * gr), 1.3)
        word = fonts.get(22, serif=True).render("PASSPORT", True, gold)
        cv.blit(word, (w // 2 - word.get_width() // 2, 252))
        chip = pygame.Rect(w // 2 - 15, 296, 30, 19)
        gfx.rect(cv, gold, chip, width=2, border_radius=3)
        gfx.circle(cv, gold, chip.center, 5, width=2)
        gfx.line(cv, gold, (chip.x, chip.centery), (chip.centerx - 5, chip.centery), 2)
        gfx.line(cv, gold, (chip.centerx + 5, chip.centery), (chip.right, chip.centery), 2)

    gfx.rotated(surface, ("cover", tr("PASSPORT"), fonts.ui_scale), (w, h), center, angle, paint)


def draw_boarding_pass(surface: gfx.Canvas, center: Tuple[int, int], angle: float, fonts: FontBank) -> None:
    """Boarding pass Astana -> Tokyo for the menu artwork."""
    w, h = 340, 150

    def paint(cv: gfx.Canvas) -> None:
        paper, ink = (250, 245, 233), (30, 46, 76)
        gfx.rect(cv, paper, (0, 0, w, h), border_radius=12)
        gfx.rect(cv, COLOR_ACCENT_TEAL, (0, 0, w, 34), border_top_left_radius=12, border_top_right_radius=12,
                  border_bottom_left_radius=0, border_bottom_right_radius=0)
        t = fonts.get(15, bold=True).render("BOARDING PASS", True, paper)
        cv.blit(t, (16, 17 - t.get_height() // 2))
        for y in range(40, h - 6, 9):
            gfx.line(cv, (196, 184, 160), (252, y), (252, y + 4), 1.5)
        big, small = fonts.get(36, serif=True), fonts.get(12)
        for text, city, x in (("NQZ", "Astana", 18), ("NRT", "Tokyo", 156)):
            cv.blit(big.render(text, True, ink), (x, 40))
            cv.blit(small.render(city, True, (110, 116, 128)), (x + 2, 86))
        draw_plane(cv, (128, 66), 0.0, 13, COLOR_ACCENT_ORANGE)
        x = 18
        for i in range(44):
            bar = 1 + (i * 7 + i * i) % 3
            gfx.rect(cv, ink, (x, 114, bar, 22))
            x += bar + 2
        cv.blit(small.render("SEAT", True, (110, 116, 128)), (268, 46))
        cv.blit(fonts.get(26, serif=True).render("7A", True, ink), (268, 60))
        cv.blit(small.render("GATE", True, (110, 116, 128)), (268, 98))
        cv.blit(fonts.get(18, bold=True).render("12", True, ink), (268, 112))

    gfx.rotated(surface, ("pass", tr("BOARDING PASS"), fonts.ui_scale), (w, h), center, angle, paint)
