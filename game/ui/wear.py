"""Signs of real life: tilted papers, creases, coffee rings, uneven stamps, signatures.

Everything is random but seeded by the document itself, so a paper always looks the same.
Wear is only decoration: it never depends on whether a document is valid.
"""

import math
import random
import zlib
from typing import List, Sequence, Tuple

import pygame

from game.ui import gfx

Color = Tuple[int, int, int]
Point = Tuple[float, float]


def seeded(*parts: object) -> random.Random:
    """Random generator that gives the same result on every start of the game."""
    return random.Random(zlib.crc32("|".join(str(p) for p in parts).encode("utf-8")))


def _smooth(points: Sequence[Point], steps: int = 6) -> List[Point]:
    """Catmull-Rom curve through the points: looks like a pen stroke."""
    pts = [points[0], *points, points[-1]]
    out: List[Point] = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1 : i + 3]
        for s in range(steps):
            t = s / steps
            out.append(
                tuple(  # type: ignore[arg-type]
                    0.5
                    * (
                        2 * p1[k]
                        + (p2[k] - p0[k]) * t
                        + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                        + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * t**3
                    )
                    for k in (0, 1)
                )
            )
    out.append(points[-1])
    return out


def stroke(cv: gfx.Canvas, color: Color, points: Sequence[Point], width: float) -> None:
    """Pen line that gets thinner and thicker along the way."""
    curve = _smooth(points)
    for i, (a, b) in enumerate(zip(curve, curve[1:])):
        gfx.line(cv, color, a, b, width * (0.75 + 0.35 * math.sin(i * 0.55)))


def signature(cv: gfx.Canvas, area: pygame.Rect, rng: random.Random) -> None:
    """A quick unreadable signature: one tall letter, a few loops, and a tail."""
    ink = rng.choice([(38, 62, 140), (30, 42, 84), (44, 46, 58)])
    x, base = float(area.x), area.bottom - 4.0
    h = area.height * rng.uniform(0.7, 0.95)
    first: List[List[Point]] = [
        [(x, base - h * 0.3), (x + 5, base - h), (x + 7, base + 1), (x + 3, base - h * 0.2)],
        [(x + 8, base - h * 0.9), (x + 1, base - h * 0.7), (x + 6, base - h * 0.4), (x, base), (x + 8, base - 1)],
        [(x + 2, base - h * 0.8), (x + 1, base + 2), (x + 2, base - h), (x + 9, base - h * 0.8), (x + 3, base - h * 0.4)],
        [(x + 9, base - h * 0.8), (x + 2, base - h), (x, base - h * 0.3), (x + 5, base + 1), (x + 10, base - h * 0.4)],
    ]
    pts = rng.choice(first)
    x += rng.uniform(9, 12)
    pace = rng.uniform(0.8, 1.7)
    while x < area.right - 18:
        step = rng.uniform(3.5, 6.5) * pace
        up = h * rng.choice([0.25, 0.35, 0.4, 0.8])
        pts += [(x, base - up), (x + step * 0.5, base + rng.uniform(-1, 2))]
        x += step
    pts += [(x + 6, base - h * rng.uniform(0.2, 0.5)), (area.right, base - h * rng.uniform(0.0, 0.3))]
    stroke(cv, ink, pts, 1.1)
    if rng.random() < 0.5:
        y = base + 2
        stroke(cv, ink, [(area.x + 2, y + 1), (area.centerx, y - 1), (area.right - 4, y + 1.5)], 0.9)


