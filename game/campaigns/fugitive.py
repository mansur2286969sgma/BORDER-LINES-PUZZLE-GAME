"""On the Run: a short strategy campaign (pure Python, no Pygame).

The hero is blamed for a fraud his business partner committed. He travels, earns money and
collects evidence, then brings it home before the hearing. One rule ties everything together:
everything official leaves a trace, and every trace makes him more wanted.
"""

import json
import math
import os
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from game.core.models import ENTRY_ETA, ENTRY_TO_DOC, ENTRY_VISA_FREE
from game.core.rules import RuleEngine

# Tunable numbers
HEARING_DAY = 80
START_MONEY = 260
START_HEAT = 15
PROOF_NEEDED = 100
LEADS_PER_RUN = 5
STAY_LIMIT = 12  # days in one country before people start asking questions
STAY_HEAT = 1.5  # per day after that
HOME_HEAT = 1.5  # per day in the home country: the case is there
WORK_DAYS, WORK_HEAT = 5, 7
QUIET_DAYS, QUIET_HEAT, QUIET_PAY = 5, 1, 0.4
HIDE_DAYS, HIDE_HEAT, HIDE_COST = 5, -16, 50
VISA_HEAT, ETA_HEAT, FREE_ENTRY_HEAT, EVIDENCE_HEAT = 9, 3, 4, 6
VISA_DAYS_VALID = 60
SHADY_COST, SHADY_DAYS, SHADY_RISK = 90, 1, 40
RISK_PER_HEAT = 0.45
CAUGHT_HEAT, CAUGHT_SHADY_HEAT, CAUGHT_DAYS = 12, 25, 2

PLAYING, WON, ARRESTED, TOO_LATE = "playing", "won", "arrested", "too_late"


@dataclass(frozen=True)
class Lead:
    """A piece of evidence that can be found in one country."""

    country: str
    name: str
    text: str
    proof: int
    cost: int
    days: int


@dataclass
class Permit:
    """Permission to enter a country; a Schengen visa covers the whole zone."""

    country: str
    expiry_day: int
    shady: bool = False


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


