"""Shared data-driven rules engine for BORDER LINES (pure Python, no Pygame imports).

The engine models simplified real-world entry rules:
  * entry authorization by nationality (visa-free, ETA such as ESTA/UK ETA/K-ETA, e-visa, visa)
  * zones: a Schengen visa issued by any member state is valid for every member state
  * transit rules: the USA has no airside transit, so passing through it needs full entry papers
  * application chains: e.g. DS-160 -> embassy interview -> US visa
  * border checks: passport validity buffer, insurance coverage, bank balance, names and stamps
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from game.constants import (
    DECISION_APPROVE,
    DECISION_DENY,
    DECISION_REQUEST_DOC,
    REASON_DEADLINE_PASSED,
    REASON_EXPIRED,
    REASON_INSUFFICIENT_COVERAGE,
    REASON_INSUFFICIENT_FUNDS,
    REASON_INSUFFICIENT_VALIDITY,
    REASON_MISSING_DOC,
    REASON_MISSING_STAMP,
    REASON_OVER_BUDGET,
    REASON_VALID,
    REASON_WRONG_AUTH,
    REASON_WRONG_COUNTRY,
    REASON_WRONG_NAME,
)
from game.core.models import (
    ENTRY_E_VISA,
    ENTRY_ETA,
    ENTRY_TO_DOC,
    ENTRY_VISA,
    ENTRY_VISA_FREE,
    CountrySpec,
    DocumentInstance,
    DocumentSpec,
    TravelerState,
)

# Documents that authorize entry; presenting the wrong one is a "wrong authorization" error
AUTH_DOCS: Tuple[str, ...] = ("visa", "eta", "e_visa")


@dataclass(frozen=True)
class ValidationIssue:
    """A single rule violation discovered during validation."""

    code: str
    doc_type: str
    field_name: str
    message: str


@dataclass
class ValidationResult:
    """Output of RuleEngine.validate() shared by both Traveler and Consul campaigns."""

    passed: bool
    reasons: List[str] = field(default_factory=list)
    issues: List[ValidationIssue] = field(default_factory=list)

    @property
    def primary_code(self) -> str:
        """Return the primary canonical failure reason code, or REASON_VALID if passed."""
        if self.passed or not self.issues:
            return REASON_VALID
        return self.issues[0].code

    @property
    def expected_consul_decision(self) -> str:
        """Return the canonical decision expected from a border officer for this result."""
        if self.passed:
            return DECISION_APPROVE
        codes = {issue.code for issue in self.issues}
        if codes == {REASON_MISSING_DOC}:
            return DECISION_REQUEST_DOC
        return DECISION_DENY


class RuleEngine:
    """Data-driven border and visa validation engine powering both campaigns."""

    def __init__(
        self,
        countries: Dict[str, CountrySpec],
        documents: Dict[str, DocumentSpec],
    ) -> None:
        """Initialize the engine with loaded country and document catalogs."""
        self.countries: Dict[str, CountrySpec] = countries
        self.documents: Dict[str, DocumentSpec] = documents

    # ------------------------------------------------------------------ helpers

    def country_name(self, cid: str) -> str:
        """Return a display name for a country id."""
        c = self.countries.get(cid)
        return c.name if c else (cid.replace("_", " ").title() if cid else "Unspecified")

    def entry_type(self, origin: str, destination: str) -> str:
        """Return the authorization citizens of origin need to enter destination."""
        dest = self.countries.get(destination)
        if dest is None:
            return ENTRY_VISA
        orig = self.countries.get(origin)
        # Free movement inside a shared zone (e.g. a French citizen entering Germany)
        if orig is not None and orig.zone and orig.zone == dest.zone:
            return ENTRY_VISA_FREE
        return dest.entry_type_for(origin)

    def same_zone(self, a: str, b: str) -> bool:
        """True if countries a and b are identical or belong to the same visa zone."""
        if a == b:
            return True
        ca, cb = self.countries.get(a), self.countries.get(b)
        return bool(ca and cb and ca.zone and ca.zone == cb.zone)

    def target_matches(self, doc_type: str, doc_target: str, expected_target: str) -> bool:
        """A Schengen visa from any member state is accepted by every member state."""
        if doc_target == expected_target:
            return True
        return doc_type == "visa" and self.same_zone(doc_target, expected_target)

    def _rule_value(self, doc_type: str, target: str, key: str, default: Any) -> Any:
        country = self.countries.get(target)
        if country is not None:
            rule = country.rule(doc_type)
            if key in rule:
                return rule[key]
        return default

    def doc_name(self, doc_type: str, target: str = "") -> str:
        """Real-world name of a document, e.g. 'ESTA', 'DS-160 Form', 'Schengen Visa (C)'."""
        spec = self.documents.get(doc_type)
        default = spec.name if spec else doc_type
        return str(self._rule_value(doc_type, target, "name", default))

    def doc_issuer(self, doc_type: str, target: str = "") -> str:
        """Issuing authority for a document (country specific when overridden)."""
        spec = self.documents.get(doc_type)
        default = spec.issuer if spec else ""
        return str(self._rule_value(doc_type, target, "issuer", default))

    def doc_cost(self, doc_type: str, target: str = "", origin: str = "") -> int:
        """Fee in USD for doc_type issued for target, with nationality-based exceptions."""
        spec = self.documents.get(doc_type)
        default = spec.cost if spec else 0
        country = self.countries.get(target)
        if country is not None:
            by_origin = country.rule(doc_type).get("cost_by_origin", {})
            if origin and origin in by_origin:
                return int(by_origin[origin])
        return int(self._rule_value(doc_type, target, "cost", default))

    def doc_days(self, doc_type: str, target: str = "") -> int:
        """Processing time in days."""
        spec = self.documents.get(doc_type)
        default = spec.processing_days if spec else 0
        return int(self._rule_value(doc_type, target, "days", default))

    def doc_validity(self, doc_type: str, target: str = "") -> int:
        """How many days a freshly issued document stays valid."""
        spec = self.documents.get(doc_type)
        default = spec.validity_days if spec else 30
        return int(self._rule_value(doc_type, target, "validity_days", default))

    def doc_prerequisites(self, doc_type: str, target: str = "") -> List[str]:
        """Documents that must already be held (and valid) before applying for doc_type."""
        spec = self.documents.get(doc_type)
        prereqs = list(spec.prerequisites) if spec else []
        country = self.countries.get(target)
        if country is not None:
            for p in country.rule(doc_type).get("prerequisites", []):
                if p not in prereqs:
                    prereqs.append(str(p))
        return prereqs

    def describe_doc(self, doc: DocumentInstance) -> str:
        """Human label for a concrete document, e.g. 'Schengen Visa (C) — issued by France'."""
        name = self.doc_name(doc.doc_type, doc.target_country)
        return name

    # --------------------------------------------------------- requirements

    def get_required_documents(
        self,
        origin: str,
        destination: str,
        transit_countries: Optional[List[str]] = None,
        active_doc_filter: Optional[Tuple[str, ...]] = None,
    ) -> List[Tuple[str, str]]:
        """Return a list of (doc_type, target_country_id) the border will check.

        target_country_id is '' for documents that are not issued for a specific country.
        """
        if destination not in self.countries:
            raise ValueError(f"Unknown destination country: {destination}")

        dest_spec = self.countries[destination]
        required: List[Tuple[str, str]] = []

        def add(doc_id: str, target_country: str) -> None:
            if active_doc_filter is not None and doc_id not in active_doc_filter:
                return
            spec = self.documents.get(doc_id)
            target = target_country if (spec and spec.target_country_specific) else ""
            if (doc_id, target) not in required:
                required.append((doc_id, target))

        for doc_id in dest_spec.required_documents:
            add(doc_id, destination)

        entry = self.entry_type(origin, destination)
        if entry in ENTRY_TO_DOC:
            add(ENTRY_TO_DOC[entry], destination)
        if entry == ENTRY_VISA:
            for doc_id in dest_spec.visa_border_documents:
                add(doc_id, destination)

        # Transit: countries without airside transit (USA) demand full entry authorization
        for transit_id in transit_countries or []:
            transit_spec = self.countries.get(transit_id)
            if transit_spec is None or transit_spec.transit_rule != "full_entry":
                continue
            t_entry = self.entry_type(origin, transit_id)
            if t_entry in ENTRY_TO_DOC:
                add(ENTRY_TO_DOC[t_entry], transit_id)

        return required

    def can_apply_for_document(
        self,
        state: TravelerState,
        doc_type: str,
        target_country: str = "",
        extra: Optional[Dict[str, Any]] = None,
    ) -> Tuple[bool, str]:
        """Check whether a traveler may apply for doc_type right now (eligibility + prerequisites)."""
        if doc_type not in self.documents:
            return False, f"Unknown document type '{doc_type}'."

        doc_spec = self.documents[doc_type]
        effective_target = target_country or state.destination
        name = self.doc_name(doc_type, effective_target if doc_spec.target_country_specific else "")
        origin_name = self.country_name(state.origin)
        target_name = self.country_name(effective_target)

        # Eligibility for entry authorizations depends on nationality
        if doc_type in AUTH_DOCS:
            entry = self.entry_type(state.origin, effective_target)
            needed = ENTRY_TO_DOC.get(entry, "")
            if needed != doc_type:
                if entry == ENTRY_VISA_FREE:
                    return False, f"Not needed: {origin_name} citizens enter {target_name} visa-free."
                if doc_type == "eta":
                    return (
                        False,
                        f"Not eligible: {origin_name} citizens cannot use {name}. "
                        f"{target_name} requires a {self.doc_name(needed, effective_target)}.",
                    )
                return (
                    False,
                    f"Not needed: {origin_name} citizens only need a "
                    f"{self.doc_name(needed, effective_target)} for {target_name}.",
                )

        for prereq_id in self.doc_prerequisites(doc_type, effective_target):
            prereq_spec = self.documents.get(prereq_id)
            if prereq_spec is None:
                continue
            p_target = effective_target if prereq_spec.target_country_specific else ""
            prereq_name = self.doc_name(prereq_id, p_target)
            candidates = [
                d
                for d in state.documents
                if d.doc_type == prereq_id
                and (not prereq_spec.target_country_specific or d.target_country == p_target)
            ]
            if not candidates:
                return False, f"Cannot apply for {name}: you need a {prereq_name} first."
            latest = candidates[-1]
            if latest.expiry_day < state.current_day:
                return (
                    False,
                    f"Cannot apply for {name}: your {prereq_name} expired on Day {latest.expiry_day}.",
                )
            dest_spec = self.countries.get(effective_target)
            if prereq_id == "travel_insurance" and dest_spec and dest_spec.min_insurance_coverage:
                coverage = int(latest.extra_data.get("coverage", 0))
                if coverage < dest_spec.min_insurance_coverage:
                    return (
                        False,
                        f"Cannot apply for {name}: your insurance covers only EUR {coverage:,}, "
                        f"the consulate requires EUR {dest_spec.min_insurance_coverage:,}.",
                    )
            if prereq_id == "bank_statement" and dest_spec and dest_spec.min_bank_balance:
                balance = int(latest.extra_data.get("balance", state.declared_bank_balance))
                if balance < dest_spec.min_bank_balance:
                    return (
                        False,
                        f"Cannot apply for {name}: bank balance ${balance} is below "
                        f"the required ${dest_spec.min_bank_balance}.",
                    )

        return True, "Prerequisites satisfied."

    # ------------------------------------------------------------ validation

    def validate(
        self,
        applicant_or_traveler_state: TravelerState,
        destination: str,
        date: int,
        active_doc_filter: Optional[Tuple[str, ...]] = None,
    ) -> ValidationResult:
        """Validate a traveler or applicant against all border rules for destination on date."""
        state = applicant_or_traveler_state
        issues: List[ValidationIssue] = []

        if destination not in self.countries:
            issues.append(
                ValidationIssue(
                    code=REASON_WRONG_COUNTRY,
                    doc_type="destination",
                    field_name="destination",
                    message=f"Destination country '{destination}' does not exist in the border registry.",
                )
            )
            return ValidationResult(passed=False, reasons=[i.message for i in issues], issues=issues)

        dest_spec = self.countries[destination]

        # 1. Schedule and budget (Traveler campaign)
        if date > state.deadline_day:
            issues.append(
                ValidationIssue(
                    code=REASON_DEADLINE_PASSED,
                    doc_type="schedule",
                    field_name="current_day",
                    message=(
                        f"Departure deadline missed: you left on Day {date}, "
                        f"but the deadline was Day {state.deadline_day}."
                    ),
                )
            )
        if state.budget < 0:
            issues.append(
                ValidationIssue(
                    code=REASON_OVER_BUDGET,
                    doc_type="budget",
                    field_name="budget",
                    message=f"Budget exceeded: balance is ${state.budget}.",
                )
            )

        # 2. Documents demanded at this border
        required_docs = self.get_required_documents(
            origin=state.origin,
            destination=destination,
            transit_countries=state.transit_countries,
            active_doc_filter=active_doc_filter,
        )

        checked: List[int] = []
        for req_doc_type, expected_target in required_docs:
            doc_spec = self.documents[req_doc_type]
            matching = [d for d in state.documents if d.doc_type == req_doc_type]
            if expected_target:
                matching_target = [
                    d for d in matching if self.target_matches(req_doc_type, d.target_country, expected_target)
                ]
                # Transit docs must not be "borrowed" for another country and vice versa
                if req_doc_type in AUTH_DOCS:
                    other_needs = {
                        t for (dt, t) in required_docs if dt == req_doc_type and t != expected_target
                    }
                    leftovers = [d for d in matching if d.target_country not in other_needs]
                    matching = matching_target or leftovers
                else:
                    matching = matching_target or matching

            if not matching:
                req_name = self.doc_name(req_doc_type, expected_target)
                where = ""
                if expected_target and expected_target != destination:
                    where = f" for {self.country_name(expected_target)}"
                wrong_auth = None
                if req_doc_type in AUTH_DOCS:
                    wrong_auth = next(
                        (
                            d
                            for d in state.documents
                            if d.doc_type in AUTH_DOCS
                            and d.doc_type != req_doc_type
                            and d.target_country == expected_target
                        ),
                        None,
                    )
                if wrong_auth is not None:
                    shown = self.doc_name(wrong_auth.doc_type, wrong_auth.target_country)
                    issues.append(
                        ValidationIssue(
                            code=REASON_WRONG_AUTH,
                            doc_type=wrong_auth.doc_type,
                            field_name="document",
                            message=(
                                f"{self.country_name(state.origin)} citizens are not eligible for {shown}: "
                                f"a {req_name}{where} is required."
                            ),
                        )
                    )
                    checked.append(id(wrong_auth))
                else:
                    issues.append(
                        ValidationIssue(
                            code=REASON_MISSING_DOC,
                            doc_type=req_doc_type,
                            field_name="document",
                            message=f"Missing required document: {req_name}{where}.",
                        )
                    )
                continue

            doc = matching[-1]
            checked.append(id(doc))
            self._validate_single_document(
                doc=doc,
                doc_spec=doc_spec,
                state=state,
                dest_spec=dest_spec,
                expected_target=expected_target,
                date=date,
                issues=issues,
            )

        # 3. Consul desk: every presented paper is inspected, not only the required ones
        if active_doc_filter is not None:
            for doc in state.documents:
                if id(doc) in checked or doc.doc_type not in active_doc_filter:
                    continue
                doc_spec = self.documents.get(doc.doc_type)
                if not doc_spec:
                    continue
                if doc.target_country in state.transit_countries:
                    continue
                expected_target = destination if doc_spec.target_country_specific else ""
                self._validate_single_document(
                    doc=doc,
                    doc_spec=doc_spec,
                    state=state,
                    dest_spec=dest_spec,
                    expected_target=expected_target,
                    date=date,
                    issues=issues,
                )

        reasons = [issue.message for issue in issues]
        return ValidationResult(passed=len(issues) == 0, reasons=reasons, issues=issues)

    def _validate_single_document(
        self,
        doc: DocumentInstance,
        doc_spec: DocumentSpec,
        state: TravelerState,
        dest_spec: CountrySpec,
        expected_target: str,
        date: int,
        issues: List[ValidationIssue],
    ) -> None:
        """Inspect a single document for name, stamp, country, expiry, and value errors."""
        name = self.doc_name(doc.doc_type, doc.target_country)

        if doc.owner_name.strip().lower() != state.name.strip().lower():
            issues.append(
                ValidationIssue(
                    code=REASON_WRONG_NAME,
                    doc_type=doc.doc_type,
                    field_name="owner_name",
                    message=f"{name} name mismatch: issued to '{doc.owner_name}', but the traveler is '{state.name}'.",
                )
            )

        if doc_spec.requires_stamp and not doc.stamped:
            issues.append(
                ValidationIssue(
                    code=REASON_MISSING_STAMP,
                    doc_type=doc.doc_type,
                    field_name="stamped",
                    message=f"{name} is missing its official stamp.",
                )
            )

        if doc_spec.target_country_specific and expected_target:
            if not self.target_matches(doc.doc_type, doc.target_country, expected_target):
                issues.append(
                    ValidationIssue(
                        code=REASON_WRONG_COUNTRY,
                        doc_type=doc.doc_type,
                        field_name="target_country",
                        message=(
                            f"{name} is valid for {self.country_name(doc.target_country)}, "
                            f"not for {self.country_name(expected_target)}."
                        ),
                    )
                )

        if doc.expiry_day < date:
            issues.append(
                ValidationIssue(
                    code=REASON_EXPIRED,
                    doc_type=doc.doc_type,
                    field_name="expiry_day",
                    message=f"{name} expired on Day {doc.expiry_day} (travel date is Day {date}).",
                )
            )
        elif doc.doc_type == "passport":
            min_valid_until = date + dest_spec.passport_min_validity_days
            if doc.expiry_day < min_valid_until:
                issues.append(
                    ValidationIssue(
                        code=REASON_INSUFFICIENT_VALIDITY,
                        doc_type="passport",
                        field_name="expiry_day",
                        message=(
                            f"Passport expires on Day {doc.expiry_day}, but {dest_spec.name} requires "
                            f"{dest_spec.passport_min_validity_days} more days of validity after arrival "
                            f"(valid until Day {min_valid_until} or later)."
                        ),
                    )
                )

        if doc.doc_type == "travel_insurance" and dest_spec.min_insurance_coverage:
            coverage = int(doc.extra_data.get("coverage", 0))
            if coverage < dest_spec.min_insurance_coverage:
                issues.append(
                    ValidationIssue(
                        code=REASON_INSUFFICIENT_COVERAGE,
                        doc_type="travel_insurance",
                        field_name="coverage",
                        message=(
                            f"Insurance covers EUR {coverage:,}; {dest_spec.name} requires at least "
                            f"EUR {dest_spec.min_insurance_coverage:,} of medical coverage."
                        ),
                    )
                )

        if doc.doc_type == "bank_statement" and dest_spec.min_bank_balance:
            balance = int(doc.extra_data.get("balance", state.declared_bank_balance))
            if balance < dest_spec.min_bank_balance:
                issues.append(
                    ValidationIssue(
                        code=REASON_INSUFFICIENT_FUNDS,
                        doc_type="bank_statement",
                        field_name="balance",
                        message=(
                            f"Bank balance ${balance} is below {dest_spec.name}'s minimum of "
                            f"${dest_spec.min_bank_balance}."
                        ),
                    )
                )
