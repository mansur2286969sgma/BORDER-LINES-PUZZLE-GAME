"""Unit tests for the On the Run campaign."""

import os
import random
import re
import unittest

from game import i18n
from game.campaigns.fugitive import (
    ARRESTED,
    BORDER,
    COVER,
    EVENT,
    HEARING,
    HEARING_DAY,
    LOST_CASE,
    PLAYING,
    PROOF_NEEDED,
    SHOWDOWN,
    TOO_LATE,
    WON,
    FugitiveSession,
    Hunter,
)
from game.core.loader import load_game_database
from game.core.rules import RuleEngine
from game.systems.settings import GameSettings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")


class TestFugitive(unittest.TestCase):
    """Rules of one run."""

    @classmethod
    def setUpClass(cls) -> None:
        db = load_game_database(DATA_DIR)
        cls.engine = RuleEngine(db.countries, db.documents)
        i18n.load_translations(DATA_DIR)

    def run_with(self, seed: int = 1, **state) -> FugitiveSession:
        session = FugitiveSession(self.engine, DATA_DIR, seed)
        for name, value in state.items():
            setattr(session, name, value)
        return session

    def far_hunter(self) -> Hunter:
        """Voss is busy for a long time."""
        return Hunter("usa", "", 50, 50)

    def test_every_run_has_enough_proof_even_if_viktor_burns_two(self) -> None:
        for seed in range(80):
            session = self.run_with(seed)
            safe = [x.proof for c, x in session.leads.items() if c not in session.burn_day]
            self.assertGreaterEqual(sum(safe), PROOF_NEEDED)
            self.assertEqual(len(session.burn_day), 2)
            again = self.run_with(seed)
            self.assertEqual((list(session.leads), session.burn_day), (list(again.leads), again.burn_day))

    def test_voss_arrives_exactly_when_promised(self) -> None:
        for option in ("quiet", "hide"):
            session = self.run_with(money=5000)
            for _ in range(20):
                eta, day = session.eta(), session.day
                danger = next(o for o in session.local_options() if o.id == option).danger
                session.act(option)
                if session.pending == SHOWDOWN:
                    self.assertTrue(danger)
                    self.assertEqual(session.day, day + eta)
                    break
                self.assertFalse(danger)
                session.pending = ""
            self.assertEqual(session.pending, SHOWDOWN)

    def test_interrupted_work_pays_nothing(self) -> None:
        session = self.run_with(hunter=Hunter("germany", "kazakhstan", 2, 4))
        money = session.money
        self.assertFalse(session.act("work"))
        self.assertEqual((session.pending, session.money), (SHOWDOWN, money))

    def test_voss_misses_a_hero_who_left(self) -> None:
        session = self.run_with(money=2000, hunter=Hunter("germany", "kazakhstan", 1, 4))
        session.act("go", "turkey")
        self.assertNotEqual(session.pending, SHOWDOWN)
        self.assertEqual(session.near_miss, 1)
        self.assertEqual(session.hunter.at, "kazakhstan")

    def test_official_papers_leave_a_trace_and_take_time(self) -> None:
        session = self.run_with(money=2000, hunter=self.far_hunter())
        self.assertFalse(session.act("go", "usa"))
        self.assertTrue(session.act("visa", "usa"))
        self.assertEqual(session.hunter.dest, session.location)
        self.assertIsNone(session.permit_for("usa"))
        session.day = session.permits[0].ready_day
        self.assertIsNotNone(session.permit_for("usa"))

    def test_fake_visa_works_at_once_but_officers_always_ask(self) -> None:
        session = self.run_with(money=2000, hunter=self.far_hunter())
        self.assertTrue(session.act("shady", "usa"))
        self.assertEqual(session.pending, COVER)
        session.pending = ""
        self.assertEqual(session.border_risk("usa"), 100)
        session.act("go", "usa")
        self.assertEqual((session.pending, len(session.questions)), (BORDER, 3))
        answers = {q.options[q.answer] for q in session.questions}
        c = session.cover
        self.assertTrue(answers <= {c.name, str(c.born), c.city, c.job})
        session.resolve_border(False)
        self.assertEqual(session.location, session.home)
        self.assertIsNone(session.permit_for("usa"))

    def test_tip_sends_voss_away(self) -> None:
        session = self.run_with(money=2000, hunter=Hunter("germany", "kazakhstan", 3, 4))
        self.assertTrue(session.act("tip", "spain"))
        self.assertEqual(session.hunter.dest, "spain")
        self.assertGreater(session.eta(), 5)

    def test_schengen_has_no_inner_borders(self) -> None:
        session = self.run_with(money=2000, location="germany", heat=90, hunter=self.far_hunter())
        session.route = ["kazakhstan", "germany"]
        self.assertEqual(session.border_risk("france"), 0)
        self.assertTrue(session.act("go", "france"))
        self.assertEqual(session.location, "france")
        self.assertGreater(session.border_risk("uk"), 0)

    def test_showdown_second_failure_is_prison(self) -> None:
        session = self.run_with(pending=SHOWDOWN)
        session.resolve_showdown("run", False)
        self.assertEqual((session.status, session.fails), (PLAYING, 1))
        self.assertNotEqual(session.location, session.home)
        session.pending = SHOWDOWN
        session.resolve_showdown("run", False)
        self.assertEqual(session.status, ARRESTED)

    def test_court(self) -> None:
        for mistakes, spare, result in ((0, 0, WON), (1, 5, LOST_CASE), (1, 10, WON)):
            session = self.run_with(pending=HEARING)
            session.found = set(session.leads)
            extra = session.proof - PROOF_NEEDED - spare
            lead = next(iter(session.leads.values()))
            object.__setattr__(lead, "proof", lead.proof - extra)
            session.resolve_court(mistakes)
            self.assertEqual(session.status, result)

    def test_arriving_home_with_proof_starts_the_hearing(self) -> None:
        session = self.run_with(money=900, location="turkey", heat=0, hunter=self.far_hunter())
        session.route = ["kazakhstan", "turkey"]
        session.found = set(session.leads)
        session.act("go", session.home)
        self.assertEqual(session.pending, HEARING)
        self.assertEqual(len(session.questions), 3)

    def test_first_case_is_won_by_following_the_advice(self) -> None:
        steps, meetings = [], 0
        for seed in range(300):
            session = FugitiveSession(self.engine, DATA_DIR, seed, level=1)
            for step in range(60):
                if session.pending == BORDER:
                    session.resolve_border(True)
                elif session.pending == HEARING:
                    session.resolve_court(1)  # one mistake is forgiven
                elif session.pending == SHOWDOWN:
                    meetings += 1
                    session.resolve_showdown("run", True)
                else:
                    text, option, target = session.advice()
                    self.assert_russian(text)
                    self.assertTrue(session.act(option, target) or session.pending, (seed, text, option, target))
                if session.status != PLAYING:
                    break
            self.assertEqual(session.status, WON, session.log)
            steps.append(step)
        self.assertLess(max(steps), 25)
        self.assertLess(meetings, 60)

    def test_lessons_hide_what_is_not_explained_yet(self) -> None:
        first = FugitiveSession(self.engine, DATA_DIR, 1, level=1)
        self.assertEqual((len(first.active), len(first.leads)), (4, 3))
        self.assertEqual([o.id for o in first.local_options()], ["quiet"])
        self.assertEqual([o.id for o in first.travel_options("turkey")], ["go"])
        self.assertEqual(first.travel_options("usa"), [])
        second = FugitiveSession(self.engine, DATA_DIR, 1, level=2)
        self.assertEqual((second.burn_day, second._events), ({}, []))
        self.assertNotIn("tip", [o.id for o in second.travel_options("usa")])

    def test_other_endings(self) -> None:
        caught = self.run_with(heat=99, hunter=self.far_hunter())
        caught.act("work")
        self.assertEqual(caught.status, ARRESTED)
        self.assertFalse(caught.act("work"))
        late = self.run_with(day=HEARING_DAY - 1, hunter=self.far_hunter())
        late.act("quiet")
        self.assertEqual(late.status, TOO_LATE)

    def test_english_is_the_default_even_with_an_old_save(self) -> None:
        self.assertEqual(GameSettings.from_dict({"language": "ru"}).language, "en")
        saved = GameSettings(language="ru").to_dict()
        self.assertEqual(GameSettings.from_dict(saved).language, "ru")

    def assert_russian(self, text: str) -> None:
        self.assertIsNotNone(i18n.translate_ru(text), text)

    def test_random_games_always_end_and_are_translated(self) -> None:
        rng = random.Random(5)
        for seed in range(250):
            session = FugitiveSession(self.engine, DATA_DIR, seed, seed % 2 == 0, 1 + seed % 3)
            for _ in range(400):
                if session.pending == COVER:
                    self.assert_russian(session.cover.city)
                    self.assert_russian(session.cover.job)
                    session.pending = ""
                elif session.pending in (BORDER, HEARING):
                    for q in session.questions:
                        self.assert_russian(q.text)
                        self.assertEqual(len(set(q.options)), 3)
                        if q.text != "What is your name?":
                            for option in q.options:
                                if not option.isdigit():
                                    self.assert_russian(option)
                    if session.pending == BORDER:
                        session.resolve_border(rng.random() < 0.6)
                    else:
                        session.resolve_court(rng.randint(0, 3))
                elif session.pending == SHOWDOWN:
                    choice = rng.choice([c for c, ok in session.showdown_choices() if ok])
                    session.resolve_showdown(choice, rng.random() < 0.6)
                elif session.pending == EVENT:
                    options = [i for i in (0, 1) if session.event_choice_possible(i)]
                    self.assertTrue(options)
                    self.assert_russian(session.resolve_event(rng.choice(options)))
                else:
                    target = rng.choice(list(self.engine.countries))
                    options = session.local_options() + session.travel_options(target)
                    for option in options:
                        self.assert_russian(option.label)
                        if option.note:
                            self.assert_russian(option.note)
                    possible = [o.id for o in options if o.enabled]
                    self.assertTrue(possible, "the player can never be stuck")
                    session.act(rng.choice(possible), target)
                self.assertGreaterEqual(session.money, 0)
                if session.status != PLAYING:
                    break
            self.assertNotEqual(session.status, PLAYING)
            self.assertEqual(session.pending, "")
            for text in session.log:
                self.assert_russian(text)

    def test_all_events_are_translated(self) -> None:
        for event in self.run_with()._events:
            self.assert_russian(event["text"])
            for choice in event["choices"]:
                self.assert_russian(choice["label"])
                self.assert_russian(choice["result"])

    def test_screen_texts_are_translated(self) -> None:
        """Every sentence or CAPITAL label in the new screens has a Russian version."""
        for name in ("ui/screens/fugitive_screen.py", "ui/screens/chase_scenes.py", "ui/screens/menu.py", "ui/chase.py"):
            with open(os.path.join(ROOT, "game", name), encoding="utf-8") as f:
                code = re.sub(r'""".*?"""', "", f.read(), flags=re.S)
            for text in re.findall(r'(?<![f\w])"([A-Z][^"\n{}]*[a-zA-Z!?.\]])"', code):
                if " " in text or text.isupper():
                    if not text.startswith(("BORDER LINES", "RU /", "GAME_")) and text not in ("BORDER", "LINES"):
                        self.assert_russian(text)


if __name__ == "__main__":
    unittest.main()
