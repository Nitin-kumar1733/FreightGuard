"""
LangGraph workflow nodes.

Each node is a function that takes state, performs operations,
and returns updated state.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from sqlalchemy.orm import Session

from app.agent.state import FreightBillWorkflowState, add_workflow_event
from app.services.matching.carrier_matcher import CarrierMatcher
from app.core.constants import (
    ConfidenceThresholds,
    ReviewPriorityConfig,
)
from app.core.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _to_decimal(value: Any, default: str = "0") -> Decimal:
    try:
        if value is None or value == "":
            return Decimal(default)
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(default)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _parse_bill_date(value: Any) -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def _dedupe_messages(messages: List[str]) -> List[str]:
    seen = set()
    deduped: List[str] = []
    for msg in messages:
        if not msg:
            continue
        norm = str(msg).strip()
        if norm and norm not in seen:
            seen.add(norm)
            deduped.append(norm)
    return deduped


def _append_unique(target: List[str], message: str) -> None:
    if message and message not in target:
        target.append(message)


def _contains_any(text: str, keywords: List[str]) -> bool:
    text_l = str(text).lower()
    return any(keyword in text_l for keyword in keywords)


def _normalize_status(value: Any) -> str:
    """
    Normalize enum/string-like status values to a simple lowercase token.
    Examples:
    - ContractStatus.ACTIVE -> active
    - ACTIVE -> active
    - active -> active
    """
    if value is None:
        return ""
    if hasattr(value, "value"):
        value = getattr(value, "value")
    text = str(value).strip().lower()
    if "." in text:
        text = text.split(".")[-1]
    return text


def _find_best_contract_candidate(state: FreightBillWorkflowState) -> Optional[Dict[str, Any]]:
    matched_contract_id = state.get("matched_contract_id")
    for candidate in state.get("contract_candidates", []) or []:
        if candidate.get("contract_id") == matched_contract_id:
            return candidate
    return None


def _resolve_contract_pricing(
    best_candidate: Dict[str, Any],
    bill_data: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Resolve expected pricing from matched contract candidate.

    Supports:
    - regular per-kg contracts
    - FTL contracts with alternate per-kg billing
    - min charge logic
    - revised fuel surcharge logic

    Defensive implementation:
    pricing fields may live either at the top level or inside nested
    rate-card-like objects returned by the matcher.
    """

    def _pick(*keys: str):
        sources = [
            best_candidate,
            best_candidate.get("rate_card_entry") or {},
            best_candidate.get("matched_rate_card") or {},
            best_candidate.get("rate_card_match") or {},
            best_candidate.get("matched_rate") or {},
            best_candidate.get("contract") or {},
        ]
        for key in keys:
            for src in sources:
                if isinstance(src, dict) and key in src and src.get(key) is not None:
                    return src.get(key)
        return None

    billed_weight = _to_decimal(bill_data.get("billed_weight_kg", 0))
    billed_unit = (bill_data.get("billing_unit") or "kg").lower()
    bill_date = _parse_bill_date(bill_data.get("bill_date"))

    min_charge = _to_decimal(_pick("min_charge"), "0")
    rate_per_kg = _pick("rate_per_kg")
    alternate_rate_per_kg = _pick("alternate_rate_per_kg")
    rate_per_unit = _pick("rate_per_unit")
    unit = _pick("unit")
    unit_capacity_kg = _pick("unit_capacity_kg")

    contract_billing_unit = unit
    expected_rate_per_kg: Optional[Decimal] = None
    expected_base_charge: Optional[Decimal] = None
    expected_fuel_surcharge: Optional[Decimal] = None
    used_alternate_rate = False
    effective_pricing_basis = None

    # Standard per-kg contract
    if rate_per_kg is not None:
        expected_rate_per_kg = _to_decimal(rate_per_kg)
        calculated = billed_weight * expected_rate_per_kg
        expected_base_charge = max(calculated, min_charge) if min_charge > 0 else calculated
        contract_billing_unit = contract_billing_unit or "kg"
        effective_pricing_basis = "rate_per_kg"

    # FTL contract with valid alternate per-kg billing
    elif billed_unit == "kg" and alternate_rate_per_kg is not None:
        expected_rate_per_kg = _to_decimal(alternate_rate_per_kg)
        calculated = billed_weight * expected_rate_per_kg
        expected_base_charge = max(calculated, min_charge) if min_charge > 0 else calculated
        used_alternate_rate = True
        contract_billing_unit = contract_billing_unit or "FTL"
        effective_pricing_basis = "alternate_rate_per_kg"

    # Unit-based only contract
    elif rate_per_unit is not None:
        expected_base_charge = _to_decimal(rate_per_unit)
        contract_billing_unit = contract_billing_unit or "unit"
        effective_pricing_basis = "rate_per_unit"

    fuel_percent = _pick("fuel_surcharge_percent")
    revised_on = _pick("revised_on")
    revised_fuel_percent = _pick("revised_fuel_surcharge_percent")

    applicable_fuel_percent = None
    if revised_on and revised_fuel_percent is not None and bill_date:
        revised_date = _parse_bill_date(revised_on)
        if revised_date and bill_date >= revised_date:
            applicable_fuel_percent = _to_decimal(revised_fuel_percent)

    if applicable_fuel_percent is None and fuel_percent is not None:
        applicable_fuel_percent = _to_decimal(fuel_percent)

    if applicable_fuel_percent is not None and expected_base_charge is not None:
        expected_fuel_surcharge = (
            expected_base_charge * applicable_fuel_percent / Decimal("100")
        )

    billed_rate = _to_decimal(bill_data.get("rate_per_kg", 0))
    rate_variance_percent = 0.0
    if expected_rate_per_kg is not None and expected_rate_per_kg > 0:
        rate_variance_percent = _safe_float(
            abs((billed_rate - expected_rate_per_kg) / expected_rate_per_kg) * Decimal("100")
        )

    return {
        "expected_rate_per_kg": expected_rate_per_kg,
        "expected_base_charge": expected_base_charge,
        "expected_fuel_surcharge": expected_fuel_surcharge,
        "contract_billing_unit": contract_billing_unit,
        "used_alternate_rate": used_alternate_rate,
        "alternate_rate_available": alternate_rate_per_kg is not None,
        "rate_variance_percent": rate_variance_percent,
        "applicable_fuel_percent": _safe_float(applicable_fuel_percent, 0.0)
        if applicable_fuel_percent is not None
        else None,
        "effective_pricing_basis": effective_pricing_basis,
        "unit_capacity_kg": _safe_float(unit_capacity_kg, None)
        if unit_capacity_kg is not None
        else None,
    }


