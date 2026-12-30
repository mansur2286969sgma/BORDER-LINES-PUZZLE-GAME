"""Full-screen moments of On the Run: false identity, officer's questions, Voss, events."""

import math
from typing import Callable, List, Sequence, Tuple, TYPE_CHECKING

import pygame

from game.campaigns.fugitive import BRIBE_COST, MERCY_PROOF, Cover, FugitiveSession, Question
from game.constants import (
    COLOR_ACCENT_BLUE,
    COLOR_ACCENT_GOLD,
    COLOR_ACCENT_ORANGE,
    COLOR_ACCENT_TEAL,
    COLOR_BG_DARK,
    COLOR_BG_PANEL_ALT,
    COLOR_BORDER,
    COLOR_DANGER,
    COLOR_DANGER_DARK,
    COLOR_SUCCESS,
    COLOR_SUCCESS_DARK,
    COLOR_TEXT_MAIN,
    COLOR_TEXT_MUTED,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from game.core.models import PortraitSpec
from game.ui import chase, gfx, wear
from game.ui.drawing import draw_backdrop, draw_flag, draw_portrait
from game.ui.effects import ParticleSystem
from game.ui.theme import draw_text_wrapped, wrap_text
from game.ui.widgets import Button, Panel

if TYPE_CHECKING:
    from game.app import Game

Done = Callable[..., None]


class Scene:
    """Something that takes over the screen until the player has answered."""

    full_screen = True

    def __init__(self, app: "Game", done: Done) -> None:
        self.app = app
        self.done = done
        self.buttons: List[Button] = []
        self.particles = ParticleSystem()
        self.time = 0.0
        self.shake = 0.0

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            index = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2}.get(event.key, -1)
            if event.key in (pygame.K_RETURN, pygame.K_SPACE) and len(self.buttons) == 1:
                index = 0
            if 0 <= index < len(self.buttons) and self.buttons[index].enabled:
                on_click = self.buttons[index].on_click
                if on_click:
                    on_click()
            return
        for button in list(self.buttons):
            if button.handle_event(event):
                return

    def update(self, dt: float) -> None:
        self.time += dt
        self.shake = max(0.0, self.shake - dt * 2.5)
        self.particles.update(dt)
        for button in self.buttons:
            button.update(dt)

    def draw(self, surface: gfx.Canvas) -> None:
        raise NotImplementedError


