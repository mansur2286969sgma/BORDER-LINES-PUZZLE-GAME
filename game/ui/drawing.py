"""Procedural drawing utilities for flags, portraits, stamps, stars, and world maps."""

import math
from typing import Dict, List, Optional, Tuple

import pygame

from game.constants import (
    COLOR_ACCENT_BLUE,
    COLOR_ACCENT_GOLD,
    COLOR_ACCENT_ORANGE,
    COLOR_BG_DARK,
    COLOR_BORDER,
    COLOR_DANGER,
    COLOR_SHADOW,
    COLOR_SUCCESS,
    COLOR_TEXT_MAIN,
    COLOR_TEXT_MUTED,
)
from game.core.models import CountrySpec, FlagSpec, PortraitSpec


def _star_points(cx: float, cy: float, r: float, rot_deg: float = -90.0) -> List[Tuple[int, int]]:
    """Return the 10 vertices of a five-pointed star."""
    pts: List[Tuple[int, int]] = []
    for i in range(10):
        angle = math.radians(rot_deg + i * 36)
        rad = r if i % 2 == 0 else r * 0.42
        pts.append((int(round(cx + math.cos(angle) * rad)), int(round(cy + math.sin(angle) * rad))))
    return pts


def _draw_real_flag(surface: pygame.Surface, rect: pygame.Rect, flag: FlagSpec) -> bool:
    """Draw a simplified real-world flag. Returns False if the style is not a known real flag."""
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
    c = flag.colors
    st = flag.style

    if st == "kazakhstan":
        pygame.draw.rect(surface, c[0], rect)
        cx, cy = x + w // 2, y + int(h * 0.45)
        r = max(2, int(h * 0.17))
        for a in range(0, 360, 30):
            rad = math.radians(a)
            pygame.draw.line(
                surface, c[1], (cx, cy),
                (cx + int(math.cos(rad) * r * 1.7), cy + int(math.sin(rad) * r * 1.7)), 1,
            )
        pygame.draw.circle(surface, c[1], (cx, cy), r)
        # steppe eagle under the sun (simplified as a flat chevron)
        ew = int(w * 0.36)
        ey = y + int(h * 0.74)
        pygame.draw.polygon(surface, c[1], [(cx - ew // 2, ey - 2), (cx, ey + 2), (cx + ew // 2, ey - 2), (cx, ey - 1)])
        # national ornament on the hoist side
        orn_w = max(2, w // 14)
        for i in range(0, h, max(3, h // 6)):
            pygame.draw.rect(surface, c[1], (x + max(1, w // 30), y + i + 1, orn_w, max(1, h // 12)))
        return True

    if st == "usa":
        stripe_h = h / 13.0
        for i in range(13):
            col = c[0] if i % 2 == 0 else c[1]
            y0 = y + int(round(i * stripe_h))
            y1 = y + int(round((i + 1) * stripe_h))
            pygame.draw.rect(surface, col, (x, y0, w, max(1, y1 - y0)))
        cw, ch = int(w * 0.4), int(round(stripe_h * 7))
        pygame.draw.rect(surface, c[2], (x, y, cw, ch))
        if w >= 40:
            for row in range(5):
                for col_i in range(6):
                    sx = x + int((col_i + 0.5 + (0.5 if row % 2 else 0)) * cw / 6.5)
                    sy = y + int((row + 0.6) * ch / 5.4)
                    pygame.draw.circle(surface, c[1], (sx, sy), 1)
        return True

    if st == "china":
        pygame.draw.rect(surface, c[0], rect)
        unit = h / 20.0
        pygame.draw.polygon(surface, c[1], _star_points(x + 5 * unit, y + 5 * unit, 3 * unit))
        for sx, sy in ((10, 2), (12, 4), (12, 7), (10, 9)):
            pygame.draw.polygon(surface, c[1], _star_points(x + sx * unit, y + sy * unit, max(1.2, unit)))
        return True

    if st == "japan":
        pygame.draw.rect(surface, c[0], rect)
        pygame.draw.circle(surface, c[1], rect.center, max(2, int(h * 0.3)))
        return True

    if st == "south_korea":
        pygame.draw.rect(surface, c[0], rect)
        cx, cy = rect.center
        r = max(3, int(h * 0.25))
        pygame.draw.circle(surface, c[2], (cx, cy), r)
        top = pygame.Rect(cx - r, cy - r, 2 * r, r)
        pygame.draw.rect(surface, c[1], top)
        pygame.draw.circle(surface, c[1], (cx - r // 2, cy), r // 2)
        pygame.draw.circle(surface, c[2], (cx + r // 2, cy), r // 2)
        # trigrams in the four corners
        tw, th = max(3, w // 9), max(1, h // 16)
        for (tx, ty) in ((x + w // 8, y + h // 8), (x + w - w // 8 - tw, y + h // 8),
                         (x + w // 8, y + h - h // 8 - 3 * th * 2), (x + w - w // 8 - tw, y + h - h // 8 - 3 * th * 2)):
            for k in range(3):
                pygame.draw.rect(surface, c[3], (tx, ty + k * th * 2, tw, th))
        return True

    if st == "uk":
        pygame.draw.rect(surface, c[0], rect)
        thick_w = max(2, h // 5)
        pygame.draw.line(surface, c[1], (x, y), (x + w, y + h), thick_w)
        pygame.draw.line(surface, c[1], (x + w, y), (x, y + h), thick_w)
        pygame.draw.line(surface, c[2], (x, y), (x + w, y + h), max(1, thick_w // 3))
        pygame.draw.line(surface, c[2], (x + w, y), (x, y + h), max(1, thick_w // 3))
        cross_w = max(3, h // 3)
        pygame.draw.rect(surface, c[1], (x, rect.centery - cross_w // 2, w, cross_w))
        pygame.draw.rect(surface, c[1], (rect.centerx - cross_w // 2, y, cross_w, h))
        red_w = max(2, cross_w * 3 // 5)
        pygame.draw.rect(surface, c[2], (x, rect.centery - red_w // 2, w, red_w))
        pygame.draw.rect(surface, c[2], (rect.centerx - red_w // 2, y, red_w, h))
        return True

    if st == "spain":
        pygame.draw.rect(surface, c[0], rect)
        pygame.draw.rect(surface, c[1], (x, y + h // 4, w, h - 2 * (h // 4)))
        return True

    if st == "turkey":
        pygame.draw.rect(surface, c[0], rect)
        cx, cy = x + int(w * 0.38), rect.centery
        r = max(3, int(h * 0.25))
        pygame.draw.circle(surface, c[1], (cx, cy), r)
        pygame.draw.circle(surface, c[0], (cx + max(1, int(r * 0.3)), cy), int(r * 0.8))
        pygame.draw.polygon(surface, c[1], _star_points(cx + r * 1.05, cy, max(1.5, r * 0.45), 180.0))
        return True

    if st == "uae":
        band = max(3, w // 4)
        h3 = h // 3
        pygame.draw.rect(surface, c[1], (x, y, w, h3))
        pygame.draw.rect(surface, c[2], (x, y + h3, w, h3))
        pygame.draw.rect(surface, c[3], (x, y + 2 * h3, w, h - 2 * h3))
        pygame.draw.rect(surface, c[0], (x, y, band, h))
        return True

    return False


def draw_flag(surface: pygame.Surface, rect: pygame.Rect, flag: FlagSpec) -> None:
    """Draw a country flag inside rect from simple shapes and colors."""
    colors = flag.colors
    c0 = colors[0] if len(colors) > 0 else (60, 80, 120)
    c1 = colors[1] if len(colors) > 1 else (230, 235, 240)
    c2 = colors[2] if len(colors) > 2 else c0

    prev_clip = surface.get_clip()
    surface.set_clip(rect.clip(prev_clip) if prev_clip else rect)
    if _draw_real_flag(surface, rect, flag):
        surface.set_clip(prev_clip)
        pygame.draw.rect(surface, (25, 32, 44), rect, width=1)
        return

    pygame.draw.rect(surface, c0, rect)
    if flag.style == "tricolor_h":
        h3 = rect.height // 3
        pygame.draw.rect(surface, c0, (rect.x, rect.y, rect.width, h3))
        pygame.draw.rect(surface, c1, (rect.x, rect.y + h3, rect.width, h3))
        pygame.draw.rect(surface, c2, (rect.x, rect.y + 2 * h3, rect.width, rect.height - 2 * h3))
    elif flag.style == "tricolor_v":
        w3 = rect.width // 3
        pygame.draw.rect(surface, c0, (rect.x, rect.y, w3, rect.height))
        pygame.draw.rect(surface, c1, (rect.x + w3, rect.y, w3, rect.height))
        pygame.draw.rect(surface, c2, (rect.x + 2 * w3, rect.y, rect.width - 2 * w3, rect.height))
    elif flag.style == "bicolor_h":
        h2 = rect.height // 2
        pygame.draw.rect(surface, c0, (rect.x, rect.y, rect.width, h2))
        pygame.draw.rect(surface, c1, (rect.x, rect.y + h2, rect.width, rect.height - h2))
    surface.set_clip(prev_clip)
    pygame.draw.rect(surface, (25, 32, 44), rect, width=1)


def draw_portrait(surface: pygame.Surface, rect: pygame.Rect, spec: PortraitSpec) -> None:
    """Draw a stylized procedural applicant portrait inside rect."""
    pygame.draw.rect(surface, (215, 224, 232), rect, border_radius=6)

    cx = rect.centerx
    # Shoulders / shirt
    shirt_h = int(rect.height * 0.34)
    shirt_rect = pygame.Rect(
        rect.x + int(rect.width * 0.14),
        rect.bottom - shirt_h,
        int(rect.width * 0.72),
        shirt_h,
    )
    pygame.draw.rect(surface, spec.shirt_color, shirt_rect, border_top_left_radius=18, border_top_right_radius=18)

    # Collar accent
    pygame.draw.polygon(
        surface,
        (240, 244, 248),
        [
            (cx - 10, shirt_rect.top),
            (cx + 10, shirt_rect.top),
            (cx, shirt_rect.top + 14),
        ],
    )

    # Neck
    neck_w = max(10, int(rect.width * 0.18))
    neck_h = max(10, int(rect.height * 0.14))
    pygame.draw.rect(
        surface,
        spec.skin_color,
        (cx - neck_w // 2, shirt_rect.top - neck_h + 4, neck_w, neck_h),
    )

    # Head
    head_r = int(min(rect.width, rect.height) * 0.24)
    head_cy = rect.y + int(rect.height * 0.42)
    pygame.draw.circle(surface, spec.skin_color, (cx, head_cy), head_r)

    # Hair styles
    if spec.hair_style == 0:
        pygame.draw.arc(
            surface,
            spec.hair_color,
            (cx - head_r - 2, head_cy - head_r - 4, (head_r + 2) * 2, head_r * 2),
            0.15,
            math.pi - 0.15,
            max(6, head_r // 2),
        )
    elif spec.hair_style == 1:
        pygame.draw.rect(
            surface,
            spec.hair_color,
            (cx - head_r, head_cy - head_r - 4, head_r * 2, int(head_r * 0.65)),
            border_top_left_radius=12,
            border_top_right_radius=12,
        )
    elif spec.hair_style == 2:
        # Longer side hair
        pygame.draw.rect(
            surface,
            spec.hair_color,
            (cx - head_r - 3, head_cy - head_r, 8, int(head_r * 1.5)),
            border_radius=4,
        )
        pygame.draw.rect(
            surface,
            spec.hair_color,
            (cx + head_r - 5, head_cy - head_r, 8, int(head_r * 1.5)),
            border_radius=4,
        )
        pygame.draw.rect(
            surface,
            spec.hair_color,
            (cx - head_r, head_cy - head_r - 4, head_r * 2, int(head_r * 0.55)),
            border_radius=8,
        )
    else:
        # Top bun / cap
        pygame.draw.circle(surface, spec.hair_color, (cx, head_cy - head_r - 2), max(6, head_r // 3))
        pygame.draw.rect(
            surface,
            spec.hair_color,
            (cx - head_r, head_cy - head_r - 2, head_r * 2, int(head_r * 0.45)),
            border_radius=6,
        )

    # Eyes
    eye_y = head_cy - 2
    eye_dx = max(6, int(head_r * 0.42))
    pygame.draw.circle(surface, (35, 40, 48), (cx - eye_dx, eye_y), 2)
    pygame.draw.circle(surface, (35, 40, 48), (cx + eye_dx, eye_y), 2)

    # Eyebrows
    pygame.draw.line(surface, spec.hair_color, (cx - eye_dx - 4, eye_y - 5), (cx - eye_dx + 4, eye_y - 5), 2)
    pygame.draw.line(surface, spec.hair_color, (cx + eye_dx - 4, eye_y - 5), (cx + eye_dx + 4, eye_y - 5), 2)

    # Glasses
    if spec.has_glasses:
        g_r = max(5, int(head_r * 0.28))
        pygame.draw.circle(surface, (50, 60, 75), (cx - eye_dx, eye_y), g_r, 1)
        pygame.draw.circle(surface, (50, 60, 75), (cx + eye_dx, eye_y), g_r, 1)
        pygame.draw.line(surface, (50, 60, 75), (cx - eye_dx + g_r, eye_y), (cx + eye_dx - g_r, eye_y), 1)

    # Mustache or mouth
    mouth_y = head_cy + int(head_r * 0.45)
    if spec.has_mustache:
        pygame.draw.rect(
            surface,
            spec.hair_color,
            (cx - 8, mouth_y - 4, 16, 4),
            border_radius=2,
        )
    pygame.draw.line(surface, (140, 85, 75), (cx - 5, mouth_y + 2), (cx + 5, mouth_y + 2), 2)

    pygame.draw.rect(surface, (120, 132, 148), rect, width=1, border_radius=6)


def draw_official_seal(
    surface: pygame.Surface,
    center: Tuple[int, int],
    radius: int,
    label: str,
    color: Tuple[int, int, int],
    font: pygame.font.Font,
) -> None:
    """Draw a circular bureau authentication stamp on a document card."""
    cx, cy = center
    pygame.draw.circle(surface, color, (cx, cy), radius, width=2)
    pygame.draw.circle(surface, color, (cx, cy), max(4, radius - 4), width=1)
    txt = font.render(label[:8].upper(), True, color)
    surface.blit(txt, (cx - txt.get_width() // 2, cy - txt.get_height() // 2))


def draw_star(
    surface: pygame.Surface,
    center: Tuple[int, int],
    radius: int,
    filled: bool,
    fill_color: Tuple[int, int, int] = COLOR_ACCENT_GOLD,
) -> None:
    """Draw a 5-pointed rating star."""
    cx, cy = center
    pts = []
    for i in range(10):
        angle = math.radians(i * 36 - 90)
        r = radius if i % 2 == 0 else int(radius * 0.44)
        pts.append((cx + int(math.cos(angle) * r), cy + int(math.sin(angle) * r)))
    if filled:
        pygame.draw.polygon(surface, fill_color, pts)
        pygame.draw.polygon(surface, (255, 238, 150), pts, width=1)
    else:
        pygame.draw.polygon(surface, (60, 72, 92), pts)
        pygame.draw.polygon(surface, COLOR_BORDER, pts, width=1)


def draw_world_map(
    surface: pygame.Surface,
    rect: pygame.Rect,
    countries: Dict[str, CountrySpec],
    origin_id: str,
    destination_id: str,
    transit_ids: List[str],
    font_small: pygame.font.Font,
    font_bold: pygame.font.Font,
    selected_country_id: Optional[str] = None,
    entry_labels: Optional[Dict[str, Tuple[str, Tuple[int, int, int]]]] = None,
) -> Dict[str, pygame.Rect]:
    """Draw a stylized world map of the real countries and return clickable node rects.

    entry_labels optionally maps country id -> (short status text, color), e.g. what the
    traveler's passport needs to enter that country.
    """
    pygame.draw.rect(surface, (24, 38, 56), rect, border_radius=10)
    for gx in range(rect.left + 40, rect.right, 60):
        pygame.draw.line(surface, (30, 46, 66), (gx, rect.top + 2), (gx, rect.bottom - 2), 1)
    for gy in range(rect.top + 40, rect.bottom, 60):
        pygame.draw.line(surface, (30, 46, 66), (rect.left + 2, gy), (rect.right - 2, gy), 1)

    def to_screen(pos: Tuple[int, int]) -> Tuple[int, int]:
        return (
            rect.left + int(pos[0] / 820.0 * rect.width),
            rect.top + int(pos[1] / 420.0 * rect.height),
        )

    # Rough continents for orientation (virtual 820x420 canvas)
    continents = [
        [(8, 150), (140, 140), (150, 200), (125, 310), (60, 340), (8, 280)],  # North America
        [(35, 34), (420, 30), (430, 150), (400, 330), (165, 360), (160, 130), (35, 112)],  # Europe
        [(420, 30), (810, 20), (812, 380), (600, 400), (420, 400), (380, 300)],  # Asia
    ]
    for poly in continents:
        pts = [to_screen(p) for p in poly]
        pygame.draw.polygon(surface, (32, 48, 68), pts)

    # Schengen Area outline
    sch = [to_screen(c.map_pos) for c in countries.values() if c.zone == "schengen"]
    if sch:
        xs = [p[0] for p in sch]
        ys = [p[1] for p in sch]
        zone_rect = pygame.Rect(min(xs) - 52, min(ys) - 30, max(xs) - min(xs) + 104, max(ys) - min(ys) + 60)
        pygame.draw.rect(surface, (40, 66, 110), zone_rect, border_radius=12)
        pygame.draw.rect(surface, (90, 130, 200), zone_rect, width=1, border_radius=12)
        lbl = font_small.render("SCHENGEN AREA", True, (150, 180, 235))
        surface.blit(lbl, (zone_rect.right - lbl.get_width() - 6, zone_rect.bottom - lbl.get_height() - 2))

    # Route: origin -> transit(s) -> destination
    route_chain = [origin_id] + list(transit_ids) + [destination_id]
    for i in range(len(route_chain) - 1):
        c_from = countries.get(route_chain[i])
        c_to = countries.get(route_chain[i + 1])
        if c_from and c_to:
            p1 = to_screen(c_from.map_pos)
            p2 = to_screen(c_to.map_pos)
            pygame.draw.line(surface, COLOR_ACCENT_GOLD, p1, p2, 3)
            pygame.draw.circle(surface, COLOR_ACCENT_GOLD, ((p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2), 5)

    node_rects: Dict[str, pygame.Rect] = {}
    for cid, cspec in countries.items():
        sx, sy = to_screen(cspec.map_pos)
        box = pygame.Rect(sx - 50, sy - 19, 100, 38)
        node_rects[cid] = box

        border_col = COLOR_BORDER
        badge_text = ""
        badge_col = COLOR_TEXT_MUTED
        if cid == origin_id:
            border_col = COLOR_ACCENT_BLUE
            badge_text, badge_col = "HOME", COLOR_ACCENT_BLUE
        elif cid == destination_id:
            border_col = COLOR_SUCCESS
            badge_text, badge_col = "TARGET", COLOR_SUCCESS
        elif cid in transit_ids:
            border_col = COLOR_ACCENT_ORANGE
            badge_text, badge_col = "TRANSIT", COLOR_ACCENT_ORANGE
        if entry_labels and cid in entry_labels and cid != origin_id:
            txt, col = entry_labels[cid]
            badge_text = f"{badge_text}: {txt}" if badge_text else txt
            badge_col = col if cid not in (destination_id,) and cid not in transit_ids else badge_col

        if cid == selected_country_id:
            pygame.draw.rect(surface, COLOR_ACCENT_GOLD, box.inflate(6, 6), width=2, border_radius=8)

        pygame.draw.rect(surface, COLOR_SHADOW, box.move(2, 3), border_radius=7)
        pygame.draw.rect(surface, COLOR_BG_DARK, box, border_radius=7)
        pygame.draw.rect(surface, border_col, box, width=2, border_radius=7)

        flag_rect = pygame.Rect(box.left + 5, box.top + 5, 24, 15)
        draw_flag(surface, flag_rect, cspec.flag)

        name = {"uk": "UK", "south_korea": "S. Korea", "usa": "USA"}.get(cid, cspec.name)
        name_surf = font_bold.render(name, True, COLOR_TEXT_MAIN)
        if name_surf.get_width() > box.width - 36:
            name_surf = font_small.render(name, True, COLOR_TEXT_MAIN)
        surface.blit(name_surf, (flag_rect.right + 4, box.top + 4))

        if badge_text:
            b_surf = font_small.render(badge_text, True, badge_col)
            if b_surf.get_width() > box.width - 8:
                b_surf = font_small.render(badge_text.split(": ")[-1], True, badge_col)
            surface.blit(b_surf, (box.left + 5, box.bottom - b_surf.get_height() - 3))

    pygame.draw.rect(surface, COLOR_BORDER, rect, width=2, border_radius=10)
    return node_rects