# ---------------------------------------------------------------------------
# Workflow nodes
# ---------------------------------------------------------------------------

def match_carrier_node(state: FreightBillWorkflowState, db: Session) -> FreightBillWorkflowState:
    """
    Match carrier from freight bill data.

    Uses CarrierMatcher to find the best carrier match.
    """
    logger.info(f"[{state['freight_bill_id']}] Matching carrier")

    bill_data = state["bill_data"]
    matcher = CarrierMatcher(db)

    result = matcher.match(
        carrier_id=bill_data.get("carrier_id"),
        carrier_name_raw=bill_data["carrier_name"],
        use_llm=True,
    )

    state["carrier_match_result"] = result.to_dict()
    state["matched_carrier_id"] = result.matched_carrier_id
    state["carrier_match_confidence"] = float(result.confidence)
    state["carrier_match_method"] = result.method.value
    state["carrier_match_evidence"] = result.evidence

    add_workflow_event(
        state,
        "match_carrier",
        "carrier_matched",
        {
            "carrier_id": result.matched_carrier_id,
            "confidence": float(result.confidence),
            "method": result.method.value,
        },
    )

    state["current_node"] = "match_carrier"
    state["next_node"] = "match_contract"

    logger.info(
        f"[{state['freight_bill_id']}] Carrier matched: "
        f"{result.matched_carrier_id} (confidence: {result.confidence})"
    )

    return state


def match_contract_node(state: FreightBillWorkflowState, db: Session) -> FreightBillWorkflowState:
    """
    Match contract from carrier and bill data.

    Uses ContractMatcher to find contracts by carrier/lane/date.
    Preserves full rate-card fields so downstream pricing validation
    can correctly handle alternate billing and revisions.
    """
    logger.info(f"[{state['freight_bill_id']}] Matching contract")

    from app.core.matchers import ContractMatcher

    bill_data = state["bill_data"]
    carrier_id = state.get("matched_carrier_id")

    if not carrier_id:
        state["contract_match_result"] = {}
        state["matched_contract_id"] = None
        state["contract_match_confidence"] = 0.0
        state["contract_candidates"] = []
        state["contract_match_evidence"] = {"status": "no_carrier_match"}
    else:
        matcher = ContractMatcher(db)
        bill_date = _parse_bill_date(bill_data.get("bill_date"))

        matches = matcher.find_matching_contracts(
            carrier_id=carrier_id,
            lane=bill_data.get("lane", ""),
            bill_date=bill_date,
        )

        serialized_matches = []
        for m in matches:
            item = m.to_dict()

            rate_card = (
                getattr(m, "rate_card_entry", None)
                or getattr(m, "matched_rate_card", None)
                or getattr(m, "rate_card_match", None)
                or {}
            )

            if hasattr(rate_card, "to_dict"):
                rate_card = rate_card.to_dict()
            if not isinstance(rate_card, dict):
                rate_card = {}

            for field in [
                "rate_per_kg",
                "rate_per_unit",
                "alternate_rate_per_kg",
                "min_charge",
                "fuel_surcharge_percent",
                "unit",
                "unit_capacity_kg",
                "revised_on",
                "revised_fuel_surcharge_percent",
                "lane",
                "description",
            ]:
                if item.get(field) is None and rate_card.get(field) is not None:
                    item[field] = rate_card[field]

            if rate_card:
                item["rate_card_entry"] = rate_card

            contract_obj = getattr(m, "contract", None)
            if contract_obj is not None:
                if item.get("status") is None:
                    item["status"] = getattr(contract_obj, "status", None)
                if item.get("effective_date") is None and getattr(contract_obj, "effective_date", None):
                    item["effective_date"] = str(getattr(contract_obj, "effective_date"))
                if item.get("expiry_date") is None and getattr(contract_obj, "expiry_date", None):
                    item["expiry_date"] = str(getattr(contract_obj, "expiry_date"))

            serialized_matches.append(item)

        state["contract_candidates"] = serialized_matches

        if matches:
            best_match, confidence = matcher.select_best_contract(
                matches,
                billed_rate=_to_decimal(bill_data.get("rate_per_kg", 0)),
            )

            if best_match:
                state["matched_contract_id"] = best_match.contract.id
                state["contract_match_confidence"] = confidence
                state["contract_match_evidence"] = {
                    "status": "matched",
                    "contract_id": best_match.contract.id,
                    "reason": best_match.reason,
                    "num_candidates": len(matches),
                }
            else:
                state["matched_contract_id"] = None
                state["contract_match_confidence"] = 0.0
                state["contract_match_evidence"] = {"status": "no_match"}
        else:
            state["matched_contract_id"] = None
            state["contract_match_confidence"] = 0.0
            state["contract_match_evidence"] = {"status": "no_contracts_found"}

    add_workflow_event(
        state,
        "match_contract",
        "contract_matched",
        {
            "contract_id": state["matched_contract_id"],
            "confidence": state["contract_match_confidence"],
            "num_candidates": len(state["contract_candidates"]),
        },
    )

    state["current_node"] = "match_contract"
    state["next_node"] = "match_shipment"

    return state