class CoverScene(Scene):
    """The false identity is shown once."""

    full_screen = False

    def __init__(self, app: "Game", done: Done, cover: Cover) -> None:
        super().__init__(app, done)
        self.cover = cover
        self.buttons = [
            Button(pygame.Rect(SCREEN_WIDTH // 2 - 160, 560, 320, 52), "GOT IT, BURN THE NOTE", self._burn, COLOR_DANGER_DARK)
        ]

    def _burn(self) -> None:
        self.app.audio.play("page")
        self.done()

    def draw(self, surface: gfx.Canvas) -> None:
        surface.dim(214)
        fonts, cx = self.app.fonts, SCREEN_WIDTH // 2
        title = fonts.get(34, serif=True).render("MEMORIZE THIS", True, COLOR_ACCENT_GOLD)
        surface.blit(title, (cx - title.get_width() // 2, 96))
        sub = fonts.get(17).render("At the border they will ask. You will not see this again.", True, COLOR_TEXT_MAIN)
        surface.blit(sub, (cx - sub.get_width() // 2, 146))
        cover = self.cover
        size = (560, 320)

        def paint(cv: gfx.Canvas, big) -> None:
            body = pygame.Rect(0, 0, *size)
            gfx.gradient(cv, body, chase.PAPER_TOP, chase.PAPER_BOTTOM, radius=10)
            wear.paper(cv, body, wear.seeded("cover", cover.name))
            gfx.rect(cv, (126, 44, 48), (0, 0, size[0], 40), border_top_left_radius=10, border_top_right_radius=10,
                     border_bottom_left_radius=0, border_bottom_right_radius=0)
            cv.blit(big.get(17, bold=True).render("YOUR NEW IDENTITY", True, (255, 246, 232)), (20, 9))
            draw_portrait(cv, pygame.Rect(24, 62, 160, 190), chase.HERO)
            rows = (("Name", cover.name), ("Born", str(cover.born)), ("Lives in", cover.city), ("Job", cover.job))
            for i, (label, value) in enumerate(rows):
                y = 56 + i * 52
                cv.blit(big.get(13).render(label, True, chase.INK_SOFT), (210, y))
                font = big.get(26, serif=True)
                if font.size(value)[0] > 330:
                    font = big.get(20, serif=True)
                cv.blit(font.render(value, True, chase.INK), (210, y + 13))
            wear.signature(cv, pygame.Rect(40, 268, 110, 30), wear.seeded(cover.name))

        gfx.shadow(surface, pygame.Rect(cx - 280, 200, 560, 320), 10, 24, 12, 150)
        chase.paper(surface, fonts, ("cover", cover), size, (cx, 360), 1.5, paint)
        for button in self.buttons:
            button.draw(surface, fonts)


class QuestionsScene(Scene):
    """An officer or a judge asks, the clock ticks, three answers to choose from."""

    def __init__(
        self, app: "Game", done: Done, questions: Sequence[Question], mistakes_allowed: int, seconds: float,
        place: str, country_id: str, portrait: PortraitSpec, court: bool = False,
    ) -> None:
        super().__init__(app, done)
        self.questions = list(questions)
        self.allowed = mistakes_allowed
        self.seconds = seconds
        self.place = place
        self.country_id = country_id
        self.portrait = portrait
        self.court = court
        self.index = 0
        self.mistakes = 0
        self.left = seconds
        self.chosen = -2  # -2 = waiting for an answer, -1 = no answer in time
        self.pause = 0.0
        self.finished = False
        self.beat = 0.0
        self._ask()

    @property
    def question(self) -> Question:
        return self.questions[self.index]

    def _ask(self) -> None:
        self.left = self.seconds
        self.chosen = -2
        self.buttons = [
            Button(
                pygame.Rect(560, 374 + i * 78, 620, 64), text, lambda i=i: self._answer(i), COLOR_BG_PANEL_ALT
            )
            for i, text in enumerate(self.question.options)
        ]

    def _answer(self, index: int) -> None:
        if self.chosen != -2 or self.finished:
            return
        self.chosen = index
        right = index == self.question.answer
        self.buttons[self.question.answer].bg_color = COLOR_SUCCESS_DARK
        if right:
            self.app.audio.play("coin")
        else:
            self.mistakes += 1
            self.shake = 1.0
            self.app.audio.play("error")
            if index >= 0:
                self.buttons[index].bg_color = COLOR_DANGER_DARK
        self.pause = 0.75 if right else 1.35

    def update(self, dt: float) -> None:
        super().update(dt)
        if self.finished:
            self.pause -= dt
            if self.pause <= 0:
                self.done(self.mistakes)
            return
        if self.chosen != -2:
            self.pause -= dt
            if self.pause <= 0:
                self._next()
            return
        if self.time < 0.35:
            return
        self.left -= dt
        self.beat -= dt
        if self.left < self.seconds * 0.45 and self.beat <= 0:
            self.beat = 0.8
            self.app.audio.play("heartbeat")
        if self.left <= 0:
            self._answer(-1)

    def _next(self) -> None:
        failed = not self.court and self.mistakes > self.allowed
        if failed or self.index + 1 >= len(self.questions):
            self.finished = True
            self.pause = 1.1
            if self.court:
                self.app.audio.play("stamp")
                return
            self.app.audio.play("error" if failed else "stamp")
            self.particles.spawn_stamp_sparks(870, 236, "DENIED" if failed else "WELCOME", not failed)
            self.shake = 0.6
            return
        self.index += 1
        self._ask()

    def draw(self, surface: gfx.Canvas) -> None:
        fonts = self.app.fonts
        draw_backdrop(surface)
        self._draw_booth(surface)
        # Speech bubble
        bubble = pygame.Rect(560, 150, 620, 170)
        gfx.shadow(surface, bubble, 14, 16, 6)
        gfx.polygon(surface, (250, 243, 224), [(566, 232), (528, 262), (566, 266)])
        gfx.rect(surface, (250, 243, 224), bubble, border_radius=14)
        text_w = bubble.width - 56
        if self.question.photo and not self.finished:
            photo = pygame.Rect(bubble.right - 128, bubble.y + 18, 104, 130)
            gfx.rect(surface, (255, 253, 247), photo.inflate(12, 12))
            draw_portrait(surface, photo, chase.VIKTOR)
            text_w -= 120
        stamped = self.finished and not self.court  # the stamp takes the place of the question
        count = fonts.get(14, bold=True).render(
            f"QUESTION {self.index + 1} OF {len(self.questions)}", True, chase.INK_SOFT
        )
        if not stamped:
            surface.blit(count, (bubble.x + 28, bubble.y + 16))
        font = fonts.get(28, serif=True)
        lines = wrap_text(self.question.text, font, text_w)
        if len(lines) > 3:
            font = fonts.get(22, serif=True)
        text = "" if stamped else self.question.text
        draw_text_wrapped(surface, text, font, chase.INK, pygame.Rect(bubble.x + 28, bubble.y + 44, text_w, 116))
        # Clock
        track = pygame.Rect(560, 340, 620, 12)
        part = max(0.0, self.left / self.seconds)
        color = COLOR_SUCCESS if part > 0.55 else COLOR_ACCENT_ORANGE if part > 0.28 else COLOR_DANGER
        gfx.rect(surface, COLOR_BG_DARK, track, border_radius=6)
        if part > 0.02:
            gfx.rect(surface, color, pygame.Rect(track.x, track.y, max(12, round(track.width * part)), 12), border_radius=6)
        for button in self.buttons:
            button.draw(surface, fonts)
        self._draw_mistakes(surface)
        if part < 0.45 and self.chosen == -2:
            chase.danger_edges(surface, 0.5 + 0.5 * math.sin(self.time * 8))
        self.particles.draw(surface, fonts.get(34, bold=True))
        chase.shake(surface, self.shake)

    def _draw_booth(self, surface: gfx.Canvas) -> None:
        fonts = self.app.fonts
        booth = pygame.Rect(96, 120, 400, 500)
        gfx.shadow(surface, booth, 14, 24, 10)
        wood = ((96, 62, 44), (66, 42, 32)) if self.court else ((52, 74, 100), (32, 48, 70))
        gfx.gradient(surface, booth, *wood, radius=14)
        window = pygame.Rect(130, 186, 332, 330)
        lean = 3 * math.sin(self.time * 1.7)
        draw_portrait(surface, window, self.portrait, ((206, 218, 228), (150, 166, 182)))
        desk = pygame.Rect(80, 520, 432, 100)
        gfx.gradient(surface, desk, (122, 86, 58), (84, 56, 40), radius=8)
        if self.court:  # the hammer
            gfx.line(surface, (150, 98, 60), (372, 507), (470, 516), 8)
            gfx.rect(surface, (176, 118, 74), (344, 490 + lean * 0.4, 40, 32), border_radius=6)
        else:
            flag = self.app.db.countries[self.country_id].flag
            draw_flag(surface, pygame.Rect(118, 137, 42, 28), flag)
        plate = fonts.get(18, bold=True).render(self.place, True, COLOR_ACCENT_GOLD)
        x = 130 if self.court else 174
        surface.blit(plate, (x, 151 - plate.get_height() // 2))
        note = "Wrong answers weaken your case." if self.court else "Answer fast. Do not blink."
        text = fonts.get(16).render(note, True, COLOR_TEXT_MAIN)
        surface.blit(text, (desk.centerx - text.get_width() // 2, desk.centery - text.get_height() // 2))

    def _draw_mistakes(self, surface: gfx.Canvas) -> None:
        slots = len(self.questions) if self.court else self.allowed + 1
        label = self.app.fonts.get(15, bold=True).render("MISTAKES", True, COLOR_TEXT_MUTED)
        surface.blit(label, (560, 622))
        x = 572 + label.get_width()
        for i in range(slots):
            box = pygame.Rect(x + i * 32, 620, 24, 24)
            gfx.rect(surface, COLOR_BG_DARK, box, border_radius=5)
            gfx.rect(surface, COLOR_DANGER if i < self.mistakes else COLOR_BORDER, box, width=2, border_radius=5)
            if i < self.mistakes:
                gfx.line(surface, COLOR_DANGER, (box.x + 6, box.y + 6), (box.right - 6, box.bottom - 6), 3)
                gfx.line(surface, COLOR_DANGER, (box.right - 6, box.y + 6), (box.x + 6, box.bottom - 6), 3)


class ShowdownScene(Scene):
    """Voss is here: run, pay the driver, or show her the proof."""

    TITLE = "VOSS FOUND YOU"
    LINES = ("Going somewhere?", "Nice hat. Mine is better.", "You are hard to find. Not that hard.")

    def __init__(self, app: "Game", done: Done, session: FugitiveSession) -> None:
        super().__init__(app, done)
        self.session = session
        self.line = self.LINES[(session.day + session.escapes) % len(self.LINES)]
        self.running = False
        self.result = ""
        self.pause = 0.0
        self.pos = 0.0
        self.speed = 1.05 + session.heat * 0.006
        zone = session.run_zone()
        start = wear.seeded("zone", session.day, session.money).uniform(0.25, 0.95 - zone)
        self.zone = (start, start + zone)
        self.shake = 1.0
        possible = dict(session.showdown_choices())
        texts = (
            ("run", "RUN", "Stop the marker in the green zone", COLOR_ACCENT_BLUE),
            ("bribe", "TAXI! DRIVE!", f"Pay the driver ${BRIBE_COST}", COLOR_ACCENT_TEAL),
            (
                "proof", "SHOW HER THE PROOF",
                "You already did." if session.mercy_used else f"She may believe you: needs {MERCY_PROOF} proof",
                COLOR_ACCENT_GOLD,
            ),
        )
        for i, (cid, label, sub, color) in enumerate(texts):
            button = Button(
                pygame.Rect(560, 330 + i * 84, 560, 68), label, lambda c=cid: self._choose(c), color,
                subtitle=sub, enabled=possible[cid],
            )
            if cid == "proof":
                button.text_color = (40, 32, 24)
            self.buttons.append(button)

    def _choose(self, choice: str) -> None:
        if self.result or self.running:
            return
        if choice == "run":
            self.app.audio.play("whoosh")
            self.running = True
            self.time = 0.0
            self.buttons = [
                Button(pygame.Rect(680, 520, 320, 70), "JUMP!  [Space]", self._stop, COLOR_DANGER_DARK)
            ]
            return
        self._finish(choice, True, "SHE BLINKS" if choice == "proof" else "DRIVE!")

    def _stop(self) -> None:
        if self.result or self.time < 0.25:
            return
        ok = self.zone[0] <= self.pos <= self.zone[1]
        self._finish("run", ok, "GONE!" if ok else "SHE GOT YOUR BAG")

    def _finish(self, choice: str, ok: bool, word: str) -> None:
        self.result = choice
        self.success = ok
        self.pause = 1.15
        self.buttons = []
        self.shake = 1.0
        self.app.audio.play("success" if ok else "error")
        self.particles.spawn_stamp_sparks(840, 250, word, ok)

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.running and not self.result:
            # A click anywhere counts: there is no time to aim at a button
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._stop()
                return
        super().handle_event(event)

    def update(self, dt: float) -> None:
        super().update(dt)
        if self.result:
            self.pause -= dt
            if self.pause <= 0:
                self.done(self.result, self.success)
        elif self.running:
            phase = (self.time * self.speed) % 2.0
            self.pos = phase if phase <= 1.0 else 2.0 - phase

    def draw(self, surface: gfx.Canvas) -> None:
        fonts = self.app.fonts
        gfx.gradient(surface, pygame.Rect(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (74, 22, 30), (22, 12, 22))
        frame = pygame.Rect(110, 120, 380, 470)
        gfx.shadow(surface, frame, 10, 28, 10)
        chase.draw_voss(surface, frame)
        name = fonts.get(22, bold=True).render("INSPECTOR VOSS", True, COLOR_ACCENT_GOLD)
        surface.blit(name, (frame.centerx - name.get_width() // 2, frame.bottom + 14))
        title = fonts.get(46, serif=True).render(self.TITLE, True, (255, 120, 104))
        surface.blit(title, (560, 128))
        says = fonts.get(24, serif=True).render(f"«{self._tr(self.line)}»", True, COLOR_TEXT_MAIN)
        surface.blit(says, (562, 200))
        if self.session.fails and not self.running and not self.result:
            warn = fonts.get(17, bold=True).render("You lost your bag last time. One more slip is prison.", True, COLOR_ACCENT_ORANGE)
            surface.blit(warn, (562, 262))
        if self.running:
            self._draw_bar(surface)
        for button in self.buttons:
            button.draw(surface, fonts)
        chase.danger_edges(surface, 0.6 + 0.4 * math.sin(self.time * 7))
        self.particles.draw(surface, fonts.get(34, bold=True))
        chase.shake(surface, self.shake)

    @staticmethod
    def _tr(text: str) -> str:
        from game.i18n import tr

        return tr(text)

    def _draw_bar(self, surface: gfx.Canvas) -> None:
        bar = pygame.Rect(560, 400, 560, 48)
        gfx.rect(surface, (30, 14, 20), bar, border_radius=10)
        a, b = self.zone
        green = pygame.Rect(bar.x + round(a * bar.width), bar.y + 4, round((b - a) * bar.width), bar.height - 8)
        gfx.rect(surface, COLOR_SUCCESS, green, border_radius=6)
        gfx.rect(surface, (150, 70, 70), bar, width=2, border_radius=10)
        x = bar.x + 6 + self.pos * (bar.width - 12)
        gfx.rect(surface, (255, 250, 240), (x - 4, bar.y - 12, 8, bar.height + 24), border_radius=4)


class ColdOpenScene(ShowdownScene):
    """The very first seconds of the game: act first, explanations later. It cannot be lost."""

    TITLE = "SHE IS AT YOUR DOOR"
    LINES = ("Open up. I know you are there.",)

    def __init__(self, app: "Game", done: Done, session: FugitiveSession) -> None:
        super().__init__(app, done, session)
        self.running = True
        self.speed = 0.75
        self.zone = (0.52, 0.84)
        self.missed = False
        self.buttons = [Button(pygame.Rect(680, 520, 320, 70), "JUMP!  [Space]", self._stop, COLOR_DANGER_DARK)]

    def _stop(self) -> None:
        if self.result or self.time < 0.3:
            return
        if self.zone[0] <= self.pos <= self.zone[1]:
            self._finish("run", True, "GONE!")
            return
        self.missed = True
        self.shake = 0.8
        self.app.audio.play("error")

    def draw(self, surface: gfx.Canvas) -> None:
        super().draw(surface)
        if self.result:
            return
        text = "Not yet! Wait for the green zone." if self.missed else "Click when the marker is in the green zone!"
        img = self.app.fonts.get(20, bold=True).render(text, True, COLOR_ACCENT_GOLD)
        surface.blit(img, (840 - img.get_width() // 2, 336))


class EventScene(Scene):
    """A short story with two answers."""

    full_screen = False

    def __init__(self, app: "Game", done: Done, session: FugitiveSession) -> None:
        super().__init__(app, done)
        self.session = session
        self.text = session.event["text"]
        self.answered = False
        for i, choice in enumerate(session.event["choices"]):
            self.buttons.append(
                Button(
                    pygame.Rect(SCREEN_WIDTH // 2 - 270 + i * 276, 440, 264, 62), choice["label"],
                    lambda i=i: self._answer(i), (COLOR_ACCENT_BLUE, COLOR_BG_PANEL_ALT)[i],
                    subtitle=self._price(choice), enabled=session.event_choice_possible(i),
                )
            )

    @staticmethod
    def _price(choice: dict) -> str:
        parts = []
        if choice.get("days"):
            parts.append(f"+{choice['days']}d")
        if choice.get("money"):
            parts.append(f"+${choice['money']}" if choice["money"] > 0 else f"-${-choice['money']}")
        return "  •  ".join(parts) or "What could go wrong?"

    def _answer(self, index: int) -> None:
        if self.answered:
            return
        choice = self.session.event["choices"][index]
        self.app.audio.play("page")
        self.text = self.session.resolve_event(index)
        self.answered = True
        heat = choice.get("heat", 0)
        extra = f"wanted +{heat}" if heat > 0 else f"wanted {heat}" if heat < 0 else ""
        self.buttons = [
            Button(pygame.Rect(SCREEN_WIDTH // 2 - 130, 440, 260, 56), "CONTINUE", self.done, COLOR_SUCCESS_DARK, subtitle=extra)
        ]

    def draw(self, surface: gfx.Canvas) -> None:
        surface.dim(170)
        fonts = self.app.fonts
        box = pygame.Rect(SCREEN_WIDTH // 2 - 310, 212, 620, 316)
        Panel(box, title="ON THE ROAD").draw(surface, fonts)
        font = fonts.get(27, serif=True)
        lines = wrap_text(self.text, font, 540)
        y = 346 - len(lines) * 19
        for line in lines:
            img = font.render(line, True, COLOR_TEXT_MAIN)
            surface.blit(img, (SCREEN_WIDTH // 2 - img.get_width() // 2, y))
            y += 38
        for button in self.buttons:
            button.draw(surface, fonts)
