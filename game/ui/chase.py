"""Artwork of On the Run: people, evidence board, map tokens, wanted poster, newspaper."""

import math
from typing import Callable, List, Sequence, Tuple

import pygame

from game.constants import COLOR_BG_DARK
from game.core.models import PortraitSpec
from game.i18n import get_language, tr
from game.ui import gfx, wear
from game.ui.drawing import draw_plane, draw_portrait
from game.ui.theme import FontBank, draw_text_wrapped, fit_text, wrap_text

Color = Tuple[int, int, int]
Point = Tuple[float, float]

INK: Color = (42, 38, 36)
INK_SOFT: Color = (112, 102, 90)
RED: Color = (190, 44, 40)
PAPER_TOP: Color = (250, 243, 224)
PAPER_BOTTOM: Color = (236, 224, 196)

HERO = PortraitSpec((226, 184, 150), (44, 34, 32), (96, 104, 92), 0, False, False, 0)
VOSS = PortraitSpec((236, 206, 186), (120, 44, 34), (64, 58, 66), 2, False, False, 1)
VIKTOR = PortraitSpec((232, 196, 170), (186, 158, 104), (112, 34, 52), 1, True, True, 2)
JUDGE = PortraitSpec((222, 184, 160), (214, 214, 214), (26, 26, 32), 1, True, False, 1)
WITNESS_F = PortraitSpec((240, 208, 184), (52, 44, 52), (70, 110, 120), 2, True, False, 0)
WITNESS_M = PortraitSpec((206, 160, 126), (84, 62, 44), (120, 96, 60), 1, False, True, 0)


def officer_portrait(*seed: object) -> PortraitSpec:
    """A border officer; the same border on the same day always has the same one."""
    rng = wear.seeded("officer", *seed)
    woman = rng.random() < 0.5
    return PortraitSpec(
        rng.choice([(242, 211, 188), (224, 178, 142), (186, 134, 98), (134, 92, 66)]),
        rng.choice([(40, 32, 30), (92, 62, 42), (170, 130, 80), (120, 118, 116)]),
        (44, 66, 98),
        rng.randint(0, 1) + (2 if woman else 0),
        rng.random() < 0.3,
        rng.random() < 0.35 and not woman,
        0,
    )


def draw_voss(surface: gfx.Canvas, rect: pygame.Rect) -> None:
    """Inspector Voss: red hair, wide hat, collar up."""
    draw_portrait(surface, rect, VOSS, ((74, 40, 48), (32, 22, 32)))
    surface.set_clip(rect)
    u = min(rect.width / 0.86, rect.height) / 100.0
    cx, top = float(rect.centerx), rect.bottom - 100 * u

    def at(x: float, y: float) -> Point:
        return cx + x * u, top + y * u

    coat, shade = (92, 74, 58), (70, 55, 43)
    gfx.polygon(surface, coat, [at(-40, 104), at(-34, 76), at(-13, 66), at(-3, 104)])
    gfx.polygon(surface, coat, [at(40, 104), at(34, 76), at(13, 66), at(3, 104)])
    gfx.polygon(surface, shade, [at(-24, 71), at(-13, 62), at(-6, 84), at(-14, 88)])
    gfx.polygon(surface, shade, [at(24, 71), at(13, 62), at(6, 84), at(14, 88)])
    hat, band = (58, 47, 44), RED
    gfx.polygon(surface, hat, [at(-20, 27), at(-17, 8), at(-8, 5), at(0, 8), at(8, 5), at(17, 8), at(20, 27)])
    gfx.polygon(surface, band, [at(-20.4, 28), at(-19.4, 21), at(19.4, 21), at(20.4, 28)])
    gfx.polygon(surface, hat, [at(-36, 31), at(-22, 26), at(22, 26), at(36, 31), at(20, 33.5), at(-20, 33.5)])
    surface.set_clip(None)
    gfx.rect(surface, (120, 60, 62), rect, width=1, border_radius=5)