def match_shipment_node(state: FreightBillWorkflowState, db: Session) -> FreightBillWorkflowState:
    """
    Match shipment from bill data.

    Uses ShipmentMatcher to find shipments and calculate prior billed weight.
    """
    logger.info(f"[{state['freight_bill_id']}] Matching shipment")

    from app.core.matchers import ShipmentMatcher

    bill_data = state["bill_data"]
    carrier_id = state.get("matched_carrier_id")

    state["matched_shipment_id"] = None
    state["matched_bol_id"] = None
    state["actual_weight_kg"] = None

    if not carrier_id:
        state["shipment_match_result"] = {}
        state["shipment_match_confidence"] = 0.5
        state["prior_billed_weight_kg"] = 0.0
        state["total_allowed_weight_kg"] = 0.0
        state["shipment_match_evidence"] = {"status": "no_carrier_match"}
    else:
        matcher = ShipmentMatcher(db)
        bill_date = _parse_bill_date(bill_data.get("bill_date"))

        shipment = matcher.find_shipment(
            shipment_reference=bill_data.get("shipment_reference"),
            carrier_id=carrier_id,
            lane=bill_data.get("lane", ""),
            bill_date=bill_date,
        )

        if shipment:
            state["matched_shipment_id"] = shipment.id
            state["shipment_match_confidence"] = (
                1.0 if bill_data.get("shipment_reference") else 0.85
            )
            state["total_allowed_weight_kg"] = float(shipment.total_weight_kg)

            prior_billed = matcher.calculate_prior_billed_weight(
                shipment.id,
                current_bill_id=state["freight_bill_id"],
            )
            state["prior_billed_weight_kg"] = float(prior_billed)

            bols = matcher.get_bol_for_shipment(shipment.id)
            if bols:
                state["matched_bol_id"] = bols[0].id
                state["actual_weight_kg"] = float(bols[0].actual_weight_kg)

            state["shipment_match_evidence"] = {
                "status": "matched",
                "shipment_id": shipment.id,
                "total_weight_kg": float(shipment.total_weight_kg),
                "prior_billed_kg": float(prior_billed),
            }
        else:
            state["shipment_match_confidence"] = 0.5
            state["prior_billed_weight_kg"] = 0.0
            state["total_allowed_weight_kg"] = 0.0
            state["shipment_match_evidence"] = {"status": "no_match"}

    add_workflow_event(
        state,
        "match_shipment",
        "shipment_matched",
        {
            "shipment_id": state.get("matched_shipment_id"),
            "confidence": state["shipment_match_confidence"],
        },
    )

    state["current_node"] = "match_shipment"
    state["next_node"] = "validate"

    return state


