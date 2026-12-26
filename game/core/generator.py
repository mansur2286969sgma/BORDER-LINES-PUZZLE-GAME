"""Deterministic seeded applicant and document generator for the Consul campaign."""

import random
from typing import Dict, List, Optional, Tuple

from game.constants import (
    DECISION_APPROVE,
    DECISION_DENY,
    DECISION_REQUEST_DOC,
    REASON_EXPIRED,
    REASON_INSUFFICIENT_COVERAGE,
    REASON_INSUFFICIENT_FUNDS,
    REASON_INSUFFICIENT_VALIDITY,
    REASON_MISSING_DOC,
    REASON_MISSING_PREREQUISITE,
    REASON_MISSING_STAMP,
    REASON_VALID,
    REASON_WRONG_AUTH,
    REASON_WRONG_COUNTRY,
    REASON_WRONG_NAME,
)
from game.core.models import (
    ENTRY_ETA,
    ENTRY_TO_DOC,
    ENTRY_VISA,
    ENTRY_VISA_FREE,
    ApplicantCase,
    ConsulShiftSpec,
    DocumentInstance,
    PortraitSpec,
)
from game.core.rules import RuleEngine

# Realistic names by nationality (first names, family names)
NAMES_BY_COUNTRY: Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...]]] = {
    "kazakhstan": (("Aidana", "Nursultan", "Dana", "Yerlan", "Aruzhan", "Timur", "Saule", "Baurzhan"),
                   ("Akhmetova", "Serikbayev", "Tulegenova", "Zhakupov", "Ismailova", "Kenzhebekov")),
    "usa": (("Emily", "Jacob", "Madison", "Ethan", "Olivia", "Ryan"), ("Johnson", "Miller", "Davis", "Walker", "Carter")),
    "china": (("Wei", "Li Na", "Jun", "Mei", "Hao", "Xiu"), ("Wang", "Zhang", "Liu", "Chen", "Zhao")),
    "japan": (("Yuki", "Haruka", "Kenji", "Aoi", "Ren", "Sakura"), ("Tanaka", "Suzuki", "Watanabe", "Ito", "Kobayashi")),
    "south_korea": (("Minji", "Jisoo", "Hyunwoo", "Seojun", "Yuna"), ("Kim", "Lee", "Park", "Choi", "Jung")),
    "uk": (("Oliver", "Amelia", "Harry", "Isla", "George"), ("Smith", "Taylor", "Brown", "Wilson", "Evans")),
    "germany": (("Lukas", "Hannah", "Felix", "Lea", "Jonas"), ("Mueller", "Schmidt", "Fischer", "Weber", "Wagner")),
    "france": (("Camille", "Louis", "Chloe", "Hugo", "Manon"), ("Martin", "Bernard", "Dubois", "Moreau", "Laurent")),
    "italy": (("Marco", "Giulia", "Luca", "Chiara", "Matteo"), ("Rossi", "Russo", "Ferrari", "Esposito", "Bianchi")),
    "spain": (("Lucia", "Hugo", "Martina", "Pablo", "Sofia"), ("Garcia", "Fernandez", "Lopez", "Martinez", "Sanchez")),
    "turkey": (("Emre", "Zeynep", "Mehmet", "Elif", "Burak"), ("Yilmaz", "Kaya", "Demir", "Sahin", "Celik")),
    "uae": (("Ahmed", "Fatima", "Khalid", "Mariam", "Saeed"), ("Al Mansouri", "Al Hashimi", "Al Nuaimi", "Al Ketbi")),
}

# First names of women: portraits and Kazakh surnames (-ov / -ova) follow them
WOMEN: frozenset = frozenset(
    "Aidana Dana Aruzhan Saule Zhanna Madina Aigerim Emily Madison Olivia Li Mei Xiu Yuki Haruka Aoi Sakura "
    "Minji Jisoo Yuna Amelia Isla Hannah Lea Camille Chloe Manon Giulia Chiara Lucia Martina Sofia "
    "Zeynep Elif Fatima Mariam".split()
)


def is_woman(full_name: str) -> bool:
    """True if the first name is in the list of women's names."""
    return full_name.split(" ", 1)[0] in WOMEN


def match_surname(full_name: str) -> str:
    """Give a Kazakh surname the right ending: Timur Akhmetov, Dana Akhmetova."""
    if is_woman(full_name):
        return full_name + "a" if full_name.endswith(("ov", "ev")) else full_name
    return full_name[:-1] if full_name.endswith(("ova", "eva")) else full_name


