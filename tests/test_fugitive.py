"""Unit tests for the On the Run campaign."""

import os
import random
import unittest

from game import i18n
from game.campaigns.fugitive import (
    ARRESTED,
    HEARING_DAY,
    PLAYING,
    PROOF_NEEDED,
    TOO_LATE,
    WON,
    FugitiveSession,
)
from game.core.loader import load_game_database
from game.core.rules import RuleEngine
from game.systems.settings import GameSettings

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


class TestFugitive(unittest.TestCase):
    """Rules of one run."""

    @classmethod
    def setUpClass(cls) -> None:
        db = load_game_database(DATA_DIR)
        cls.engine = RuleEngine(db.countries, db.documents)

    def run_with(self, seed: int = 1, **state) -> FugitiveSession:
        session = FugitiveSession(self.engine, DATA_DIR, seed)
        for name, value in state.items():
            setattr(session, name, value)
        return session

    def test_every_run_has_enough_proof(self) -> None:
        for seed in range(50):
            session = self.run_with(seed)
            self.assertGreaterEqual(sum(lead.proof for lead in session.leads.values()), PROOF_NEEDED)
            self.assertEqual(list(session.leads), list(self.run_with(seed).leads))

    def test_official_visa_leaves_a_trace_and_shady_one_is_risky(self) -> None:
        honest, shady = self.run_with(money=2000), self.run_with(money=2000)
        before = honest.heat
        self.assertFalse(honest.act("go", "usa"))
        self.assertTrue(honest.act("visa", "usa"))
        self.assertGreater(honest.heat, before)
        self.assertTrue(shady.act("shady", "usa"))
        self.assertLess(shady.heat, honest.heat)
        self.assertGreater(shady.border_risk("usa"), honest.border_risk("usa"))

    def test_english_is_the_default_even_with_an_old_save(self) -> None:
        self.assertEqual(GameSettings.from_dict({"language": "ru"}).language, "en")
        saved = GameSettings(language="ru").to_dict()
        self.assertEqual(GameSettings.from_dict(saved).language, "ru")

    def test_schengen_has_no_inner_borders(self) -> None:
        session = self.run_with(money=2000, location="germany", heat=90)
        self.assertEqual(session.border_risk("france"), 0)
        self.assertTrue(session.act("go", "france"))
        self.assertGreater(session.border_risk("uk"), 0)

    def test_staying_too_long_attracts_attention(self) -> None:
        session = self.run_with(location="turkey")
        first = next(o for o in session.local_options() if o.id == "quiet").heat
        session.days_here = 30
        self.assertGreater(next(o for o in session.local_options() if o.id == "quiet").heat, first)

    def test_endings(self) -> None:
        win = self.run_with(location="turkey", heat=0, money=500)
        win.found = set(win.leads)
        self.assertTrue(win.act("go", win.home))
        self.assertEqual(win.status, WON)
        caught = self.run_with(heat=99)
        caught.act("work")
        self.assertEqual(caught.status, ARRESTED)
        self.assertFalse(caught.act("work"))
        late = self.run_with(location="turkey", day=HEARING_DAY - 1)
        late.act("quiet")
        self.assertEqual(late.status, TOO_LATE)

    def test_random_games_always_end_and_are_translated(self) -> None:
        i18n.load_translations(DATA_DIR)
        rng = random.Random(5)
        for seed in range(150):
            session = self.run_with(seed)
            for _ in range(300):
                target = rng.choice(list(self.engine.countries))
                options = session.local_options() + session.travel_options(target)
                for option in options:
                    self.assertIsNotNone(i18n.translate_ru(option.label), option.label)
                possible = [o.id for o in options if o.enabled]
                self.assertTrue(possible, "the player can never be stuck")
                session.act(rng.choice(possible), target)
                self.assertGreaterEqual(session.money, 0)
                if session.status != PLAYING:
                    break
            self.assertNotEqual(session.status, PLAYING)
            for text in session.log:
                self.assertIsNotNone(i18n.translate_ru(text), text)


if __name__ == "__main__":
    unittest.main()