def validate_node(state: FreightBillWorkflowState, db: Session) -> FreightBillWorkflowState:
    """
    Run all validation rules.

    Uses WeightValidator, RateValidator, and DuplicateValidator.
    Adds soft/hard validation flags so decisioning can distinguish
    ambiguity from clear violations.
    """
    logger.info(f"[{state['freight_bill_id']}] Running validation")

    from app.core.validators import WeightValidator, RateValidator, DuplicateValidator
    from app.repositories.freight_bill import FreightBillRepository

    bill_data = state["bill_data"]
    errors: List[str] = []
    warnings: List[str] = []
    hard_flags: List[str] = []
    soft_flags: List[str] = []

    def _candidate_get(candidate: Dict[str, Any], *keys: str) -> Any:
        nested_sources = [
            candidate,
            candidate.get("rate_card_entry") or {},
            candidate.get("matched_rate_card") or {},
            candidate.get("rate_card_match") or {},
            candidate.get("matched_rate") or {},
            candidate.get("contract") or {},
        ]
        for key in keys:
            for src in nested_sources:
                if isinstance(src, dict) and key in src and src.get(key) is not None:
                    return src.get(key)
        return None

    # ------------------------------------------------------------------
    # 1. Duplicate detection
    # ------------------------------------------------------------------
    freight_bill_repo = FreightBillRepository(db)
    duplicate = freight_bill_repo.find_duplicate(
        state.get("matched_carrier_id"),
        bill_data.get("bill_number"),
        exclude_bill_id=state["freight_bill_id"],
    )

    dup_result = DuplicateValidator.validate(
        carrier_id=state.get("matched_carrier_id"),
        bill_number=bill_data.get("bill_number", ""),
        existing_bill_id=str(duplicate.id) if duplicate else None,
    )

    state["duplicate_detection"] = {
        "is_duplicate": dup_result.details.get("duplicate_detected", False)
    }
    state["duplicate_evidence"] = dup_result.details

    if state["duplicate_detection"]["is_duplicate"]:
        hard_flags.append("DUPLICATE_BILL")

    errors.extend(dup_result.errors or [])
    warnings.extend(dup_result.warnings or [])

    # ------------------------------------------------------------------
    # 2. Weight validation
    # ------------------------------------------------------------------
    actual_weight = state.get("actual_weight_kg")
    weight_result = WeightValidator.validate(
        billed_weight_kg=_to_decimal(bill_data.get("billed_weight_kg", 0)),
        actual_weight_kg=_to_decimal(actual_weight) if actual_weight is not None else None,
        prior_billed_weight_kg=_to_decimal(state.get("prior_billed_weight_kg", 0)),
        total_allowed_weight_kg=(
            _to_decimal(state.get("total_allowed_weight_kg", 0))
            if state.get("total_allowed_weight_kg")
            else None
        ),
    )

    state["weight_validation"] = {"status": weight_result.status}
    state["weight_validation_evidence"] = weight_result.details or {}

    for msg in weight_result.errors or []:
        errors.append(msg)
        if _contains_any(msg, ["over-billing", "exceeds", "exceed", "delivered"]):
            hard_flags.append("OVER_BILLING")

    for msg in weight_result.warnings or []:
        warnings.append(msg)
        if _contains_any(msg, ["variance", "mismatch"]):
            soft_flags.append("WEIGHT_MISMATCH")

    # ------------------------------------------------------------------
    # 3. Rate / contract-basis validation
    # ------------------------------------------------------------------
    best_candidate = _find_best_contract_candidate(state)
    billed_unit = (bill_data.get("billing_unit") or "kg").lower()

    if state.get("matched_contract_id") and best_candidate:
        pricing = _resolve_contract_pricing(best_candidate, bill_data)

        min_charge = _to_decimal(_candidate_get(best_candidate, "min_charge"), "0")
        contract_billing_unit = pricing.get("contract_billing_unit") or _candidate_get(best_candidate, "unit") or "kg"
        expected_rate_per_kg = pricing.get("expected_rate_per_kg")
        expected_base_charge = pricing.get("expected_base_charge")
        expected_fuel_surcharge = pricing.get("expected_fuel_surcharge")
        used_alternate_rate = bool(pricing.get("used_alternate_rate"))
        alternate_rate_available = bool(pricing.get("alternate_rate_available"))
        applicable_fuel_percent = pricing.get("applicable_fuel_percent")

        direct_rate_per_kg = _candidate_get(best_candidate, "rate_per_kg")
        alternate_rate_per_kg = _candidate_get(best_candidate, "alternate_rate_per_kg")
        rate_per_unit = _candidate_get(best_candidate, "rate_per_unit")
        fuel_surcharge_percent = _candidate_get(best_candidate, "fuel_surcharge_percent")
        revised_on = _candidate_get(best_candidate, "revised_on")
        revised_fuel_percent = _candidate_get(best_candidate, "revised_fuel_surcharge_percent")

        billed_weight = _to_decimal(bill_data.get("billed_weight_kg", 0))
        bill_date = _parse_bill_date(bill_data.get("bill_date"))

        if expected_rate_per_kg is None:
            if direct_rate_per_kg is not None:
                expected_rate_per_kg = _to_decimal(direct_rate_per_kg)
            elif billed_unit == "kg" and alternate_rate_per_kg is not None:
                expected_rate_per_kg = _to_decimal(alternate_rate_per_kg)
                used_alternate_rate = True

        if expected_base_charge is None:
            if expected_rate_per_kg is not None:
                calc = billed_weight * expected_rate_per_kg
                expected_base_charge = max(calc, min_charge) if min_charge > 0 else calc
            elif rate_per_unit is not None:
                expected_base_charge = _to_decimal(rate_per_unit)

        if applicable_fuel_percent is None:
            revised_date = _parse_bill_date(revised_on) if revised_on else None
            if revised_date and revised_fuel_percent is not None and bill_date and bill_date >= revised_date:
                applicable_fuel_percent = _safe_float(revised_fuel_percent, None)
            elif fuel_surcharge_percent is not None:
                applicable_fuel_percent = _safe_float(fuel_surcharge_percent, None)

        if expected_fuel_surcharge is None and expected_base_charge is not None and applicable_fuel_percent is not None:
            expected_fuel_surcharge = (
                expected_base_charge * Decimal(str(applicable_fuel_percent)) / Decimal("100")
            )

        rate_result = RateValidator.validate(
            billed_rate_per_kg=_to_decimal(bill_data.get("rate_per_kg", 0)),
            contract_rate_per_kg=expected_rate_per_kg,
            billed_base_charge=_to_decimal(bill_data.get("base_charge", 0)),
            expected_base_charge=expected_base_charge,
            billed_fuel_surcharge=_to_decimal(bill_data.get("fuel_surcharge", 0)),
            expected_fuel_surcharge=expected_fuel_surcharge,
        )

        rate_evidence = dict(rate_result.details or {})

        billed_rate = _to_decimal(bill_data.get("rate_per_kg", 0))
        if expected_rate_per_kg is not None and expected_rate_per_kg > 0:
            computed_rate_variance = _safe_float(
                abs((billed_rate - expected_rate_per_kg) / expected_rate_per_kg) * Decimal("100")
            )
        else:
            computed_rate_variance = _safe_float(rate_evidence.get("rate_variance_percent"), 0.0)

        billed_base_charge = _to_decimal(bill_data.get("base_charge", 0))
        if expected_base_charge is not None and expected_base_charge > 0:
            computed_base_variance = _safe_float(
                abs((billed_base_charge - expected_base_charge) / expected_base_charge) * Decimal("100")
            )
        else:
            computed_base_variance = _safe_float(rate_evidence.get("base_charge_variance_percent"), 0.0)

        billed_fuel = _to_decimal(bill_data.get("fuel_surcharge", 0))
        if expected_fuel_surcharge is not None and expected_fuel_surcharge > 0:
            computed_fuel_variance = _safe_float(
                abs((billed_fuel - expected_fuel_surcharge) / expected_fuel_surcharge) * Decimal("100")
            )
        else:
            computed_fuel_variance = _safe_float(rate_evidence.get("fuel_surcharge_variance_percent"), 0.0)

        rate_evidence.update(
            {
                "contract_billing_unit": contract_billing_unit,
                "billed_billing_unit": billed_unit,
                "used_alternate_rate": used_alternate_rate,
                "expected_rate_per_kg": _safe_float(expected_rate_per_kg, None)
                if expected_rate_per_kg is not None
                else None,
                "expected_base_charge": _safe_float(expected_base_charge, None)
                if expected_base_charge is not None
                else None,
                "expected_fuel_surcharge": _safe_float(expected_fuel_surcharge, None)
                if expected_fuel_surcharge is not None
                else None,
                "rate_variance_percent": computed_rate_variance,
                "base_charge_variance_percent": computed_base_variance,
                "fuel_surcharge_variance_percent": computed_fuel_variance,
                "applicable_fuel_percent": applicable_fuel_percent,
                "alternate_rate_available": alternate_rate_available,
            }
        )

        total_allowed_weight = _to_decimal(state.get("total_allowed_weight_kg", 0))
        actual_weight_dec = _to_decimal(state.get("actual_weight_kg", 0))
        delivered_weight = actual_weight_dec if actual_weight_dec > 0 else total_allowed_weight

        near_full_truckload = (
            str(contract_billing_unit).upper() == "FTL"
            and billed_unit == "kg"
            and delivered_weight > 0
            and billed_weight > 0
            and billed_weight / delivered_weight >= Decimal("0.95")
        )

        acceptable_ftl_reconciliation = (
            near_full_truckload
            and expected_rate_per_kg is None
            and expected_base_charge is not None
            and computed_base_variance <= 10.0
            and computed_fuel_variance <= 10.0
        )

        severe_unit_mismatch = (
            contract_billing_unit is not None
            and str(contract_billing_unit).lower() != billed_unit
            and str(contract_billing_unit).lower() != "kg"
            and not used_alternate_rate
            and not (billed_unit == "kg" and alternate_rate_available)
            and not acceptable_ftl_reconciliation
        )

        if acceptable_ftl_reconciliation:
            rate_status = "pass"
            rate_evidence["used_ftl_reconciliation"] = True
            rate_evidence["ftl_reconciliation_reason"] = (
                "Accepted kg-billed invoice against FTL contract because delivered weight "
                "is near full-truckload capacity and charge variance is within tolerance."
            )

        elif severe_unit_mismatch:
            _append_unique(
                errors,
                f"Invalid billing basis: bill submitted in {billed_unit}, "
                f"but contract bills in {contract_billing_unit} with no valid alternate basis.",
            )
            hard_flags.append("INVALID_BILLING_BASIS")
            rate_status = "fail"

        elif computed_rate_variance > 10.0 or computed_base_variance > 15.0:
            for msg in (rate_result.errors or []):
                _append_unique(errors, msg)
            _append_unique(
                errors,
                f"Severe pricing mismatch (rate variance {computed_rate_variance:.2f}%, "
                f"base charge variance {computed_base_variance:.2f}%).",
            )
            hard_flags.append("INVALID_BILLING_BASIS")
            rate_status = "fail"

        elif 1.0 < computed_rate_variance <= 10.0 or 3.0 < computed_base_variance <= 15.0:
            _append_unique(
                warnings,
                f"Rate drift detected (rate variance {computed_rate_variance:.2f}%, "
                f"base charge variance {computed_base_variance:.2f}%).",
            )
            soft_flags.append("RATE_DRIFT")
            rate_status = "warning"

        elif (
            expected_rate_per_kg is None
            and str(contract_billing_unit).upper() == "FTL"
            and not used_alternate_rate
            and not alternate_rate_available
        ):
            _append_unique(
                warnings,
                "Contract uses non-kg billing basis and requires human review.",
            )
            soft_flags.append("BILLING_BASIS_REVIEW")
            rate_status = "warning"

        else:
            for msg in (rate_result.warnings or []):
                _append_unique(warnings, msg)
            rate_status = rate_result.status or "not_applicable"

        contract_status = _normalize_status(
            _candidate_get(best_candidate, "status", "contract_status")
        )

        contract_reason = str(
            best_candidate.get("reason")
            or best_candidate.get("match_reason")
            or ""
        ).lower()

        if contract_status and contract_status != "active":
            _append_unique(errors, "Matched contract is not active for the bill date.")
            hard_flags.append("NO_VALID_CONTRACT")
            rate_status = "fail"
        elif "expired" in contract_reason:
            _append_unique(
                warnings,
                "Matched pricing appears to align with an expired or superseded contract.",
            )
            soft_flags.append("EXPIRED_CONTRACT_REFERENCE")
            rate_status = "warning"

        state["rate_validation"] = {"status": rate_status}
        state["rate_validation_evidence"] = rate_evidence

    else:
        state["rate_validation"] = {"status": "not_applicable"}
        state["rate_validation_evidence"] = {"reason": "no_contract_match"}

        if state.get("matched_carrier_id"):
            soft_flags.append("NO_VALID_CONTRACT")
            _append_unique(warnings, "No valid contract matched confidently.")

    # ------------------------------------------------------------------
    # 4. Special ambiguity handling
    # ------------------------------------------------------------------
    contract_candidates = state.get("contract_candidates", []) or []
    matched_contract_id = state.get("matched_contract_id")
    shipment_reference = bill_data.get("shipment_reference")

    if not matched_contract_id and state.get("matched_carrier_id"):
        soft_flags.append("AMBIGUOUS_CONTRACT")
        _append_unique(warnings, "Contract match is ambiguous or unavailable.")

    if len(contract_candidates) > 1:
        soft_flags.append("AMBIGUOUS_CONTRACT")

    if shipment_reference and not state.get("matched_shipment_id"):
        soft_flags.append("SHIPMENT_NOT_FOUND_CONFIDENTLY")
        _append_unique(warnings, "Referenced shipment was not matched confidently.")

    if not shipment_reference and not state.get("matched_shipment_id"):
        soft_flags.append("LOW_MATCH_CONFIDENCE")

    state["validation_errors"] = _dedupe_messages(errors)
    state["validation_warnings"] = _dedupe_messages(warnings)
    state["hard_validation_flags"] = sorted(set(hard_flags))
    state["soft_validation_flags"] = sorted(set(soft_flags))

    add_workflow_event(
        state,
        "validate",
        "validation_completed",
        {
            "errors": len(state["validation_errors"]),
            "warnings": len(state["validation_warnings"]),
            "duplicate_detected": state["duplicate_detection"]["is_duplicate"],
            "hard_flags": state["hard_validation_flags"],
            "soft_flags": state["soft_validation_flags"],
        },
    )

    state["current_node"] = "validate"
    state["next_node"] = "score_confidence"

    return state


