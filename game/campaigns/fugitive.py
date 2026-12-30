"""On the Run: a short chase strategy (pure Python, no Pygame).

The hero is blamed for a fraud his business partner committed. He travels, earns money and
collects evidence, then brings it home before the hearing. Inspector Voss follows him across
the map, and the player always sees how many days she needs to reach him.

Some moments need an answer from the player. Then session.pending holds one of the
names below, and the screen calls the matching resolve_... method.
"""

import json
import math
import os
import random
from dataclasses import dataclass, field, replace
from typing import Any, Dict, List, Optional, Set, Tuple

from game.core.generator import NAMES_BY_COUNTRY, match_surname
from game.core.models import ENTRY_ETA, ENTRY_TO_DOC, ENTRY_VISA_FREE
from game.core.rules import RuleEngine

# Tunable numbers
HEARING_DAY = 60
START_MONEY = 260
START_HEAT = 10
PROOF_NEEDED = 100
LEADS_PER_RUN = 5
WORK_DAYS, WORK_HEAT = 4, 7
QUIET_DAYS, QUIET_HEAT, QUIET_PAY = 4, 1, 0.5
HIDE_DAYS, HIDE_HEAT, HIDE_COST = 4, -18, 40
VISA_HEAT, ETA_HEAT, FREE_ENTRY_HEAT, EVIDENCE_HEAT = 8, 3, 3, 5
VISA_DAYS_VALID = 50
SHADY_COST = 90
TIP_COST, TIPS_PER_RUN = 60, 2
CHECK_PER_HEAT = 0.8  # chance (%) of questions at the border per point of heat
CAUGHT_HEAT, CAUGHT_SHADY_HEAT, CAUGHT_DAYS = 12, 22, 1

# Inspector Voss
HUNTER_START, HUNTER_START_DAYS = "germany", 8
SEARCH_DAYS, SEARCH_MIN = 7, 3
EASY_SEARCH_BONUS = 2  # the first games are a little slower
BRIBE_COST = 120
MERCY_PROOF = 60  # with this much proof she starts to doubt
FAIL_HEAT, RUN_HEAT = 20, 4
MAX_FAILS = 2

JUDGE_PENALTY = 10  # proof lost with every wrong answer in court
EVENT_CHANCE, EVENT_GAP = 0.45, 5

# The first two cases are smaller, so that a new player learns one thing at a time:
# 1 = four countries, no visas; 2 = the whole map and visas; 3 = everything
FULL_LEVEL = 3
FIRST_CASE = ("turkey", "uae", "china")
FIRST_CASE_PROOF, FIRST_CASE_COST, FIRST_CASE_MONEY = 35, 30, 320
EASY_JUDGE_PENALTY = 5

PLAYING, WON, ARRESTED, TOO_LATE, LOST_CASE = "playing", "won", "arrested", "too_late", "lost_case"
COVER, BORDER, SHOWDOWN, EVENT, HEARING = "cover", "border", "showdown", "event", "hearing"

JOBS: Tuple[str, ...] = (
    "Dentist", "Chess coach", "Baker", "Piano tuner", "Bee keeper", "Tax adviser", "Wedding singer", "Plumber",
)


@dataclass(frozen=True)
class Lead:
    """A piece of evidence that can be found in one country."""

    country: str
    name: str
    text: str
    proof: int
    cost: int
    days: int
    icon: str = "paper"


@dataclass
class Permit:
    """Permission to enter a country; a Schengen visa covers the whole zone."""

    country: str
    expiry_day: int
    shady: bool = False
    ready_day: int = 0


@dataclass(frozen=True)
class Cover:
    """False identity that comes with a shady visa. The player has to remember it."""

    name: str
    born: int
    city: str
    job: str


@dataclass(frozen=True)
class Question:
    """One question of an officer or a judge."""

    text: str
    options: Tuple[str, ...]
    answer: int
    photo: str = ""


@dataclass
class Hunter:
    """Inspector Voss: either flying to `dest` or searching in `at`, `left` days to go."""

    at: str
    dest: str
    left: int
    total: int

    @property
    def flying(self) -> bool:
        return bool(self.dest)