@dataclass
class FugitiveSession:
    """State and rules of one run. The same seed always gives the same leads."""

    engine: RuleEngine
    data_dir: str
    seed: Optional[int] = None
    day: int = 1
    money: int = START_MONEY
    heat: float = START_HEAT
    days_here: int = 0
    status: str = PLAYING
    permits: List[Permit] = field(default_factory=list)
    found: Set[str] = field(default_factory=set)
    log: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        with open(os.path.join(self.data_dir, "fugitive.json"), encoding="utf-8") as f:
            raw = json.load(f)
        self.home: str = raw["home"]
        self.wages: Dict[str, int] = {c: int(v["wage"]) for c, v in raw["countries"].items()}
        self.location: str = self.home
        self.rng = random.Random(self.seed)
        pool = [Lead(c, **v["evidence"]) for c, v in raw["countries"].items() if "evidence" in v]
        self.leads: Dict[str, Lead] = {lead.country: lead for lead in self._choose_leads(pool)}
        self.log.append("Viktor took the money. The police want you. Find proof and bring it home.")

    def _choose_leads(self, pool: List[Lead]) -> List[Lead]:
        """Random leads, but always a mix of easy and hard countries and enough proof in total."""
        while True:
            picked = self.rng.sample(pool, LEADS_PER_RUN)
            easy = sum(self.entry_type(lead.country) == ENTRY_VISA_FREE for lead in picked)
            zones = {self.engine.countries[lead.country].zone or lead.country for lead in picked}
            if 1 <= easy <= 2 and len(zones) >= 4 and sum(lead.proof for lead in picked) >= PROOF_NEEDED + 60:
                return picked

    # ------------------------------------------------------------- questions

    @property
    def proof(self) -> int:
        """Collected proof, 100 is enough for the court."""
        return sum(self.leads[c].proof for c in self.found)

    def entry_type(self, target: str) -> str:
        """What the hero's passport needs to enter target."""
        return self.engine.entry_type(self.home, target)

    def permit_for(self, target: str) -> Optional[Permit]:
        """A valid permit for target; an honest one is preferred to a shady one."""
        usable = [
            p for p in self.permits if p.expiry_day >= self.day + 1 and self.engine.same_zone(p.country, target)
        ]
        return min(usable, key=lambda p: p.shady) if usable else None

    def ticket_price(self, target: str) -> int:
        """Rough price by distance on the map."""
        a, b = self.engine.countries[self.location].map_pos, self.engine.countries[target].map_pos
        return 25 + 5 * round(math.dist(a, b) * 0.28 / 5)

    def crosses_border(self, target: str) -> bool:
        """Inside Schengen nobody checks passports."""
        return not self.engine.same_zone(self.location, target)

    def border_risk(self, target: str) -> int:
        """Chance (%) to be stopped at the border of target."""
        if not self.crosses_border(target):
            return 0
        risk = self.heat * RISK_PER_HEAT
        permit = self.permit_for(target)
        if permit is not None and permit.shady:
            risk += SHADY_RISK
        return min(95, round(risk))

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

    def days_before_attention(self) -> int:
        """How many quiet days are left in this country."""
        return 0 if self.location == self.home else max(0, STAY_LIMIT - self.days_here)

    def stay_heat(self, days: int) -> int:
        """Extra heat from spending days in the current country."""
        if self.location == self.home:
            return round(days * HOME_HEAT)
        return round(max(0, days - self.days_before_attention()) * STAY_HEAT)

    # --------------------------------------------------------------- options

    def local_options(self) -> List[Option]:
        """What can be done in the current country."""
        wage = self.wages[self.location]
        options = [
            self._option("work", "Work openly", WORK_DAYS, wage, WORK_HEAT),
            self._option("quiet", "Work quietly", QUIET_DAYS, 5 * round(wage * QUIET_PAY / 5), QUIET_HEAT),
            self._option("hide", "Lie low", HIDE_DAYS, -HIDE_COST, HIDE_HEAT),
        ]
        lead = self.leads.get(self.location)
        if lead is not None and self.location not in self.found:
            options.append(self._option("evidence", f"Get: {lead.name}", lead.days, -lead.cost, EVIDENCE_HEAT))
        return options

    def travel_options(self, target: str) -> List[Option]:
        """What can be done to reach target."""
        if target == self.location:
            return []
        options: List[Option] = []
        entry = self.entry_type(target)
        permit = self.permit_for(target)
        crossing = self.crosses_border(target)
        if crossing and entry != ENTRY_VISA_FREE:
            cost, days = self.visa_package(target)
            has_real = permit is not None and not permit.shady
            heat = ETA_HEAT if entry == ENTRY_ETA else VISA_HEAT
            name = self.engine.doc_name(ENTRY_TO_DOC[entry], target)
            options.append(
                self._option("visa", f"Apply: {name}", days, -cost, heat, "You already have it." if has_real else "")
            )
            if entry != ENTRY_ETA:
                options.append(
                    self._option(
                        "shady", "Shady visa", SHADY_DAYS, -SHADY_COST, 0, "You already have one." if permit else ""
                    )
                )
        blocked = "" if entry == ENTRY_VISA_FREE or permit or not crossing else "You need a permit first."
        heat = FREE_ENTRY_HEAT if entry == ENTRY_VISA_FREE and target != self.home else 0
        verb = "Fly to" if crossing else "Take a train to"
        options.append(
            self._option(
                "go", f"{verb} {self.engine.country_name(target)}", 1, -self.ticket_price(target), heat, blocked
            )
        )
        return options

    def _option(self, oid: str, label: str, days: int, money: int, heat: int, blocked: str = "") -> Option:
        if not blocked and money < 0 and self.money < -money:
            blocked = "Not enough money."
        return Option(oid, label, days, money, heat + self.stay_heat(days), not blocked, blocked)

    # --------------------------------------------------------------- actions

    def act(self, option_id: str, target: str = "") -> bool:
        """Do one thing. Returns False if it was impossible or went wrong at the border."""
        if self.status != PLAYING:
            return False
        options = self.local_options() + (self.travel_options(target) if target else [])
        option = next((o for o in options if o.id == option_id), None)
        if option is None or not option.enabled:
            return False
        risk = self.border_risk(target) if option_id == "go" else 0
        self.money += option.money
        self.day += option.days
        self.days_here += option.days
        self.heat = max(0.0, self.heat + option.heat)

        ok = True
        if option_id == "visa":
            self._add_permit(target, shady=False)
        elif option_id == "shady":
            self._add_permit(target, shady=True)
            self._note(f"You bought a shady visa for {self.engine.country_name(target)}.")
        elif option_id == "evidence":
            self.found.add(self.location)
            self._note(f"Evidence found: {self.leads[self.location].name}.")
        elif option_id == "go":
            ok = self._cross(target, risk)
        elif option_id == "hide":
            self._note("You stayed out of sight.")
        else:
            self._note(f"You earned ${option.money}.")
        self._check_end()
        return ok

    def _add_permit(self, target: str, shady: bool) -> None:
        self.permits = [p for p in self.permits if p.expiry_day >= self.day]
        self.permits.append(Permit(target, self.day + VISA_DAYS_VALID, shady))
        if not shady:
            name = self.engine.doc_name(ENTRY_TO_DOC[self.entry_type(target)], target)
            self._note(f"Ready: {name}.")

    def _cross(self, target: str, risk: int) -> bool:
        permit = self.permit_for(target) or next(
            (p for p in self.permits if self.engine.same_zone(p.country, target)), None
        )
        if self.rng.random() * 100 < risk:
            shady = permit is not None and permit.shady
            if shady and permit is not None:
                self.permits.remove(permit)
            self.heat += CAUGHT_SHADY_HEAT if shady else CAUGHT_HEAT
            self.day += CAUGHT_DAYS
            self.days_here += CAUGHT_DAYS
            self._note(
                "The border officer spotted the shady visa. You barely got away."
                if shady
                else "Stopped at the border and sent back."
            )
            return False
        self.location = target
        self.days_here = 0
        self._note(f"You are in {self.engine.country_name(target)}.")
        return True

    def _check_end(self) -> None:
        if self.heat >= 100:
            self.heat = 100
            self.status = ARRESTED
        elif self.day > HEARING_DAY:
            self.status = TOO_LATE
        elif self.location == self.home and self.proof >= PROOF_NEEDED:
            self.status = WON

    def _note(self, text: str) -> None:
        self.log.append(f"Day {self.day}: {text}")