# Letter swaps used to forge a slightly different first name (Aidana -> Aydana)
FORGERY_SWAPS: Tuple[Tuple[str, str], ...] = (
    ("i", "y"), ("y", "i"), ("a", "e"), ("o", "u"), ("k", "c"), ("e", "a"), ("u", "o"),
)


def forge_first_name(first: str) -> str:
    """Return a look-alike spelling of first (one letter changed)."""
    lower = first.lower()
    for old, new in FORGERY_SWAPS:
        idx = lower.find(old, 1)
        if idx > 0:
            return first[:idx] + new + first[idx + 1:]
    return first + "a"


SKIN_TONES: Tuple[Tuple[int, int, int], ...] = (
    (242, 211, 188),
    (229, 188, 154),
    (198, 148, 110),
    (158, 108, 76),
    (247, 224, 206),
)

HAIR_COLORS: Tuple[Tuple[int, int, int], ...] = (
    (45, 38, 34),
    (112, 74, 46),
    (184, 138, 78),
    (145, 62, 42),
    (82, 88, 98),
)

SHIRT_COLORS: Tuple[Tuple[int, int, int], ...] = (
    (59, 105, 152),
    (148, 58, 62),
    (56, 128, 104),
    (118, 88, 152),
    (184, 128, 56),
    (72, 84, 102),
)

GREETINGS: Tuple[str, ...] = (
    "Good day, officer. All my papers should be in order.",
    "Hello! Please be quick, my connecting flight leaves soon.",
    "Here are my travel documents. First time in this country!",
    "Morning. The travel agency said every stamp is authentic.",
    "Good afternoon. I double-checked the dates myself... mostly.",
    "Hi! I'm here for a conference. Everything is in this folder.",
)


