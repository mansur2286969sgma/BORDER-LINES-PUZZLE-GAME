"""Cover, banner and loading picture for itch.io, drawn with the art of the game itself.

python tools/make_itch_art.py  ->  docs/itch/cover.gif, cover.png, banner.png, logo.png, web/
The animated cover needs ffmpeg.
"""

import math
import os
import shutil
import subprocess
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from game.ui import chase, gfx  # noqa: E402
from game.ui.drawing import draw_land  # noqa: E402
from game.ui.theme import FontBank  # noqa: E402

OUT = os.path.join(ROOT, "docs", "itch")
FRAMES, FPS = 30, 15


def canvas(w: int, h: int, scale: float) -> gfx.Canvas:
    """A canvas of any proportions (the game itself is always 16:9)."""
    cv = gfx.Canvas.__new__(gfx.Canvas)
    cv.scale, cv.sprites, cv.offset = scale, {}, (0, 0)
    cv.img = pygame.Surface((round(w * scale), round(h * scale)))
    cv.get_size = lambda: (w, h)  # type: ignore[method-assign]
    return cv


def text(cv: gfx.Canvas, fonts: FontBank, words: str, size: int, color, x: float, y: float, center: bool = True) -> None:
    font = fonts.get(size, serif=True)
    for dx, col in ((2, (8, 12, 22)), (0, color)):
        img = font.render(words, True, col)
        cv.blit(img, (x - (img.get_width() / 2 if center else 0) + dx, y + dx))


def cover(cv: gfx.Canvas, fonts: FontBank, t: float) -> None:
    """One frame of the 630x500 cover; t runs from 0 to 1 and loops."""
    beat = max(0.0, math.sin(t * math.tau * 2)) ** 3
    gfx.gradient(cv, pygame.Rect(0, 0, 630, 500), (60, 26, 38), (18, 20, 36))
    draw_land(cv, pygame.Rect(-60, 90, 760, 400), (74, 44, 58))
    # Two faces and the logo: this has to be readable at the size of a stamp
    chase.draw_wanted_poster(cv, fonts, (150, 398), 4.0, size=(252, 400))
    chase.draw_photo_of_voss(cv, fonts, (474, 236), -5.0, size=(290, 380))
    chase.draw_logo(cv, fonts, (24, 8), 292)
    days = 3 - min(2, int(t * 3))
    box = pygame.Rect(240, 418, 376, 68)
    grow = round(4 * beat)
    gfx.rect(cv, (176, 36, 36), box.inflate(grow, grow), border_radius=9)
    label = f"SHE IS HERE IN {days} DAY{'S' if days > 1 else ''}"
    img = fonts.get(28, bold=True).render(label, True, (255, 246, 236))
    cv.blit(img, (box.centerx - img.get_width() / 2, box.centery - img.get_height() / 2))
    chase.danger_edges(cv, 0.35 + 0.65 * beat)


def main() -> None:
    pygame.init()
    pygame.display.set_mode((64, 64))
    os.makedirs(OUT, exist_ok=True)
    fonts = FontBank()

    fonts.set_render_scale(2)
    cv = canvas(630, 500, 2)
    cover(cv, fonts, 0.8)
    pygame.image.save(cv.img, os.path.join(OUT, "cover.png"))

    if shutil.which("ffmpeg"):
        fonts.set_render_scale(1)
        cv = canvas(630, 500, 1)
        with tempfile.TemporaryDirectory() as tmp:
            for i in range(FRAMES):
                cover(cv, fonts, i / FRAMES)
                pygame.image.save(cv.img, os.path.join(tmp, f"{i:03}.png"))
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "%03d.png"),
                 "-vf", "split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                 os.path.join(OUT, "cover.gif")],
                check=True,
            )

    fonts.set_render_scale(2)
    cv = canvas(960, 260, 2)
    gfx.gradient(cv, pygame.Rect(0, 0, 960, 260), (60, 26, 38), (18, 20, 36))
    draw_land(cv, pygame.Rect(200, -60, 800, 420), (74, 44, 58))
    chase.draw_photo_of_voss(cv, fonts, (820, 136), -6.0, size=(176, 218))
    chase.draw_logo(cv, fonts, (60, 6), 350)
    text(cv, fonts, "You have a fake passport. She has your photo.", 25, (245, 241, 231), 60, 208, center=False)
    pygame.image.save(cv.img, os.path.join(OUT, "banner.png"))

    fonts.set_render_scale(1)
    cv = canvas(1280, 720, 1)
    gfx.gradient(cv, pygame.Rect(0, 0, 1280, 720), (60, 26, 38), (18, 20, 36))
    draw_land(cv, pygame.Rect(0, 60, 1280, 660), (74, 44, 58))
    chase.draw_wanted_poster(cv, fonts, (220, 390), 6.0, size=(330, 455))
    chase.draw_photo_of_voss(cv, fonts, (1070, 380), -6.0, size=(310, 390))
    pygame.image.save(cv.img, os.path.join(ROOT, "web", "loading.jpg"))

    fonts.set_render_scale(2)
    cv = canvas(440, 232, 2)
    cv.img = pygame.Surface(cv.img.get_size(), pygame.SRCALPHA)
    chase.draw_logo(cv, fonts, (14, 8), 400)
    pygame.image.save(cv.img, os.path.join(ROOT, "web", "logo.png"))
    pygame.image.save(cv.img, os.path.join(OUT, "logo.png"))

    cv = canvas(64, 64, 1)
    cv.img = pygame.Surface((64, 64), pygame.SRCALPHA)
    gfx.circle(cv, (240, 190, 92), (32, 32), 31)
    chase.draw_hat(cv, (32, 34), 58)
    pygame.image.save(cv.img, os.path.join(ROOT, "web", "favicon.png"))


if __name__ == "__main__":
    main()
