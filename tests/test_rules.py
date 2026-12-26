"""Unit tests for the rules engine, JSON loader, level solver and border-officer generator."""

import os
import tempfile
import json
import unittest

from game.campaigns.consul import ConsulSession
from game.campaigns.traveler import TravelerSession, find_winning_action_sequence
from game.constants import (
    DECISION_APPROVE,
    DECISION_DENY,
    DECISION_REQUEST_DOC,
    REASON_EXPIRED,
    REASON_INSUFFICIENT_COVERAGE,
    REASON_INSUFFICIENT_VALIDITY,
    REASON_MISSING_DOC,
    REASON_MISSING_STAMP,
    REASON_WRONG_AUTH,
    REASON_WRONG_COUNTRY,
    REASON_WRONG_NAME,
)
from game.core.generator import ApplicantGenerator
from game.core.loader import DataLoadError, load_countries, load_game_database
from game.core.models import DocumentInstance, TravelerState
from game.core.rules import RuleEngine
from game import i18n


def make_state(name, origin, destination, docs, day=10, transit=None):
    """Build a TravelerState with a generous deadline/budget for border checks."""
    return TravelerState(
        name=name,
        origin=origin,
        destination=destination,
        current_day=day,
        deadline_day=day + 100,
        budget=500,
        declared_bank_balance=5000,
        transit_countries=list(transit or []),
        documents=docs,
    )


def doc(doc_type, name, nat, target="", expiry=900, stamped=True, **extra):
    """Shortcut for a DocumentInstance issued on Day 1."""
    return DocumentInstance(doc_type, name, nat, target, 1, expiry, stamped, dict(extra))