def score_confidence_node(state: FreightBillWorkflowState, db: Session) -> FreightBillWorkflowState:
    """
    Calculate overall confidence score using ConfidenceScorer.
    """
    logger.info(f"[{state['freight_bill_id']}] Scoring confidence")

    from app.core.confidence import ConfidenceScorer

    weight_variance = _safe_float(
        state.get("weight_validation_evidence", {}).get("variance_percent"), 0.0
    )
    weight_status = state.get("weight_validation", {}).get("status", "pass")

    rate_variance = _safe_float(
        state.get("rate_validation_evidence", {}).get("rate_variance_percent"), 0.0
    )
    rate_status = state.get("rate_validation", {}).get("status", "pass")

    duplicate_detected = state.get("duplicate_detection", {}).get("is_duplicate", False)

    confidence_data = ConfidenceScorer.calculate_overall_confidence(
        carrier_match_confidence=state.get("carrier_match_confidence", 0.0),
        carrier_match_method=state.get("carrier_match_method", "unknown"),
        contract_match_confidence=state.get("contract_match_confidence", 0.0),
        num_contract_candidates=len(state.get("contract_candidates", [])),
        contract_status="active" if state.get("matched_contract_id") else "none",
        weight_variance_percent=weight_variance,
        weight_validation_status=weight_status,
        rate_variance_percent=rate_variance,
        rate_validation_status=rate_status,
        duplicate_detected=duplicate_detected,
    )

    state["confidence_components"] = confidence_data["breakdown"]
    state["overall_confidence"] = confidence_data["overall_confidence"]

    add_workflow_event(
        state,
        "score_confidence",
        "confidence_calculated",
        {
            "overall_confidence": confidence_data["overall_confidence"],
            "components": confidence_data["breakdown"],
        },
    )

    state["current_node"] = "score_confidence"
    state["next_node"] = "decide"

    logger.info(
        f"[{state['freight_bill_id']}] Overall confidence: "
        f"{confidence_data['overall_confidence']:.2f}"
    )

    return state