def draw_hat(surface: gfx.Canvas, center: Point, size: float, angle: float = 0.0) -> None:
    """The hat of Inspector Voss; size is its width."""
    k, ca, sa = size / 72.0, math.cos(angle), math.sin(angle)

    def at(x: float, y: float) -> Point:
        return center[0] + (x * ca - y * sa) * k, center[1] + (x * sa + y * ca) * k

    hat, light = (66, 48, 46), (92, 68, 62)
    gfx.polygon(surface, hat, [at(-20, 4), at(-17, -15), at(-8, -18), at(0, -15), at(8, -18), at(17, -15), at(20, 4)])
    gfx.polygon(surface, light, [at(-17, -15), at(-8, -18), at(0, -15), at(-9, -13)])
    gfx.polygon(surface, RED, [at(-20.4, 5), at(-19.2, -3), at(19.2, -3), at(20.4, 5)])
    gfx.polygon(surface, hat, [at(-36, 8), at(-22, 3), at(22, 3), at(36, 8), at(20, 11), at(-20, 11)])


def draw_logo(surface: gfx.Canvas, fonts: FontBank, topleft: Point, width: float) -> float:
    """BORDER over a striped barrier, LINES under it, Voss's hat on top. Returns the height."""
    k = width / 420.0
    x0, y0 = topleft
    cream, gold, shade = (252, 244, 226), (240, 190, 92), (10, 12, 22)

    def word(text: str, height: int, x: float, y: float, color: Color, right: bool = False) -> gfx.Text:
        font = fonts.get(round(height * k / fonts.ui_scale), serif=True)
        for d, col in ((3 * k, shade), (0, color)):
            img = font.render(text, True, col)
            surface.blit(img, (x0 + x * k - (img.get_width() if right else 0) + d, y0 + y * k + d))
        return img

    word("BORDER", 95, 2, 0, cream)
    # The barrier of a border crossing
    top, h = y0 + 116 * k, 15 * k
    gfx.rect(surface, shade, (x0 + 3 * k, top + 3 * k, width, h), border_radius=round(4 * k))
    gfx.rect(surface, (250, 246, 238), (x0, top, width, h), border_radius=round(4 * k))
    step = 38 * k
    for i in range(int(width / step) + 1):
        a = x0 + i * step + 5 * k
        b = min(a + step / 2, x0 + width - 2 * k)
        lean = 9 * k
        if b - lean > a:
            gfx.polygon(surface, RED, [(a + lean, top), (b, top), (b - lean, top + h), (a, top + h)])
    gfx.circle(surface, shade, (x0 + 4 * k, top + h / 2), 14 * k)
    gfx.circle(surface, gold, (x0 + 4 * k, top + h / 2), 10 * k)
    word("LINES", 85, 420, 116, gold, right=True)
    # Somebody has just slipped through
    path = [(x0 + (18 + 13 * i) * k, y0 + (192 - 26 * math.sin(i / 7 * 1.5)) * k) for i in range(8)]
    for a, b in list(zip(path, path[1:]))[::2]:
        gfx.line(surface, cream, a, b, 3.2 * k)
    draw_plane(surface, (path[-1][0] + 13 * k, path[-1][1] - 1 * k), -0.12, 21 * k, cream)
    draw_hat(surface, (x0 + 388 * k, y0 + 25 * k), 92 * k, 0.16)
    return 222 * k


def paper(
    surface: gfx.Canvas,
    fonts: FontBank,
    key: tuple,
    size: Tuple[int, int],
    center: Point,
    angle: float,
    painter: Callable[[gfx.Canvas, FontBank], None],
) -> None:
    """Paint a tilted sheet once at double size, so that its text stays sharp, and reuse it."""
    full = ("chase", key, size, angle, get_language(), fonts.ui_scale)
    spr = surface.sprites.get(full)
    if spr is None:
        big_fonts = surface.sprites.setdefault(("chase-fonts",), FontBank())  # type: ignore[arg-type]
        big_fonts.set_scale(fonts.ui_scale)  # type: ignore[attr-defined]
        big_fonts.set_render_scale(surface.scale * 2)  # type: ignore[attr-defined]
        sub = gfx.Canvas.__new__(gfx.Canvas)
        sub.scale, sub.sprites, sub.offset = surface.scale * 2, {}, (0, 0)
        # A transparent rim lets the rotation smooth the edges of the sheet
        w, h, rim = sub.px(size[0]), sub.px(size[1]), 6
        whole = pygame.Surface((w + 2 * rim, h + 2 * rim), pygame.SRCALPHA)
        sub.img = whole.subsurface((rim, rim, w, h))
        painter(sub, big_fonts)  # type: ignore[arg-type]
        spr = pygame.transform.rotozoom(whole, angle, 0.5)
        surface.sprites[full] = spr
    surface.img.blit(spr, spr.get_rect(center=(surface.px(center[0]), surface.px(center[1]))))