def coffee_ring(cv: gfx.Canvas, center: Point, radius: float, rng: random.Random, alpha: int = 46) -> None:
    """Ring from a wet mug: uneven, broken, with a couple of drops."""
    r = cv.px(radius)
    size = 2 * r + cv.px(16)
    spr = pygame.Surface((size, size), pygame.SRCALPHA)
    spr.fill((122, 78, 36, 0))
    mid, gap = size / 2, rng.uniform(0, math.tau)
    n = 150
    for i in range(n):
        a = i / n * math.tau
        dist = abs((a - gap + math.pi) % math.tau - math.pi)
        strength = min(1.0, dist / 0.9) * (0.65 + 0.35 * math.sin(a * 3 + gap))
        rr = r + cv.px(1.2) * math.sin(a * 2 + gap)
        p = (mid + rr * math.cos(a), mid + rr * math.sin(a))
        pygame.draw.circle(spr, (122, 78, 36, int(alpha * strength)), p, max(1, cv.px(1.7 + strength)))
    for _ in range(3):
        a, d = rng.uniform(0, math.tau), r + cv.px(rng.uniform(3, 6))
        pygame.draw.circle(
            spr, (122, 78, 36, alpha), (mid + d * math.cos(a), mid + d * math.sin(a)), max(1, cv.px(rng.uniform(0.7, 1.6)))
        )
    cv.img.blit(spr, (cv.px(center[0]) - size // 2, cv.px(center[1]) - size // 2))


def paper(cv: gfx.Canvas, area: pygame.Rect, rng: random.Random) -> None:
    """Paper base: folds, dirt and sometimes a coffee ring. Drawn under the text."""
    layer = pygame.Surface(cv.box(area).size, pygame.SRCALPHA)
    w, h = layer.get_size()
    # fold lines: a dark side and a light side
    for vertical in ([True] if rng.random() < 0.6 else []) + ([False] if rng.random() < 0.7 else []):
        at = (w if vertical else h) * rng.choice([1 / 3, 1 / 2, 2 / 3]) + rng.uniform(-6, 6)
        drift = rng.uniform(-4, 4)
        for shift, col in ((0, (120, 98, 62, 46)), (max(1, cv.px(1)), (255, 255, 255, 120))):
            a, b = at + shift, at + shift + drift
            ends = ((a, 0), (b, h)) if vertical else ((0, a), (w, b))
            pygame.draw.line(layer, col, *ends, max(1, cv.px(1)))
    # crumple near an edge
    x, y = rng.choice([0, w]), rng.uniform(0.3, 0.9) * h
    for _ in range(3):
        nx, ny = x + (-1 if x else 1) * rng.uniform(0.05, 0.16) * w, y + rng.uniform(-0.14, 0.14) * h
        pygame.draw.aaline(layer, (120, 98, 62, 80), (x, y), (nx, ny))
    # dust
    for _ in range(26):
        pygame.draw.circle(
            layer, (110, 88, 56, rng.randint(20, 60)), (rng.uniform(0, w), rng.uniform(0, h)), rng.choice([1, 1, 1, 2])
        )
    cv.img.blit(layer, cv.box(area).topleft)
    if rng.random() < 0.3:
        cv.set_clip(area)
        coffee_ring(cv, (rng.uniform(area.x, area.right), area.y + rng.uniform(0.35, 1.0) * area.height), 25, rng)
        cv.set_clip(None)


def dog_ear(cv: gfx.Canvas, area: pygame.Rect, rng: random.Random) -> None:
    """Fold the lower left corner (sometimes)."""
    if rng.random() > 0.35:
        return
    s = rng.uniform(9, 15)
    x, y = area.x, area.bottom
    k = s * rng.uniform(0.8, 1.2)
    corner = [cv.px(v) for v in (x - 2, y - k, x + s, y + 2, x - 2, y + 2)]
    pygame.draw.polygon(cv.img, (0, 0, 0, 0), list(zip(corner[::2], corner[1::2])))
    gfx.polygon(cv, (222, 208, 178), [(x, y - k), (x + s, y), (x + s * 0.93, y - k * 0.9)])
    gfx.line(cv, (176, 160, 128), (x, y - k), (x + s, y), 1)


def ink_stamp(cv: gfx.Canvas, center: Point, size: int, painter, rng: random.Random) -> None:
    """Rubber stamp by a tired hand: crooked, off centre, with dry spots."""
    sub = gfx.Canvas.__new__(gfx.Canvas)
    sub.scale, sub.sprites, sub.offset = cv.scale, {}, (0, 0)
    sub.img = pygame.Surface((cv.px(size), cv.px(size)), pygame.SRCALPHA)
    painter(sub)
    w, h = sub.img.get_size()
    dry = pygame.Surface((w, h), pygame.SRCALPHA)
    dry.fill((255, 255, 255, 235))
    side = rng.uniform(0, math.tau)  # one side of the stamp was pressed weaker
    for _ in range(170):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        weak = 0.5 + 0.5 * ((x / w - 0.5) * math.cos(side) + (y / h - 0.5) * math.sin(side)) * 2
        if rng.random() < 0.25 + 0.6 * weak:
            pygame.draw.circle(dry, (255, 255, 255, rng.randint(30, 150)), (x, y), max(1, cv.px(rng.uniform(0.4, 1.1))))
    sub.img.blit(dry, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    spr = pygame.transform.rotozoom(sub.img, rng.uniform(-24, 24), 1.0)
    pos = (cv.px(center[0] + rng.uniform(-3, 3)), cv.px(center[1] + rng.uniform(-2, 2)))
    if rng.random() < 0.3:  # the hand slipped: a pale second print
        ghost = spr.copy()
        ghost.set_alpha(60)
        cv.img.blit(ghost, ghost.get_rect(center=(pos[0] + cv.px(2), pos[1] - cv.px(1.5))))
    cv.img.blit(spr, spr.get_rect(center=pos))


def rough_line(cv: gfx.Canvas, color: Color, start: Point, end: Point, width: float) -> None:
    """Marker underline that is not perfectly straight."""
    rng = seeded("line", start, end)
    n = 6
    top, bottom = [], []
    for i in range(n + 1):
        x = start[0] + (end[0] - start[0]) * i / n
        y = start[1] + (end[1] - start[1]) * i / n + rng.uniform(-0.7, 0.7)
        half = width / 2 * (0.35 if i == n else rng.uniform(0.75, 1.25))
        top.append((x, y - half))
        bottom.append((x, y + half))
    gfx.polygon(cv, color, _smooth(top) + _smooth(bottom)[::-1])


def tape(cv: gfx.Canvas, center: Point, rng: random.Random, width: int = 54) -> None:
    """Piece of sticky tape with torn ends."""
    a = math.radians(rng.uniform(-6, 6))
    ux, uy = math.cos(a), math.sin(a)
    edge = []
    for side in (1, -1):
        for k in range(5):
            along = side * (width / 2 + (2 if k % 2 else -1))
            across = side * (-8 + 4 * k)
            edge.append((center[0] + along * ux - across * uy, center[1] + along * uy + across * ux))
    layer = pygame.Surface(cv.img.get_size(), pygame.SRCALPHA)
    pygame.draw.polygon(layer, (226, 214, 176, 120), [(cv.px(x), cv.px(y)) for x, y in edge])
    cv.img.blit(layer, (0, 0))


def desk_clutter(cv: gfx.Canvas, desk: pygame.Rect) -> None:
    """Officer's desk: scratches, old coffee rings, a mug and a chewed pencil. Painted once."""
    b = cv.box(desk)
    key = ("clutter", b.size)
    spr = cv.sprites.get(key)
    if spr is None:
        sub = gfx.Canvas.__new__(gfx.Canvas)
        # painted at double size and scaled down: smooth edges
        sub.scale, sub.sprites, sub.offset = cv.scale * 2, {}, (0, 0)
        sub.img = pygame.Surface((b.width * 2, b.height * 2), pygame.SRCALPHA)
        rng = random.Random(7)
        w, h = desk.size
        for _ in range(16):
            x, y, a = rng.uniform(20, w - 20), rng.uniform(20, h - 20), rng.uniform(-0.6, 0.6)
            d = rng.uniform(12, 60)
            p = [sub.px(v) for v in (x, y, x + d * math.cos(a), y + d * math.sin(a))]
            pygame.draw.aaline(sub.img, (20, 48, 52, 90), p[:2], p[2:])
        coffee_ring(sub, (w * 0.13, h * 0.70), 31, rng, 70)
        coffee_ring(sub, (w * 0.175, h * 0.755), 31, rng, 46)
        # pencil
        x, y = w - 232, h - 52
        for col, d, t in (((214, 160, 62), 0, 7), ((236, 188, 92), -1.6, 2)):
            gfx.line(sub, col, (x, y + d), (x + 96, y - 13 + d), t)
        gfx.polygon(sub, (232, 206, 166), [(x + 1, y - 3.6), (x, y + 3.6), (x - 13, y + 2)])
        gfx.polygon(sub, (50, 50, 58), [(x - 8, y + 0.4), (x - 8, y + 2.6), (x - 13, y + 2)])
        gfx.line(sub, (176, 180, 186), (x + 95, y - 13), (x + 101, y - 14), 7)
        gfx.line(sub, (206, 118, 112), (x + 102, y - 14), (x + 108, y - 15), 7)
        for k in (74, 80, 85):
            gfx.line(sub, (150, 104, 40), (x + k, y - 13.5), (x + k + 1.5, y - 8), 1)
        # mug from above, handle to the lower left
        cx, cy = w - 62, h - 60
        gfx.circle(sub, (22, 52, 56), (cx + 4, cy + 6), 32)
        gfx.line(sub, (196, 92, 76), (cx - 24, cy + 18), (cx - 41, cy + 30), 10)
        gfx.circle(sub, (212, 104, 86), (cx, cy), 31)
        gfx.circle(sub, (150, 66, 54), (cx, cy), 26)
        gfx.circle(sub, (70, 42, 28), (cx + 0.6, cy + 1), 24)
        gfx.circle(sub, (104, 66, 44), (cx - 6, cy - 5), 9, 1.4)
        gfx.circle(sub, (96, 60, 40), (cx + 9, cy + 7), 3)
        spr = cv.sprites[key] = pygame.transform.smoothscale(sub.img, b.size)
    cv.img.blit(spr, b.topleft)