class ApplicantGenerator:
    """Generates deterministic, rule-verified applicant queues for Consul shifts."""

    def __init__(self, engine: RuleEngine) -> None:
        """Initialize the generator with a shared RuleEngine instance."""
        self.engine = engine

    def generate_shift_queue(
        self,
        shift: ConsulShiftSpec,
        seed_override: Optional[int] = None,
    ) -> List[ApplicantCase]:
        """Generate a deterministic list of ApplicantCase objects for the given shift.

        Every case is verified against self.engine.validate() to stamp an unambiguous
        expected decision and primary reason code.
        """
        rng = random.Random(seed_override if seed_override is not None else shift.seed)
        cases: List[ApplicantCase] = []
        other_countries = [cid for cid in self.engine.countries if cid != shift.destination]

        error_pool = list(shift.allowed_error_types)
        self._used_names: set = set()
        for idx in range(shift.applicant_count):
            is_valid_target = idx % 3 == 0
            is_callback = False
            chosen_error = REASON_VALID
            if not is_valid_target and error_pool:
                if shift.reuse_traveler_mistakes and idx == shift.applicant_count - 2:
                    is_callback = True
                    chosen_error = self._pick_traveler_callback_error(shift)
                else:
                    chosen_error = error_pool[(idx + shift.id) % len(error_pool)]

            cases.append(
                self._build_single_case(
                    rng=rng,
                    case_id=idx + 1,
                    shift=shift,
                    other_countries=other_countries,
                    target_error=chosen_error,
                    is_callback=is_callback,
                )
            )
        return cases

    # ----------------------------------------------------------------- origins

    def _origins_for_error(self, shift: ConsulShiftSpec, error: str, other_countries: List[str]) -> List[str]:
        """Nationalities for which error can actually be produced at this border."""
        dest = shift.destination
        entry = {c: self.engine.entry_type(c, dest) for c in other_countries}
        dest_spec = self.engine.countries[dest]
        needs_auth = [c for c in other_countries if entry[c] != ENTRY_VISA_FREE and ENTRY_TO_DOC[entry[c]] in shift.active_documents]
        visa_req = [c for c in needs_auth if entry[c] == ENTRY_VISA]
        if error == REASON_WRONG_COUNTRY:
            return needs_auth
        if error == REASON_MISSING_DOC:
            return needs_auth
        if error == REASON_WRONG_AUTH:
            offers_eta = any(v == ENTRY_ETA for v in entry.values())
            return visa_req if offers_eta and "eta" in shift.active_documents else []
        if error == REASON_INSUFFICIENT_COVERAGE:
            if "travel_insurance" in dest_spec.visa_border_documents and "travel_insurance" in shift.active_documents:
                return visa_req
            return []
        return list(other_countries)

    def _pick_traveler_callback_error(self, shift: ConsulShiftSpec) -> str:
        """Select a signature mistake from the Traveler campaign."""
        others = [c for c in self.engine.countries if c != shift.destination]
        for code in (REASON_WRONG_AUTH, REASON_INSUFFICIENT_COVERAGE, REASON_INSUFFICIENT_VALIDITY):
            if code in shift.allowed_error_types and self._origins_for_error(shift, code, others):
                return code
        return shift.allowed_error_types[0]

    def _random_name(self, rng: random.Random, origin: str) -> str:
        firsts, lasts = NAMES_BY_COUNTRY.get(origin, NAMES_BY_COUNTRY["usa"])
        used = getattr(self, "_used_names", set())
        name = f"{rng.choice(firsts)} {rng.choice(lasts)}"
        for _ in range(12):
            if name not in used:
                break
            name = f"{rng.choice(firsts)} {rng.choice(lasts)}"
        if origin == "kazakhstan":
            name = match_surname(name)
        used.add(name)
        return name

    # -------------------------------------------------------------- case build

    def _build_single_case(
        self,
        rng: random.Random,
        case_id: int,
        shift: ConsulShiftSpec,
        other_countries: List[str],
        target_error: str,
        is_callback: bool,
    ) -> ApplicantCase:
        """Construct a valid baseline applicant and inject at most one controlled discrepancy."""
        dest_spec = self.engine.countries[shift.destination]
        day = shift.current_day

        possible = self._origins_for_error(shift, target_error, other_countries) or list(other_countries)
        if is_callback:
            name, origin, dialogue = self._get_callback_persona(target_error, possible, rng)
        else:
            if target_error == REASON_VALID:
                # Bias valid cases toward travelers who need papers, so the desk is interesting
                needy = self._origins_for_error(shift, REASON_WRONG_COUNTRY, other_countries)
                pool = needy if (needy and rng.random() < 0.6) else other_countries
                origin = rng.choice(pool)
            else:
                origin = rng.choice(possible)
            name = self._random_name(rng, origin)
            dialogue = rng.choice(GREETINGS)

        declared_balance = max(dest_spec.min_bank_balance, 500) + rng.randint(200, 1500)

        req_docs = self.engine.get_required_documents(
            origin=origin,
            destination=shift.destination,
            transit_countries=[],
            active_doc_filter=shift.active_documents,
        )

        docs: List[DocumentInstance] = []
        schengen_members = [
            cid for cid in self.engine.countries if dest_spec.zone and self.engine.countries[cid].zone == dest_spec.zone
        ]
        for doc_type, expected_target in req_docs:
            target = expected_target
            extra: Dict[str, object] = {}
            if doc_type == "passport":
                issue_day = day - rng.randint(200, 2500)
                expiry_day = day + dest_spec.passport_min_validity_days + rng.randint(15, 900)
            elif doc_type == "eta":
                issue_day = day - rng.randint(5, 300)
                expiry_day = issue_day + self.engine.doc_validity("eta", target)
            else:
                issue_day = day - rng.randint(2, 20)
                expiry_day = day + rng.randint(6, 60)
            if doc_type == "visa" and schengen_members and rng.random() < 0.45:
                target = rng.choice(schengen_members)  # still valid: any Schengen state may issue it
            if doc_type == "bank_statement":
                extra["balance"] = declared_balance
            if doc_type == "travel_insurance":
                extra["coverage"] = rng.choice([30000, 30000, 50000, 100000])
            docs.append(
                DocumentInstance(
                    doc_type=doc_type,
                    owner_name=name,
                    nationality=origin,
                    target_country=target,
                    issue_day=issue_day,
                    expiry_day=expiry_day,
                    stamped=True,
                    extra_data=extra,
                )
            )

        if target_error != REASON_VALID:
            self._inject_error(rng=rng, docs=docs, target_error=target_error, shift=shift, origin=origin)

        woman = is_woman(name)
        portrait = PortraitSpec(
            skin_color=rng.choice(SKIN_TONES),
            hair_color=rng.choice(HAIR_COLORS),
            shirt_color=rng.choice(SHIRT_COLORS),
            hair_style=rng.randint(0, 1) + (2 if woman else 0),
            has_glasses=rng.random() < 0.35,
            has_mustache=rng.random() < 0.3 and not woman,
            eye_style=rng.randint(0, 2),
        )

        case = ApplicantCase(
            case_id=case_id,
            name=name,
            origin=origin,
            destination=shift.destination,
            current_day=day,
            transit_countries=[],
            declared_bank_balance=declared_balance,
            documents=docs,
            portrait=portrait,
            dialogue=dialogue,
            is_traveler_callback=is_callback,
        )

        result = self.engine.validate(
            case.to_traveler_state(),
            destination=shift.destination,
            date=day,
            active_doc_filter=shift.active_documents,
        )
        case.expected_decision = result.expected_consul_decision
        case.expected_reason_code = result.primary_code
        return case

    def _get_callback_persona(
        self,
        target_error: str,
        possible_origins: List[str],
        rng: random.Random,
    ) -> Tuple[str, str, str]:
        """Return a familiar face from the Traveler campaign making 'their' classic mistake."""
        origin = "kazakhstan" if "kazakhstan" in possible_origins else possible_origins[0]
        if target_error == REASON_WRONG_AUTH:
            return (
                "Askar Zhunusov",
                origin,
                "I printed my ESTA, it was only $40! That's the same as a visa, right?",
            )
        if target_error == REASON_INSUFFICIENT_COVERAGE:
            return (
                "Arman Bekov",
                origin,
                "I bought the cheap insurance this time. Ten thousand euros is a lot of money!",
            )
        if target_error == REASON_INSUFFICIENT_VALIDITY:
            return (
                "Dauren Seitkali",
                origin,
                "My passport is still valid for a few weeks. That's enough, isn't it?",
            )
        return (
            "Zhanna Karimova",
            origin,
            "The agency was in a hurry. They might have missed a stamp or a date...",
        )

    def _inject_error(
        self,
        rng: random.Random,
        docs: List[DocumentInstance],
        target_error: str,
        shift: ConsulShiftSpec,
        origin: str,
    ) -> None:
        """Mutate docs in place to create a single clear violation of type target_error."""
        day = shift.current_day
        dest_spec = self.engine.countries[shift.destination]

        if target_error == REASON_MISSING_DOC:
            non_pass = [d for d in docs if d.doc_type != "passport"]
            victim = rng.choice(non_pass) if non_pass else docs[0]
            docs.remove(victim)
            return

        if target_error == REASON_INSUFFICIENT_VALIDITY:
            p_doc = next((d for d in docs if d.doc_type == "passport"), docs[0])
            buffer = max(2, dest_spec.passport_min_validity_days)
            p_doc.expiry_day = day + rng.randint(1, buffer - 1)
            return

        if target_error == REASON_EXPIRED:
            victim = rng.choice(docs)
            victim.expiry_day = day - rng.randint(1, 8)
            return

        if target_error == REASON_WRONG_NAME:
            victim = rng.choice(docs)
            parts = victim.owner_name.split(" ", 1)
            first = parts[0]
            rest = parts[1] if len(parts) > 1 else ""
            victim.owner_name = f"{forge_first_name(first)} {rest}".strip()
            return

        if target_error == REASON_MISSING_STAMP:
            stampable = [d for d in docs if self.engine.documents[d.doc_type].requires_stamp]
            victim = rng.choice(stampable) if stampable else docs[0]
            victim.stamped = False
            return

        if target_error == REASON_WRONG_COUNTRY:
            country_docs = [d for d in docs if self.engine.documents[d.doc_type].target_country_specific]
            if not country_docs:
                docs[0].expiry_day = day - 2
                return
            victim = rng.choice(country_docs)
            wrong_targets = [
                cid
                for cid in self.engine.countries
                if cid != origin and not self.engine.same_zone(cid, shift.destination)
                and (victim.doc_type != "eta" or self.engine.countries[cid].rule("eta"))
            ]
            victim.target_country = rng.choice(wrong_targets)
            return

        if target_error == REASON_WRONG_AUTH:
            visa_doc = next((d for d in docs if d.doc_type == "visa"), None)
            if visa_doc is None:
                docs[0].stamped = False
                return
            visa_doc.doc_type = "eta"
            visa_doc.stamped = True
            visa_doc.issue_day = day - rng.randint(3, 30)
            visa_doc.expiry_day = visa_doc.issue_day + self.engine.doc_validity("eta", shift.destination)
            return

        if target_error == REASON_INSUFFICIENT_COVERAGE:
            ins = next((d for d in docs if d.doc_type == "travel_insurance"), None)
            if ins is None:
                docs[0].stamped = False
                return
            ins.extra_data["coverage"] = rng.choice([10000, 15000, 20000])
            return

        if target_error == REASON_INSUFFICIENT_FUNDS:
            b_doc = next((d for d in docs if d.doc_type == "bank_statement"), None)
            if b_doc and dest_spec.min_bank_balance > 0:
                b_doc.extra_data["balance"] = max(50, dest_spec.min_bank_balance - rng.randint(100, 600))
            else:
                docs[0].stamped = False
            return