def decide_node(state: FreightBillWorkflowState, db: Session) -> FreightBillWorkflowState:
    """
    Make decision based on confidence, ambiguity, and validation results.

    Policy:
    - unknown carrier => review
    - ambiguous / soft issues => review
    - duplicate / clear deterministic violations => dispute
    - clean exact match => approve
    """
    logger.info(f"[{state['freight_bill_id']}] Making decision")

    overall_confidence = _safe_float(state.get("overall_confidence"), 0.0)
    validation_errors = state.get("validation_errors", []) or []
    validation_warnings = state.get("validation_warnings", []) or []
    hard_flags = set(state.get("hard_validation_flags", []) or [])
    soft_flags = set(state.get("soft_validation_flags", []) or [])

    matched_carrier_id = state.get("matched_carrier_id")
    carrier_confidence = _safe_float(state.get("carrier_match_confidence"), 0.0)
    carrier_method = state.get("carrier_match_method", "unknown")
    matched_contract_id = state.get("matched_contract_id")
    contract_candidates = state.get("contract_candidates", []) or []
    contract_confidence = _safe_float(state.get("contract_match_confidence"), 0.0)
    matched_shipment_id = state.get("matched_shipment_id")
    shipment_reference = state.get("bill_data", {}).get("shipment_reference")

    is_duplicate = state.get("duplicate_detection", {}).get("is_duplicate", False)

    unknown_carrier = not matched_carrier_id
    ambiguous_contract_match = len(contract_candidates) > 1 and contract_confidence < 0.95
    missing_contract = not matched_contract_id
    fuzzy_or_weak_carrier_match = carrier_method != "exact" and carrier_confidence < 0.95

    low_confidence = overall_confidence < float(ConfidenceThresholds.AUTO_APPROVE_THRESHOLD)
    very_low_confidence = overall_confidence < 0.55

    critical_error_keywords = [
        "duplicate",
        "over-billing",
        "severe pricing mismatch",
        "severe rate mismatch",
        "invalid billing basis",
        "not active",
        "exceeds",
    ]
    has_critical_error_message = any(
        _contains_any(err, critical_error_keywords) for err in validation_errors
    )

    rate_validation_status = (state.get("rate_validation", {}) or {}).get("status")
    weight_validation_status = (state.get("weight_validation", {}) or {}).get("status")

    has_soft_violation = (
        bool(soft_flags)
        or rate_validation_status == "warning"
        or weight_validation_status == "warning"
        or any("rate drift" in str(w).lower() for w in validation_warnings)
        or any("requires human review" in str(w).lower() for w in validation_warnings)
        or any("expired or superseded contract" in str(w).lower() for w in validation_warnings)
    )
    has_hard_violation = bool(hard_flags) or has_critical_error_message

    ambiguity_reasons: List[str] = []

    if unknown_carrier:
        ambiguity_reasons.append("Unknown carrier")

    if missing_contract:
        ambiguity_reasons.append("No contract matched")

    if ambiguous_contract_match:
        ambiguity_reasons.append("Multiple plausible contracts")

    if shipment_reference and not matched_shipment_id:
        ambiguity_reasons.append("Referenced shipment was not matched")
    elif not shipment_reference and not matched_shipment_id:
        ambiguity_reasons.append("Shipment could not be matched confidently")

    if fuzzy_or_weak_carrier_match:
        ambiguity_reasons.append("Carrier match is fuzzy/weak")

    if very_low_confidence:
        ambiguity_reasons.append(f"Very low confidence ({overall_confidence:.2f})")
    elif low_confidence and (
        has_soft_violation
        or unknown_carrier
        or missing_contract
        or ambiguous_contract_match
        or fuzzy_or_weak_carrier_match
        or not matched_shipment_id
    ):
        ambiguity_reasons.append(f"Low confidence ({overall_confidence:.2f})")

    if has_soft_violation:
        ambiguity_reasons.append("Soft validation issues require review")

    if is_duplicate:
        decision = "auto_dispute"
        reason = "Duplicate bill detected"
        needs_review = False

    elif has_hard_violation:
        reason_parts = []
        if validation_errors:
            reason_parts.append(", ".join(validation_errors))
        if hard_flags:
            reason_parts.append(f"flags={sorted(hard_flags)}")
        decision = "auto_dispute"
        reason = "Clear deterministic violation: " + "; ".join(reason_parts)
        needs_review = False

    elif ambiguity_reasons:
        decision = "needs_review"
        reason = "; ".join(dict.fromkeys(ambiguity_reasons))
        needs_review = True

    else:
        decision = "auto_approve"
        reason = f"Clean exact match with high confidence ({overall_confidence:.2f})"
        needs_review = False

    state["decision"] = decision
    state["decision_reason"] = reason
    state["needs_review"] = needs_review

    if needs_review:
        bill_data = state["bill_data"]
        total_amount = _to_decimal(bill_data.get("total_amount", 0))

        if unknown_carrier:
            priority = "high"
        elif overall_confidence < float(ReviewPriorityConfig.HIGH_PRIORITY_CONFIDENCE_THRESHOLD):
            priority = "high"
        elif total_amount > ReviewPriorityConfig.HIGH_PRIORITY_AMOUNT_THRESHOLD:
            priority = "high"
        elif overall_confidence < float(ReviewPriorityConfig.MEDIUM_PRIORITY_CONFIDENCE_THRESHOLD):
            priority = "medium"
        elif total_amount > ReviewPriorityConfig.MEDIUM_PRIORITY_AMOUNT_THRESHOLD:
            priority = "medium"
        else:
            priority = "low"

        state["review_priority"] = priority
        state["review_reason"] = reason
        state["review_context"] = {
            "confidence": overall_confidence,
            "confidence_components": state.get("confidence_components", {}),
            "validation_warnings": validation_warnings,
            "validation_errors": validation_errors,
            "ambiguity_reasons": ambiguity_reasons,
            "unknown_carrier": unknown_carrier,
            "matched_carrier_id": matched_carrier_id,
            "matched_contract_id": matched_contract_id,
            "matched_shipment_id": matched_shipment_id,
            "candidate_contract_count": len(contract_candidates),
            "soft_validation_flags": sorted(soft_flags),
            "hard_validation_flags": sorted(hard_flags),
        }

    add_workflow_event(
        state,
        "decide",
        f"decision_{decision}",
        {
            "decision": decision,
            "reason": reason,
            "needs_review": needs_review,
        },
    )

    state["current_node"] = "decide"
    state["next_node"] = "await_review" if needs_review else "finalize"

    logger.info(
        f"[{state['freight_bill_id']}] Decision: {decision} "
        f"(needs_review: {needs_review})"
    )

    return state