class TestBorderLinesCore(unittest.TestCase):
    """Core rules, real-world entry matrix, campaigns and level solvability."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cls.db = load_game_database(os.path.join(cls.project_root, "data"))
        cls.engine = RuleEngine(cls.db.countries, cls.db.documents)

    # ------------------------------------------------------------------ data

    def test_database_contents(self) -> None:
        """12 real countries, all required ones present, 7 levels and 6 shifts."""
        for cid in ("kazakhstan", "usa", "china", "japan", "germany", "france", "italy", "spain"):
            self.assertIn(cid, self.db.countries)
        self.assertEqual(len(self.db.countries), 12)
        self.assertEqual(len(self.db.traveler_levels), 7)
        self.assertEqual(len(self.db.consul_shifts), 6)

    def test_loader_rejects_malformed_json_with_clear_error(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            tmp.write("{ broken json ")
            tmp_path = tmp.name
        try:
            with self.assertRaises(DataLoadError):
                load_countries(tmp_path)
        finally:
            os.remove(tmp_path)

    def test_entry_matrix_spot_checks(self) -> None:
        """Simplified real rules for Kazakhstan citizens and a few others (checked Dec 2026)."""
        e = self.engine.entry_type
        self.assertEqual(e("kazakhstan", "china"), "visa_free")
        self.assertEqual(e("kazakhstan", "turkey"), "visa_free")
        self.assertEqual(e("kazakhstan", "uae"), "visa_free")
        self.assertEqual(e("kazakhstan", "south_korea"), "eta")
        for dest in ("usa", "uk", "japan", "germany", "france", "italy", "spain"):
            self.assertEqual(e("kazakhstan", dest), "visa_required", dest)
        self.assertEqual(e("japan", "usa"), "eta")
        self.assertEqual(e("germany", "uk"), "eta")
        self.assertEqual(e("usa", "china"), "visa_required")
        self.assertEqual(e("uk", "china"), "visa_free")
        self.assertEqual(e("usa", "germany"), "visa_free")
        self.assertEqual(e("france", "italy"), "visa_free")  # same Schengen zone
        self.assertEqual(e("china", "turkey"), "visa_free")
        for origin in self.db.countries:
            if origin != "kazakhstan":
                self.assertEqual(e(origin, "kazakhstan"), "visa_free", origin)

    def test_japan_visa_is_free_for_kazakhstan(self) -> None:
        self.assertEqual(self.engine.doc_cost("visa", "japan", "kazakhstan"), 0)
        self.assertGreater(self.engine.doc_cost("visa", "japan", "china"), 0)

    # ----------------------------------------------------------------- rules

    def test_schengen_visa_from_any_member_is_valid(self) -> None:
        name = "Aidana Akhmetova"
        docs = [
            doc("passport", name, "kazakhstan"),
            doc("visa", name, "kazakhstan", target="italy", expiry=40),
            doc("travel_insurance", name, "kazakhstan", expiry=40, coverage=30000),
        ]
        res = self.engine.validate(make_state(name, "kazakhstan", "germany", docs), "germany", 10)
        self.assertTrue(res.passed, res.reasons)

    def test_non_schengen_visa_is_wrong_country(self) -> None:
        name = "Aidana Akhmetova"
        docs = [
            doc("passport", name, "kazakhstan"),
            doc("visa", name, "kazakhstan", target="uk", expiry=40),
            doc("travel_insurance", name, "kazakhstan", expiry=40, coverage=30000),
        ]
        res = self.engine.validate(make_state(name, "kazakhstan", "france", docs), "france", 10)
        self.assertFalse(res.passed)
        self.assertEqual(res.primary_code, REASON_WRONG_COUNTRY)

    def test_schengen_insurance_coverage(self) -> None:
        name = "Arman Bekov"
        docs = [
            doc("passport", name, "kazakhstan"),
            doc("visa", name, "kazakhstan", target="germany", expiry=40),
            doc("travel_insurance", name, "kazakhstan", expiry=40, coverage=10000),
        ]
        res = self.engine.validate(make_state(name, "kazakhstan", "germany", docs), "germany", 10)
        self.assertEqual(res.primary_code, REASON_INSUFFICIENT_COVERAGE)
        self.assertEqual(res.expected_consul_decision, DECISION_DENY)

    def test_esta_is_wrong_authorization_for_kazakhstan(self) -> None:
        name = "Askar Zhunusov"
        docs = [doc("passport", name, "kazakhstan"), doc("eta", name, "kazakhstan", target="usa")]
        res = self.engine.validate(make_state(name, "kazakhstan", "usa", docs), "usa", 10)
        self.assertEqual(res.primary_code, REASON_WRONG_AUTH)
        self.assertEqual(res.expected_consul_decision, DECISION_DENY)

    def test_esta_application_blocked_for_kazakhstan(self) -> None:
        name = "Askar Zhunusov"
        st = make_state(name, "kazakhstan", "usa", [doc("passport", name, "kazakhstan")])
        ok, reason = self.engine.can_apply_for_document(st, "eta", "usa")
        self.assertFalse(ok)
        self.assertIn("ESTA", reason)

    def test_us_transit_needs_esta(self) -> None:
        name = "Haruto Sato"
        base = [doc("passport", name, "japan"), doc("eta", name, "japan", target="uk")]
        st = make_state(name, "japan", "uk", list(base), transit=["usa"])
        res = self.engine.validate(st, "uk", 10)
        self.assertEqual(res.primary_code, REASON_MISSING_DOC)
        st.documents.append(doc("eta", name, "japan", target="usa"))
        self.assertTrue(self.engine.validate(st, "uk", 10).passed)

    def test_airside_transit_needs_nothing(self) -> None:
        name = "Zhanna Karimova"
        docs = [doc("passport", name, "kazakhstan")]
        st = make_state(name, "kazakhstan", "china", docs, transit=["turkey"])
        self.assertTrue(self.engine.validate(st, "china", 10).passed)

    def test_passport_buffer_turkey_150_days(self) -> None:
        name = "Dauren Seitkali"
        st = make_state(name, "kazakhstan", "turkey", [doc("passport", name, "kazakhstan", expiry=120)])
        self.assertEqual(self.engine.validate(st, "turkey", 1).primary_code, REASON_INSUFFICIENT_VALIDITY)

    def test_name_stamp_and_expiry_checks(self) -> None:
        name = "Emily Johnson"
        cases = [
            (doc("passport", "Emyly Johnson", "usa"), REASON_WRONG_NAME),
            (doc("passport", name, "usa", stamped=False), REASON_MISSING_STAMP),
            (doc("passport", name, "usa", expiry=5), REASON_EXPIRED),
        ]
        for passport, code in cases:
            st = make_state(name, "usa", "kazakhstan", [passport])
            self.assertEqual(self.engine.validate(st, "kazakhstan", 10).primary_code, code)

    # -------------------------------------------------------------- campaigns

    def test_all_traveler_levels_solvable_and_three_stars_reachable(self) -> None:
        for level in self.db.traveler_levels:
            seq = find_winning_action_sequence(level, self.engine)
            self.assertIsNotNone(seq, f"Level {level.id} is unsolvable")
            session = TravelerSession(level, self.engine)
            for action in seq:
                outcome = session.execute_action(action)
                self.assertTrue(outcome.success, f"Level {level.id}: {action} failed: {outcome.message}")
            self.assertTrue(session.won)
            self.assertEqual(session.stars_earned, 3, f"Level {level.id}: BFS route should earn 3 stars")

    def test_level_traps_fail(self) -> None:
        """Cheap insurance blocks Schengen biometrics; ESTA is greyed out for Kazakhstan citizens."""
        lvl4 = next(l for l in self.db.traveler_levels if l.id == 4)
        s = TravelerSession(lvl4, self.engine)
        for a in ("fill_visa_form", "buy_insurance_basic", "book_hotel", "book_flight", "get_bank_statement"):
            self.assertTrue(s.execute_action(a).success)
        self.assertFalse(s.execute_action("book_interview").success)

        lvl5 = next(l for l in self.db.traveler_levels if l.id == 5)
        s5 = TravelerSession(lvl5, self.engine)
        self.assertFalse(s5.execute_action("apply_eta").success)

    def test_consul_shifts_generate_unambiguous_cases(self) -> None:
        gen = ApplicantGenerator(self.engine)
        for shift in self.db.consul_shifts:
            q1 = gen.generate_shift_queue(shift)
            q2 = gen.generate_shift_queue(shift)
            self.assertEqual([c.name for c in q1], [c.name for c in q2])
            self.assertEqual(len({c.name for c in q1}), len(q1), "duplicate applicant names")

            session = ConsulSession(shift, self.engine, generator=gen)
            for case in list(session.queue):
                val = self.engine.validate(
                    case.to_traveler_state(),
                    destination=shift.destination,
                    date=shift.current_day,
                    active_doc_filter=shift.active_documents,
                )
                self.assertLessEqual(len(val.issues), 1, f"Shift {shift.id} case {case.case_id}: {val.reasons}")
                self.assertIn(case.expected_decision, {DECISION_APPROVE, DECISION_DENY, DECISION_REQUEST_DOC})
                if not val.passed and case.expected_decision == DECISION_DENY:
                    self.assertIn(case.expected_reason_code, set(shift.allowed_error_types))
                outcome = session.submit_decision(case.expected_decision, reason_code=case.expected_reason_code)
                self.assertTrue(outcome.correct, outcome.feedback_details)
            self.assertTrue(session.won)
            self.assertEqual(session.stars_earned, 3)


class TestTranslation(unittest.TestCase):
    """English source texts and their Russian translation."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
        i18n.load_translations(cls.data_dir)

    def setUp(self) -> None:
        i18n.set_language("ru")

    def tearDown(self) -> None:
        i18n.set_language("en")

    def _texts(self, name: str, root: str):
        """All human-readable strings of a data file."""
        with open(os.path.join(self.data_dir, name), encoding="utf-8") as f:
            items = json.load(f)[root]
        keys = {
            "name", "capital", "fact", "issuer", "title", "subtitle", "intro_text", "goal_text",
            "hints", "active_rules_summary", "announcement",
        }
        if root == "documents":
            keys.add("description")

        def walk(node, key=""):
            if isinstance(node, dict):
                for k, v in node.items():
                    yield from walk(v, k)
            elif isinstance(node, list):
                for v in node:
                    yield from walk(v, key)
            elif isinstance(node, str) and node and key in keys:
                yield node

        return set(walk(items))

    def test_all_game_data_is_translated(self) -> None:
        for name, root in (
            ("countries.json", "countries"),
            ("documents.json", "documents"),
            ("traveler_levels.json", "levels"),
            ("consul_shifts.json", "shifts"),
        ):
            for text in self._texts(name, root):
                self.assertIsNotNone(i18n.translate_ru(text), f"{name}: no Russian text for {text!r}")

    def test_placeholders_match(self) -> None:
        with open(os.path.join(self.data_dir, "lang", "ru.json"), encoding="utf-8") as f:
            texts = json.load(f)["texts"]
        for src, dst in texts.items():
            names = [{m[0] for m in i18n._PLACEHOLDER.findall(t)} for t in (src, dst)]
            self.assertEqual(names[0], names[1], src)

    def test_grammar_case_and_nesting(self) -> None:
        self.assertEqual(i18n.tr("DEPART TO FRANCE"), "ВЫЛЕТ ВО ФРАНЦИЮ")
        self.assertEqual(
            i18n.tr("Not needed: Kazakhstan citizens enter Turkey visa-free."),
            "Не нужно: граждане Казахстана едут в Турцию без визы.",
        )
        self.assertEqual(i18n.tr("Aigerim Nurlanova"), "Aigerim Nurlanova")
        i18n.set_language("en")
        self.assertEqual(i18n.tr("DEPART TO FRANCE"), "DEPART TO FRANCE")

    def test_rule_messages_are_translated(self) -> None:
        """Every reason a border officer can see has a Russian text."""
        db = load_game_database(self.data_dir)
        engine = RuleEngine(db.countries, db.documents)
        for shift in db.consul_shifts:
            for seed in range(25):
                for case in ApplicantGenerator(engine).generate_shift_queue(shift, seed_override=seed):
                    val = engine.validate(
                        case.to_traveler_state(), shift.destination, shift.current_day, shift.active_documents
                    )
                    for text in [*val.reasons, case.dialogue]:
                        self.assertIsNotNone(i18n.translate_ru(text), text)


if __name__ == "__main__":
    unittest.main()