@dataclass(frozen=True)
class Option:
    """One button: what it costs and whether it is possible right now."""

    id: str
    label: str
    days: int
    money: int  # positive = you earn, negative = you pay
    heat: int
    enabled: bool = True
    note: str = ""
    danger: bool = False  # Voss gets here before it is done
    trace: bool = False  # tells Voss where you are


@dataclass
class FugitiveSession:
    """State and rules of one run. The same seed always gives the same case."""

    engine: RuleEngine
    data_dir: str
    seed: Optional[int] = None
    easy: bool = False
    level: int = FULL_LEVEL
    day: int = 1
    money: int = START_MONEY
    heat: float = START_HEAT
    status: str = PLAYING
    pending: str = ""
    permits: List[Permit] = field(default_factory=list)
    found: Set[str] = field(default_factory=set)
    burned: Set[str] = field(default_factory=set)
    log: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        with open(os.path.join(self.data_dir, "fugitive.json"), encoding="utf-8") as f:
            raw = json.load(f)
        self.home: str = raw["home"]
        self.wages: Dict[str, int] = {c: int(v["wage"]) for c, v in raw["countries"].items()}
        self.location: str = self.home
        self.rng = random.Random(self.seed)
        pool = [Lead(c, **v["evidence"]) for c, v in raw["countries"].items() if "evidence" in v]
        self.leads: Dict[str, Lead] = {}
        self.burn_day: Dict[str, int] = {}
        self.active: List[str] = list(self.engine.countries)
        if self.level == 1:
            self.active = [c for c in self.active if c == self.home or c in FIRST_CASE]
            self.leads = {
                lead.country: replace(lead, proof=FIRST_CASE_PROOF, cost=FIRST_CASE_COST)
                for lead in pool if lead.country in FIRST_CASE
            }
            self.money = FIRST_CASE_MONEY
        else:
            self._choose_leads(pool)
        if self.level < FULL_LEVEL:
            self.easy = True
            self.burn_day = {}

        self.hunter = Hunter(HUNTER_START, self.home, HUNTER_START_DAYS, HUNTER_START_DAYS)
        self.route: List[str] = [self.home]
        self.left_day: Dict[str, int] = {}
        self.cover: Optional[Cover] = None
        self.questions: List[Question] = []
        self.mistakes_allowed = 1
        self.event: Dict[str, Any] = {}
        self._events: List[Dict[str, Any]] = list(raw["events"]) if self.level == FULL_LEVEL else []
        self.rng.shuffle(self._events)
        self._last_event_day = 1
        self._going_to = ""
        self._bound_home = False
        self.tips_left = TIPS_PER_RUN
        self.mercy_used = False
        self.fails = 0
        self.escapes = 0
        self.checks_passed = 0
        self.court_mistakes = 0
        self.near_miss = 0  # the fewest days by which Voss missed the hero, 0 = never came close
        self.log.append("Viktor took the money. The police want you.")

    def _choose_leads(self, pool: List[Lead]) -> None:
        """Random leads: easy and hard countries, and enough proof even if Viktor burns two."""
        while True:
            picked = self.rng.sample(pool, LEADS_PER_RUN)
            easy = sum(self.entry_type(lead.country) == ENTRY_VISA_FREE for lead in picked)
            zones = {self.engine.countries[lead.country].zone or lead.country for lead in picked}
            safe = picked[2:]
            if 1 <= easy <= 2 and len(zones) >= 4 and sum(lead.proof for lead in safe) >= PROOF_NEEDED:
                break
        self.burn_day = {
            picked[0].country: round(HEARING_DAY * 0.35) + self.rng.randint(0, 4),
            picked[1].country: round(HEARING_DAY * 0.6) + self.rng.randint(0, 4),
        }
        self.rng.shuffle(picked)
        self.leads = {lead.country: lead for lead in picked}

    # ------------------------------------------------------------- questions

    @property
    def proof(self) -> int:
        """Collected proof, 100 is enough for the court."""
        return sum(self.leads[c].proof for c in self.found) - self.judge_penalty * self.court_mistakes

    @property
    def judge_penalty(self) -> int:
        """Proof lost with every wrong answer in court."""
        return JUDGE_PENALTY if self.level == FULL_LEVEL else EASY_JUDGE_PENALTY

    @property
    def score(self) -> int:
        """Points for the final screen."""
        if self.status != WON:
            return self.proof * 3 + 40 * self.escapes + 25 * self.checks_passed
        points = 1000 + 20 * (HEARING_DAY - self.day) + self.money + 4 * (self.proof - PROOF_NEEDED)
        points += 60 * self.escapes + 40 * self.checks_passed + 2 * round(100 - self.heat) - 150 * self.fails
        return max(500, points)

    def entry_type(self, target: str) -> str:
        """What the hero's passport needs to enter target."""
        return self.engine.entry_type(self.home, target)

    def permit_for(self, target: str) -> Optional[Permit]:
        """A permit for target that works tomorrow; an honest one is preferred to a shady one."""
        usable = [
            p
            for p in self.permits
            if p.ready_day <= self.day and p.expiry_day > self.day and self.engine.same_zone(p.country, target)
        ]
        return min(usable, key=lambda p: p.shady) if usable else None

    def permit_in_process(self, target: str) -> Optional[Permit]:
        """An official permit that is not ready yet."""
        return next(
            (p for p in self.permits if p.ready_day > self.day and self.engine.same_zone(p.country, target)), None
        )

    def _map_distance(self, a: str, b: str) -> float:
        return math.dist(self.engine.countries[a].map_pos, self.engine.countries[b].map_pos)

    def ticket_price(self, target: str) -> int:
        """Rough price by distance on the map."""
        return 25 + 5 * round(self._map_distance(self.location, target) * 0.25 / 5)

    def crosses_border(self, target: str) -> bool:
        """Inside Schengen nobody checks passports."""
        return not self.engine.same_zone(self.location, target)

    def border_risk(self, target: str) -> int:
        """Chance (%) that the officer at the border of target asks questions."""
        if not self.crosses_border(target):
            return 0
        permit = self.permit_for(target)
        if len(self.route) == 1 or (permit is not None and permit.shady):
            return 100
        return min(95, round(self.heat * CHECK_PER_HEAT))

    def visa_package(self, target: str) -> Tuple[int, int]:
        """(money, days) for the official permit together with all its papers."""
        doc = ENTRY_TO_DOC.get(self.entry_type(target), "")
        if not doc:
            return 0, 0
        needed: List[str] = []

        def add(doc_type: str) -> None:
            if doc_type in needed or doc_type == "passport":
                return
            for prerequisite in self.engine.doc_prerequisites(doc_type, target):
                add(prerequisite)
            needed.append(doc_type)

        add(doc)
        return (
            sum(self.engine.doc_cost(d, target, self.home) for d in needed),
            sum(self.engine.doc_days(d, target) for d in needed),
        )

    # ------------------------------------------------------- Inspector Voss

    def hunter_travel(self, a: str, b: str) -> int:
        """Days Voss needs to get from a to b."""
        return 2 + round(self._map_distance(a, b) / 220)

    def search_days(self) -> int:
        """Days Voss needs to pick up the trail again; shorter when the hero is more wanted."""
        return max(SEARCH_MIN, SEARCH_DAYS - round(self.heat) // 25) + (EASY_SEARCH_BONUS if self.easy else 0)

    def eta(self) -> int:
        """In how many days Voss reaches the hero if he stays here."""
        h = self.hunter
        if not h.flying:
            return h.left + self.hunter_travel(h.at, self.location)
        if h.dest == self.location:
            return h.left
        return h.left + self.search_days() + self.hunter_travel(h.dest, self.location)

    def hunter_waits_at(self, target: str) -> bool:
        """Will Voss be in target when the hero lands there tomorrow?"""
        h = self.hunter
        if h.flying:
            return h.dest == target and h.left <= 1
        return h.at == target and h.left > 1

    def _send_hunter(self, dest: str) -> None:
        origin = self.hunter.at
        if origin == dest and not self.hunter.flying:
            self.hunter = Hunter(origin, "", self.search_days(), self.search_days())
            return
        days = self.hunter_travel(origin, dest)
        self.hunter = Hunter(origin, dest, days, days)

    def _leave_trace(self) -> None:
        """Voss learns where the hero is right now."""
        if self.hunter.flying and self.hunter.dest == self.location:
            return
        self._send_hunter(self.location)

    def _hunter_day(self, in_the_air: bool) -> bool:
        """One day of the chase. True if Voss walks in on the hero."""
        h = self.hunter
        h.left -= 1
        if h.left > 0:
            return False
        if not h.flying:
            self._send_hunter(self.location)
            return False
        place, days = h.dest, self.search_days()
        self.hunter = Hunter(place, "", days, days)
        if place == self.location and not in_the_air:
            return True
        missed = self.day - self.left_day.get(place, self.day) if place != self.location else 0
        if place in self.left_day or place == self.location:
            missed = max(1, missed)
            self.near_miss = min(self.near_miss or missed, missed)
        self._note(f"Voss searches {self.engine.country_name(place)}.")
        return False

    def _advance(self, days: int, in_the_air: bool = False) -> bool:
        """Let days pass. False if Voss interrupted them."""
        for _ in range(days):
            self.day += 1
            for country, last in self.burn_day.items():
                if self.day >= last and country not in self.found and country not in self.burned:
                    self.burned.add(country)
                    self._note(f"Viktor burned it: {self.leads[country].name}.")
            if self._hunter_day(in_the_air):
                self.pending = SHOWDOWN
                self._note("Voss found you.")
                return False
        return True

    # --------------------------------------------------------------- options

    def local_options(self) -> List[Option]:
        """What can be done in the current country."""
        wage = self.wages[self.location]
        options = [
            self._option("work", "Work openly", WORK_DAYS, wage, WORK_HEAT, trace=True),
            self._option("quiet", "Work quietly", QUIET_DAYS, 5 * round(wage * QUIET_PAY / 5), QUIET_HEAT),
            self._option("hide", "Lie low", HIDE_DAYS, -HIDE_COST, HIDE_HEAT),
        ]
        lead = self.leads.get(self.location)
        if lead is not None and self.location not in self.found | self.burned:
            options.insert(0, self._option("evidence", f"Get: {lead.name}", lead.days, -lead.cost, EVIDENCE_HEAT))
        if self.level == 1:
            return [o for o in options if o.id in ("evidence", "quiet")]
        return options

    def travel_options(self, target: str) -> List[Option]:
        """What can be done to reach target, or to send Voss there."""
        if target == self.location or target not in self.active:
            return []
        options: List[Option] = []
        entry = self.entry_type(target)
        permit = self.permit_for(target)
        crossing = self.crosses_border(target)
        waiting = self.permit_in_process(target)
        free = entry == ENTRY_VISA_FREE or not crossing or target == self.home
        blocked = ""
        if not free and permit is None:
            blocked = f"Ready on day {waiting.ready_day}." if waiting else "You need a permit first."
        heat = FREE_ENTRY_HEAT if crossing and entry == ENTRY_VISA_FREE and target != self.home else 0
        verb = "Fly to" if crossing else "Take a train to"
        name = self.engine.country_name(target)
        options.append(
            self._option(
                "go", f"{verb} {name}", 1, -self.ticket_price(target), heat, blocked,
                danger=self.hunter_waits_at(target),
            )
        )
        if not free:
            cost, days = self.visa_package(target)
            real = waiting or (permit if permit is not None and not permit.shady else None)
            doc = self.engine.doc_name(ENTRY_TO_DOC[entry], target)
            options.append(
                self._option(
                    "visa", f"Apply: {doc}", 1, -cost, ETA_HEAT if entry == ENTRY_ETA else VISA_HEAT,
                    "You already have it." if real else f"Ready in {days} days.", blocks=bool(real), trace=True,
                )
            )
            if entry != ENTRY_ETA:
                options.append(
                    self._option(
                        "shady", "Fake visa", 1, -SHADY_COST, 0,
                        "You already have one." if permit else "", blocks=bool(permit),
                    )
                )
        if self.level < FULL_LEVEL:
            return options
        there = target == (self.hunter.dest or self.hunter.at)
        note = "She is already on it." if there else "She will not believe it again." if not self.tips_left else ""
        options.append(self._option("tip", "Send Voss there", 1, -TIP_COST, 0, note))
        return options

    def _option(
        self, oid: str, label: str, days: int, money: int, heat: int, note: str = "",
        blocks: Optional[bool] = None, danger: Optional[bool] = None, trace: bool = False,
    ) -> Option:
        enabled = not (bool(note) if blocks is None else blocks)
        if enabled and money < 0 and self.money < -money:
            enabled, note = False, "Not enough money."
        if danger is None:
            danger = days >= self.eta()
        return Option(oid, label, days, money, heat, enabled, note, danger, trace)

    def advice(self) -> Tuple[str, str, str]:
        """(text, option id, target) of a good next step in the first case."""
        def flight(goals: List[str]) -> str:
            usable = [
                (self.ticket_price(c), c) for c in goals
                if c != self.location and self.ticket_price(c) <= self.money and not self.hunter_waits_at(c)
            ]
            return min(usable)[1] if usable else ""

        local = {o.id: o for o in self.local_options()}
        evidence, work = local.get("evidence"), local["quiet"]
        if self.proof >= PROOF_NEEDED:
            if flight([self.home]):
                return "You have all the proof. Fly home!", "go", self.home
        elif evidence is not None and evidence.enabled and not evidence.danger:
            return "Take the evidence!", "evidence", ""
        else:
            waiting = [c for c in self.leads if c not in self.found]
            goal = flight(waiting)
            if goal and self.money >= self.ticket_price(goal) + self.leads[goal].cost:
                first = len(self.route) == 1
                return "Gold dot = evidence. Fly there!" if first else "Now fly to the next gold dot.", "go", goal
        if not work.danger:
            return "You need money. Work a little.", "quiet", ""
        return "Voss is close. Fly away!", "go", flight([c for c in self.active if c != self.home]) or flight(self.active)

    # --------------------------------------------------------------- actions

    def act(self, option_id: str, target: str = "") -> bool:
        """Do one thing. Returns False if it was impossible or Voss interrupted it."""
        if self.status != PLAYING or self.pending:
            return False
        options = self.local_options() + (self.travel_options(target) if target else [])
        option = next((o for o in options if o.id == option_id), None)
        if option is None or not option.enabled:
            return False
        if option_id == "go":
            return self._depart(option, target)
        if option.money < 0:
            self.money += option.money
        if not self._advance(option.days):
            self._check_end()
            return False
        if option.money > 0:
            self.money += option.money
        self._add_heat(option.heat)
        if option_id == "visa":
            days = self.visa_package(target)[1]
            self.permits.append(Permit(target, self.day + days + VISA_DAYS_VALID, False, self.day + days))
            self._note(f"Application sent. Ready on day {self.day + days}.")
        elif option_id == "shady":
            self.permits.append(Permit(target, self.day + VISA_DAYS_VALID, True))
            self.cover = self._make_cover()
            self.pending = COVER
            self._note("New name, new life. Remember it.")
        elif option_id == "evidence":
            self.found.add(self.location)
            self._note(f"Evidence found: {self.leads[self.location].name}.")
        elif option_id == "hide":
            self._note("You stayed out of sight.")
        elif option_id == "tip":
            self.tips_left -= 1
            self._send_hunter(target)
            self._note(f"Voss got a tip: {self.engine.country_name(target)}.")
        else:
            self._note(f"You earned ${option.money}.")
        if option.trace:
            self._leave_trace()
        self._finale_begins()
        self._check_end()
        if option_id in ("work", "quiet", "hide"):
            self._maybe_event()
        return True

    def _finale_begins(self) -> None:
        """With enough proof there is only one place to go, and Voss knows it."""
        if self.proof >= PROOF_NEEDED and not self._bound_home and self.location != self.home:
            self._bound_home = True
            self._send_hunter(self.home)
            self._note("That is enough proof. Voss flies to Kazakhstan.")

    def _add_heat(self, amount: float) -> None:
        self.heat = min(100.0, max(0.0, self.heat + amount))

    def _depart(self, option: Option, target: str) -> bool:
        risk = self.border_risk(target)
        self.money += option.money
        self.left_day[self.location] = self.day + 1
        self._advance(1, in_the_air=True)
        self._add_heat(option.heat)
        self._going_to = target
        if self.rng.random() * 100 < risk:
            permit = self.permit_for(target)
            shady = permit is not None and permit.shady
            self.questions = self._border_questions(target, shady)
            self.mistakes_allowed = 0 if self.heat >= 70 else 1
            self.pending = BORDER
        else:
            self._arrive(target)
        self._check_end()
        return True

    def resolve_border(self, passed: bool) -> None:
        """The officer is done with the questions."""
        if self.pending != BORDER:
            return
        self.pending = ""
        target = self._going_to
        permit = self.permit_for(target)
        shady = permit is not None and permit.shady
        if passed:
            self.checks_passed += 1
            self._arrive(target)
        else:
            if shady and permit is not None:
                self.permits.remove(permit)
            self._add_heat(CAUGHT_SHADY_HEAT if shady else CAUGHT_HEAT)
            self._note("The officer did not believe you. Sent back.")
            if self.hunter.at == self.location and not self.hunter.flying:
                self.pending = SHOWDOWN
            elif self._advance(CAUGHT_DAYS):
                self._leave_trace()
        self._check_end()

    def _arrive(self, target: str) -> None:
        self.location = target
        self.route.append(target)
        self._note(f"You are in {self.engine.country_name(target)}.")
        if self.hunter.at == target and not self.hunter.flying:
            self.pending = SHOWDOWN
            self._note("Voss was waiting for you.")
        elif target == self.home and self.proof >= PROOF_NEEDED:
            self.questions = self._court_questions()
            self.pending = HEARING
        else:
            self._maybe_event()

    def resolve_court(self, mistakes: int) -> None:
        """The judge has asked everything. Every wrong answer weakens the case."""
        if self.pending != HEARING:
            return
        self.pending = ""
        self.court_mistakes = mistakes
        self.status = WON if self.proof >= PROOF_NEEDED else LOST_CASE

    def run_zone(self) -> float:
        """Size of the safe part of the escape bar (0-1)."""
        return max(0.14, 0.34 - self.heat * 0.002)

    def showdown_choices(self) -> List[Tuple[str, bool]]:
        """(choice, possible) when Voss is face to face with the hero."""
        return [
            ("run", True),
            ("bribe", self.money >= BRIBE_COST),
            ("proof", self.proof >= MERCY_PROOF and not self.mercy_used),
        ]

    def resolve_showdown(self, choice: str, success: bool = True) -> None:
        """Finish the meeting with Voss: run (may fail), bribe the driver, or show her the proof."""
        if self.pending != SHOWDOWN or not dict(self.showdown_choices()).get(choice, False):
            return
        self.pending = ""
        bonus = 1
        if choice == "bribe":
            self.money -= BRIBE_COST
        elif choice == "proof":
            self.mercy_used = True
            bonus = 5
        elif success:
            self.escapes += 1
            self._add_heat(RUN_HEAT)
        else:
            self.fails += 1
            self._add_heat(FAIL_HEAT)
            self.money //= 2
            self.permits.clear()
        if self.fails >= MAX_FAILS:
            self.status = ARRESTED
        self._check_end()
        if self.status == PLAYING:
            self._first_plane_out(bonus)

    def _first_plane_out(self, bonus: int) -> None:
        """The hero flies wherever he needs no visa, and Voss has to start again."""
        old = self.location
        choices = [
            c for c in self.engine.countries
            if c not in (old, self.home) and self.entry_type(c) == ENTRY_VISA_FREE
        ]
        self.location = self.rng.choice(sorted(choices))
        self.route.append(self.location)
        self.left_day[old] = self.day
        self.day += 1
        days = self.search_days() + bonus
        self.hunter = Hunter(old, "", days, days)
        self._note(f"First plane out: {self.engine.country_name(self.location)}.")
        self._check_end()

    # ---------------------------------------------------------------- events

    def _maybe_event(self) -> None:
        if self.status != PLAYING or self.pending or not self._events or len(self.route) < 2:
            return
        if self.day - self._last_event_day < EVENT_GAP or self.rng.random() > EVENT_CHANCE:
            return
        self.event = self._events.pop()
        self._last_event_day = self.day
        self.pending = EVENT

    def event_choice_possible(self, index: int) -> bool:
        """Can the hero pay for this answer?"""
        return self.money + self.event["choices"][index].get("money", 0) >= 0

    def resolve_event(self, index: int) -> str:
        """Apply an answer and return the text of what happened."""
        if self.pending != EVENT or not self.event_choice_possible(index):
            return ""
        choice = self.event["choices"][index]
        self.pending = ""
        self.money += choice.get("money", 0)
        self._add_heat(choice.get("heat", 0))
        self.hunter.left += choice.get("delay", 0)
        self.hunter.total += choice.get("delay", 0)
        if choice.get("trace"):
            self._leave_trace()
        if choice.get("save_leads"):
            self.burn_day = {c: d + choice["save_leads"] for c, d in self.burn_day.items()}
        self._advance(choice.get("days", 0))
        self._check_end()
        return choice["result"]

    # ------------------------------------------------- what officers ask

    def _make_cover(self) -> Cover:
        nation = self.rng.choice([c for c in NAMES_BY_COUNTRY if c != self.home])
        first, last = NAMES_BY_COUNTRY[nation]
        return Cover(
            match_surname(f"{self.rng.choice(first)} {self.rng.choice(last)}"),
            self.rng.randint(1979, 1998),
            self.engine.countries[nation].capital,
            self.rng.choice(JOBS),
        )

    def _ask(self, text: str, right: str, wrong: List[str], photo: str = "") -> Question:
        """Mix the right answer with two wrong ones."""
        options = [right] + self.rng.sample(sorted(set(wrong) - {right}), 2)
        self.rng.shuffle(options)
        return Question(text, tuple(options), options.index(right), photo)

    def _border_questions(self, target: str, shady: bool) -> List[Question]:
        names = {c: self.engine.country_name(c) for c in self.engine.countries}
        capitals = [c.capital for c in self.engine.countries.values()]
        last = names[self.location]
        jokes = [
            self._ask("What is the purpose of your visit?", "Tourism", ["Hiding", "Revenge"]),
            self._ask("Anything to declare?", "Nothing", ["Secret papers", "A lot of cash"]),
            self._ask("Do you know this man?", "Never seen him", ["He is my partner", "He owes me money"], "viktor"),
        ]
        if shady and self.cover is not None:
            c = self.cover
            first, family = c.name.split(" ", 1)
            others = [n for pair in NAMES_BY_COUNTRY.values() for n in pair[1]]
            asked = [
                self._ask("What is your name?", c.name, [f"{first} {n}" for n in self.rng.sample(others, 4) if n != family]),
                self._ask("What year were you born?", str(c.born), [str(c.born + d) for d in (-7, -3, -1, 2, 4)]),
                self._ask("Where do you live?", c.city, capitals),
                self._ask("What do you do for a living?", c.job, list(JOBS)),
            ]
            return self.rng.sample(asked, 3)
        came_from = self._ask("Where did you fly in from?", last, list(names.values()))
        if len(self.route) == 1:
            return [jokes[0], came_from]
        pool = [
            came_from,
            self._ask(f"What is the capital of {names[target]}?", self.engine.countries[target].capital, capitals),
            self._ask("What day of your trip is it?", str(self.day), [str(self.day + d) for d in (-3, 3, 5, 8) if self.day + d > 0]),
            self.rng.choice(jokes),
        ]
        if len(self.route) >= 2:
            pool.append(
                self._ask(f"Where were you before {last}?", names[self.route[-2]], [n for n in names.values() if n != last])
            )
        return self.rng.sample(pool, 2)

    def _court_questions(self) -> List[Question]:
        names = {c: self.engine.country_name(c) for c in self.engine.countries}
        out: List[Question] = []
        for country in self.rng.sample(sorted(self.found), min(3, len(self.found))):
            lead = self.leads[country]
            if len(out) % 2:
                out.append(
                    self._ask(f"What did you find in {names[country]}?", lead.name, [x.name for x in self.leads.values()])
                )
            else:
                out.append(self._ask(f"Where is this from: {lead.name}?", names[country], list(names.values())))
        return out

    # ---------------------------------------------------------------- ending

    def _check_end(self) -> None:
        if self.status != PLAYING:
            return
        if self.heat >= 100:
            self.status = ARRESTED
        elif self.day > HEARING_DAY:
            self.status = TOO_LATE
        if self.status != PLAYING:
            self.pending = ""

    def _note(self, text: str) -> None:
        self.log.append(f"Day {self.day}: {text}")