def await_review_node(state: FreightBillWorkflowState, db: Session) -> FreightBillWorkflowState:
    """
    Interrupt workflow and await human review.
    """
    logger.info(f"[{state['freight_bill_id']}] Awaiting human review - INTERRUPTING workflow")

    state["interrupted"] = True
    state["interrupt_reason"] = "Awaiting human review"
    state["interrupted_at"] = datetime.utcnow().isoformat()

    add_workflow_event(
        state,
        "await_review",
        "workflow_interrupted",
        {
            "reason": state["interrupt_reason"],
            "priority": state.get("review_priority"),
        },
    )

    state["current_node"] = "await_review"
    state["next_node"] = None

    return state


def resume_from_review_node(state: FreightBillWorkflowState, db: Session) -> FreightBillWorkflowState:
    """
    Resume workflow after human review.
    """
    logger.info(f"[{state['freight_bill_id']}] Resuming from review")

    state["interrupted"] = False
    state["resumed_at"] = datetime.utcnow().isoformat()

    add_workflow_event(
        state,
        "resume_from_review",
        "workflow_resumed",
        {
            "human_decision": state.get("human_decision"),
            "reviewer_id": state.get("human_reviewer_id"),
        },
    )

    state["current_node"] = "resume_from_review"

    if state.get("human_decision") == "modify" and state.get("modifications"):
        state["next_node"] = "apply_modifications"
    else:
        state["next_node"] = "finalize"

    return state