def draw_pin(surface: gfx.Canvas, pos: Point, color: Color = RED) -> None:
    """Push pin seen from above."""
    gfx.circle(surface, (40, 26, 18), (pos[0] + 1.5, pos[1] + 2.5), 5.5)
    gfx.circle(surface, color, pos, 5.5)
    gfx.circle(surface, tuple(min(255, c + 70) for c in color), (pos[0] - 1.6, pos[1] - 1.8), 1.8)


def draw_string(surface: gfx.Canvas, a: Point, b: Point) -> None:
    """Red thread between two pins; it sags a little."""
    steps = 12
    pts = []
    for i in range(steps + 1):
        t = i / steps
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + 12 * math.sin(math.pi * t)))
    for p, q in zip(pts, pts[1:]):
        gfx.line(surface, (204, 48, 44), p, q, 2)


def draw_cork(surface: gfx.Canvas, area: pygame.Rect) -> None:
    """Cork board in a wooden frame."""
    b = surface.box(area)
    key = ("cork", b.size)
    spr = surface.sprites.get(key)
    if spr is None:
        spr = pygame.Surface(b.size, pygame.SRCALPHA)
        inner = pygame.Rect(0, 0, *b.size)
        r, frame = surface.px(10), max(2, surface.px(6))
        pygame.draw.rect(spr, (72, 48, 34), inner, border_radius=r)
        pygame.draw.rect(spr, (104, 72, 50), inner, width=max(1, surface.px(2)), border_radius=r)
        cork = inner.inflate(-2 * frame, -2 * frame)
        pygame.draw.rect(spr, (168, 122, 82), cork, border_radius=max(1, r // 2))
        rng = wear.seeded("cork")
        spr.set_clip(cork)
        for _ in range(1500):
            shade = rng.choice([(142, 98, 62), (188, 142, 98), (126, 86, 56), (204, 160, 112)])
            pos = (rng.randint(cork.x, cork.right), rng.randint(cork.y, cork.bottom))
            pygame.draw.circle(spr, shade, pos, rng.choice([1, 1, 1, 2]) * max(1, surface.px(0.8)))
        spr.set_clip(None)
        surface.sprites[key] = spr
    gfx.shadow(surface, area, radius=10, blur=14, dy=5)
    surface.img.blit(spr, b.topleft)


def draw_icon(cv: gfx.Canvas, kind: str, area: pygame.Rect) -> None:
    """Small picture of a piece of evidence."""
    x, y, w, h = area
    cx, cy = area.center
    if kind in ("person_f", "person_m"):
        gfx.rect(cv, (255, 253, 247), area.inflate(6, 6))
        draw_portrait(cv, area, WITNESS_F if kind == "person_f" else WITNESS_M)
    elif kind == "key":
        steel = (150, 118, 54)
        gfx.circle(cv, steel, (x + 17, y + 18), 13, width=5)
        gfx.line(cv, steel, (x + 26, y + 27), (x + 46, y + 47), 5)
        gfx.line(cv, steel, (x + 38, y + 39), (x + 45, y + 33), 4)
        gfx.line(cv, steel, (x + 44, y + 45), (x + 51, y + 39), 4)
        gfx.rect(cv, RED, (x + 2, y + 36, 22, 18), border_radius=4)
    elif kind == "disk":
        for i in range(3):
            row = pygame.Rect(x + 2, y + 4 + i * 17, w - 4, 14)
            gfx.rect(cv, (62, 74, 92), row, border_radius=3)
            for k in range(3):
                gfx.circle(cv, (110, 210, 150) if k < 2 else (230, 120, 80), (row.x + 8 + k * 8, row.centery), 2)
            gfx.line(cv, (110, 124, 144), (row.right - 18, row.centery), (row.right - 6, row.centery), 2)
    elif kind == "letter":
        body = pygame.Rect(x, y + 10, w, h - 20)
        gfx.rect(cv, (226, 200, 154), body, border_radius=2)
        gfx.line(cv, (170, 138, 92), body.topleft, (cx, cy + 5), 1.6)
        gfx.line(cv, (170, 138, 92), body.topright, (cx, cy + 5), 1.6)
        gfx.circle(cv, RED, (cx, cy + 4), 7)
    elif kind == "house":
        gfx.rect(cv, (236, 206, 160), (x + 7, y + 24, w - 14, h - 28))
        gfx.polygon(cv, (178, 84, 60), [(x, y + 26), (cx, y + 3), (x + w, y + 26)])
        gfx.rect(cv, (110, 74, 52), (cx - 5, y + 36, 11, h - 40))
        gfx.rect(cv, (120, 176, 206), (x + 12, y + 31, 9, 9))
        gfx.rect(cv, (120, 176, 206), (x + w - 21, y + 31, 9, 9))
    else:
        for dx, color in ((6, (222, 212, 190)), (0, (255, 253, 247))):
            sheet = pygame.Rect(x + 5 + dx, y + 2 + dx, w - 16, h - 8)
            gfx.rect(cv, color, sheet)
            gfx.rect(cv, (186, 172, 142), sheet, width=1)
        for i in range(6):
            gfx.line(cv, (130, 134, 146), (x + 11, y + 11 + i * 6), (x + w - 17 - (i % 3) * 5, y + 11 + i * 6), 1.6)
        gfx.circle(cv, RED, (x + w - 20, y + h - 16), 6, width=2)


def draw_token(surface: gfx.Canvas, pos: Point, color: Color, hat: bool, pulse: float) -> None:
    """Round map marker: the hero (gold) or Voss (red, with her hat)."""
    ring = 13 + 7 * pulse
    gfx.circle(surface, (*color, max(0, int(120 * (1 - pulse)))), pos, round(ring), width=2)
    gfx.circle(surface, COLOR_BG_DARK, pos, 12)
    gfx.circle(surface, color, pos, 10)
    x, y = pos
    if hat:
        white = (255, 244, 236)
        gfx.polygon(surface, white, [(x - 4, y + 1), (x - 3, y - 5), (x + 3, y - 5), (x + 4, y + 1)])
        gfx.rect(surface, white, (x - 7, y + 1, 14, 2))
    else:
        gfx.circle(surface, COLOR_BG_DARK, (x, y - 3), 3)
        gfx.rect(surface, COLOR_BG_DARK, (x - 5, y + 1, 10, 5), border_radius=2)


def danger_edges(surface: gfx.Canvas, strength: float) -> None:
    """Red glow along the edges of the screen; only thin strips are blended, so it is cheap."""
    level = round(max(0.0, min(1.0, strength)) * 8)
    if level == 0:
        return
    w, h = surface.img.get_size()
    depth = surface.px(46)
    for side in range(4):
        key = ("danger", side, level)
        spr = surface.sprites.get(key)
        flat = side < 2
        if spr is None:
            spr = pygame.Surface((w, depth) if flat else (depth, h), pygame.SRCALPHA)
            for i in range(depth):
                k = 1 - i / depth
                line = i if side in (0, 2) else depth - 1 - i
                color = (206, 40, 36, int(150 * k * k * level / 8))
                spr.fill(color, (0, line, w, 1) if flat else (line, 0, 1, h))
            surface.sprites[key] = spr
        surface.img.blit(spr, ((0, 0), (0, h - depth), (0, 0), (w - depth, 0))[side])


def shake(surface: gfx.Canvas, power: float) -> None:
    """Move the finished picture a little."""
    if power <= 0.02:
        return
    rng = wear.seeded("shake", round(power, 3))
    dx, dy = (surface.px(rng.uniform(-9, 9) * power) for _ in range(2))
    surface.img.scroll(dx, dy)


def _fit_serif(fonts: FontBank, text: str, size: int, width: int):
    """Largest serif font (up to size) in which text fits width."""
    while size > 12 and fonts.get(size, serif=True).size(text)[0] > width:
        size -= 1
    return fonts.get(size, serif=True)


def _centered(cv: gfx.Canvas, img: gfx.Text, x: float, y: float) -> None:
    cv.blit(img, (x - img.get_width() / 2, y))


def draw_wanted_poster(
    surface: gfx.Canvas, fonts: FontBank, center: Point, angle: float, reward: str = "$50,000", size=(290, 400)
) -> None:
    """The hero's poster: menu, intro and cover."""

    def paint(cv: gfx.Canvas, big: FontBank) -> None:
        body = pygame.Rect(0, 0, *size)
        gfx.gradient(cv, body, PAPER_TOP, (224, 206, 168))
        wear.paper(cv, body, wear.seeded("poster"))
        gfx.rect(cv, INK, body.inflate(-18, -18), width=2)
        w = size[0]
        title = _fit_serif(big, "WANTED", 62, w - 44).render("WANTED", True, RED)
        _centered(cv, title, w / 2, 10)
        photo = pygame.Rect(w // 2 - 78, 96, 156, 172)
        draw_portrait(cv, photo, HERO, ((206, 200, 184), (170, 160, 140)))
        gfx.rect(cv, INK, photo.inflate(6, 6), width=2)
        line = _fit_serif(big, "HE DID NOT DO IT", 24, w - 50).render("HE DID NOT DO IT", True, INK)
        _centered(cv, line, w / 2, 280)
        wear.rough_line(cv, RED, (42, 298), (w - 42, 292), 4)
        _centered(cv, big.get(15, bold=True).render("REWARD", True, INK_SOFT), w / 2, 316)
        _centered(cv, big.get(38, serif=True).render(reward, True, INK), w / 2, 330)
        if size[1] > 430:
            _centered(cv, big.get(17).render("Last seen: at every airport", True, INK_SOFT), w / 2, 394)

    paper(surface, fonts, ("poster", reward), size, center, angle, paint)
    draw_pin(surface, (center[0] + math.sin(math.radians(angle)) * -size[1] * 0.47, center[1] - size[1] * 0.47))


def draw_photo_of_voss(surface: gfx.Canvas, fonts: FontBank, center: Point, angle: float, size=(210, 268)) -> None:
    """Instant photo with a handwritten-looking caption."""

    def paint(cv: gfx.Canvas, big: FontBank) -> None:
        body = pygame.Rect(0, 0, *size)
        gfx.gradient(cv, body, (252, 249, 240), (236, 230, 214))
        draw_voss(cv, pygame.Rect(13, 13, size[0] - 26, size[1] - 72))
        text = "She never sleeps"
        _centered(cv, _fit_serif(big, text, 20, size[0] - 24).render(text, True, INK), size[0] / 2, size[1] - 44)

    gfx.shadow(surface, pygame.Rect(center[0] - size[0] / 2, center[1] - size[1] / 2, *size), 4, 20, 10, 130)
    paper(surface, fonts, ("voss-photo",), size, center, angle, paint)


def draw_evidence_card(
    surface: gfx.Canvas, fonts: FontBank, lead, state: str, tag: str, flag_painter, country: str,
    center: Point, size: Tuple[int, int], angle: float,
) -> None:
    """Paper card on the board. state: open, found or burned; tag: a red warning."""

    def paint(cv: gfx.Canvas, big: FontBank) -> None:
        body = pygame.Rect(0, 0, *size)
        burned = state == "burned"
        gfx.gradient(cv, body, *(((132, 118, 104), (92, 80, 70)) if burned else (PAPER_TOP, PAPER_BOTTOM)))
        wear.paper(cv, body, wear.seeded("card", lead.country))
        w, h = size
        flag_painter(cv, pygame.Rect(12, 12, 24, 16))
        f_country = big.get(13, bold=True)
        cv.blit(f_country.render(country, True, INK_SOFT if not burned else INK), (43, 11))
        area = pygame.Rect(w - 68, 34, 54, 58)
        draw_icon(cv, lead.icon, area)
        f_name = big.get(17, serif=True)
        y = 35
        for line in wrap_text(lead.name, f_name, w - 92)[:2]:
            cv.blit(f_name.render(line, True, INK), (13, y))
            y += 21
        draw_text_wrapped(cv, lead.text, big.get(12), INK_SOFT if not burned else INK, pygame.Rect(13, y + 3, w - 90, 54), 3)
        f_bold = big.get(15, bold=True)
        if state == "open":
            cost = big.get(13).render(f"+{lead.days}d  •  -${lead.cost}", True, INK)
            cv.blit(cost, (13, h - 27))
        value = f_bold.render(f"PROOF +{lead.proof}", True, INK if burned else (32, 104, 74))
        cv.blit(value, (w - 13 - value.get_width(), h - 29))
        if tag and state == "open":
            f_tag = big.get(12, bold=True)
            t = f_tag.render(fit_text(tag, f_tag, w - 80), True, (255, 244, 236))
            box = pygame.Rect(w - t.get_width() - 22, 8, t.get_width() + 14, 20)
            gfx.rect(cv, RED, box, border_radius=3)
            cv.blit(t, (box.x + 7, box.centery - t.get_height() // 2))
        if burned:
            rng = wear.seeded("ash", lead.country)
            edge: List[Point] = [(0, 0)]
            for i in range(17):
                edge.append((w * i / 16, 6 + rng.uniform(0, 20)))
            edge.append((w, 0))
            pygame.draw.polygon(cv.img, (0, 0, 0, 0), [(cv.px(px), cv.px(py)) for px, py in edge])
            for p, q in zip(edge[1:-1], edge[2:-1]):
                gfx.line(cv, (24, 18, 16), p, q, 5)
        if state != "open":
            word, color = ("FOUND", (32, 124, 82)) if state == "found" else ("BURNED", (52, 24, 20))
            stamp = big.get(24, bold=True).render(word, True, color)
            sw, sh = stamp.get_width() + 22, 36

            def seal(sub: gfx.Canvas) -> None:
                sub.blit(stamp, (11, 18 - stamp.get_height() / 2))
                gfx.rect(sub, color, (1, 1, sw - 2, sh - 2), width=3, border_radius=5)

            gfx.rotated(cv, ("seal", word), (sw, sh), (w / 2 - 14, h - 40), 9, seal)

    gfx.shadow(surface, pygame.Rect(center[0] - size[0] / 2, center[1] - size[1] / 2, *size), 3, 8, 4, 110)
    paper(surface, fonts, ("card", lead.country, state, tr(tag)), size, center, angle, paint)


def draw_newspaper(
    surface: gfx.Canvas, fonts: FontBank, center: Point, angle: float, headline: str, story: str,
    facts: Sequence[str], date: str, won: bool, zoom_size: Tuple[int, int] = (560, 590),
) -> None:
    """Front page about how the run ended."""

    def paint(cv: gfx.Canvas, big: FontBank) -> None:
        w, h = zoom_size
        body = pygame.Rect(0, 0, w, h)
        gfx.gradient(cv, body, (244, 239, 226), (226, 218, 198))
        _centered(cv, _fit_serif(big, "THE BORDER TIMES", 40, w - 60).render("THE BORDER TIMES", True, INK), w / 2, 12)
        gfx.line(cv, INK, (24, 66), (w - 24, 66), 2)
        cv.blit(big.get(13).render(date, True, INK_SOFT), (26, 70))
        price = big.get(13).render("Price: one alibi", True, INK_SOFT)
        cv.blit(price, (w - 26 - price.get_width(), 70))
        gfx.line(cv, INK, (24, 92), (w - 24, 92), 1)
        size = 54
        while size > 24 and len(wrap_text(headline, big.get(size, serif=True), w - 56)) > 2:
            size -= 2
        f_head = big.get(size, serif=True)
        y = 98.0
        for line in wrap_text(headline, f_head, w - 56):
            _centered(cv, f_head.render(line, True, INK), w / 2, y)
            y += size * 1.2
        y += 16
        photo = pygame.Rect(28, round(y), 200, 220)
        if won:
            draw_portrait(cv, photo, HERO, ((214, 210, 196), (176, 168, 150)))
        else:
            draw_voss(cv, photo)
        gfx.rect(cv, INK, photo, width=2)
        x = photo.right + 20
        end = draw_text_wrapped(cv, story, big.get(18, serif=True), INK, pygame.Rect(x, round(y) - 4, w - x - 26, 130), 5)
        end += 8
        for fact in facts:
            gfx.rect(cv, RED, (x, end + 7, 6, 6))
            end = draw_text_wrapped(cv, fact, big.get(15), INK, pygame.Rect(x + 14, end, w - x - 40, 46), 3) + 3
        rng = wear.seeded("columns")
        top = max(photo.bottom, end) + 16
        for col in range(3):
            left = 28 + col * ((w - 56) / 3 + 4)
            width = (w - 56) / 3 - 14
            yy = float(top)
            while yy < h - 24:
                part = width * (rng.uniform(0.4, 0.8) if rng.random() < 0.16 else 1)
                gfx.rect(cv, (186, 178, 160), (left, yy, part, 4))
                yy += 10

    gfx.shadow(surface, pygame.Rect(center[0] - zoom_size[0] / 2, center[1] - zoom_size[1] / 2, *zoom_size), 4, 26, 12, 150)
    paper(surface, fonts, ("news", headline, story, tuple(facts), date), zoom_size, center, angle, paint)