def apply_modifications_node(state: FreightBillWorkflowState, db: Session) -> FreightBillWorkflowState:
    """
    Apply reviewer modifications and re-run deterministic matching,
    validation, confidence scoring, and decisioning.
    """
    logger.info(f"[{state['freight_bill_id']}] Applying modifications")

    modifications = state.get("modifications", {}) or {}
    allowed_fields = {
        "carrier_id",
        "carrier_name",
        "bill_number",
        "bill_date",
        "shipment_reference",
        "lane",
        "billed_weight_kg",
        "rate_per_kg",
        "billing_unit",
        "base_charge",
        "fuel_surcharge",
        "gst_amount",
        "total_amount",
    }

    applied_modifications = {}
    for key, value in modifications.items():
        if key in allowed_fields and key in state["bill_data"]:
            old_value = state["bill_data"][key]
            state["bill_data"][key] = value
            applied_modifications[key] = {"old": old_value, "new": value}
            logger.info(f"Modified {key}: {old_value} -> {value}")

    state["modified_values"] = modifications

    add_workflow_event(
        state,
        "apply_modifications",
        "modifications_applied",
        {"modifications": applied_modifications},
    )

    state = match_carrier_node(state, db)
    state = match_contract_node(state, db)
    state = match_shipment_node(state, db)
    state = validate_node(state, db)
    state = score_confidence_node(state, db)
    state = decide_node(state, db)

    state["current_node"] = "apply_modifications"
    state["next_node"] = "finalize"

    return state


def finalize_node(state: FreightBillWorkflowState, db: Session) -> FreightBillWorkflowState:
    """
    Finalize the workflow and set final status.
    """
    logger.info(f"[{state['freight_bill_id']}] Finalizing workflow")

    if state.get("human_decision"):
        if state["human_decision"] == "approve":
            final_decision = "approved"
        elif state["human_decision"] == "dispute":
            final_decision = "disputed"
        elif state["human_decision"] == "modify":
            if state.get("decision") == "auto_approve":
                final_decision = "approved"
            elif state.get("decision") == "auto_dispute":
                final_decision = "disputed"
            else:
                final_decision = "awaiting_review"
        else:
            final_decision = str(state.get("decision", "awaiting_review"))
    else:
        if state.get("decision") == "auto_approve":
            final_decision = "approved"
        elif state.get("decision") == "auto_dispute":
            final_decision = "disputed"
        elif state.get("decision") == "needs_review":
            final_decision = "awaiting_review"
        else:
            final_decision = "awaiting_review"

    state["decision"] = final_decision
    state["completed_at"] = datetime.utcnow().isoformat()

    add_workflow_event(
        state,
        "finalize",
        "workflow_completed",
        {"final_decision": final_decision},
    )

    state["current_node"] = "finalize"
    state["next_node"] = None

    logger.info(f"[{state['freight_bill_id']}] Workflow completed: {final_decision}")

    return state