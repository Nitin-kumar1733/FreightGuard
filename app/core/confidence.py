from typing import Dict, Any
from decimal import Decimal
from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class ConfidenceScorer:
    WEIGHTS = {
        "carrier_match": 0.25,
        "contract_match": 0.30,
        "weight_validation": 0.20,
        "rate_validation": 0.20,
        "duplicate_check": 0.05,
    }
    
    @staticmethod
    def score_carrier_match(
        carrier_match_confidence: float,
        carrier_match_method: str
    ) -> float:
        if carrier_match_method == "exact":
            return 1.0
        elif carrier_match_method == "fuzzy_llm":
            return max(0.0, min(1.0, carrier_match_confidence))
        elif carrier_match_method == "unknown":
            return 0.0
        else:
            return 0.5
    
    @staticmethod
    def score_contract_match(
        contract_match_confidence: float,
        num_candidates: int,
        contract_status: str
    ) -> float:
        if num_candidates == 0:
            return 0.0
        elif num_candidates == 1 and contract_status == "active":
            return 1.0
        elif num_candidates == 1 and contract_status == "expired":
            return 0.3
        elif num_candidates > 1:
            return max(0.7, contract_match_confidence)
        else:
            return contract_match_confidence
    
    @staticmethod
    def score_weight_validation(
        weight_variance_percent: float,
        validation_status: str
    ) -> float:
        if validation_status == "fail":
            return 0.0
        elif validation_status == "pass":
            if weight_variance_percent <= 2.0:
                return 1.0
            elif weight_variance_percent <= 5.0:
                return 0.95
            elif weight_variance_percent <= 10.0:
                return 0.85
            else:
                return 0.7
        else:
            return 0.5
    
    @staticmethod
    def score_rate_validation(
        rate_variance_percent: float,
        validation_status: str
    ) -> float:
        if validation_status == "fail":
            return 0.0
        elif validation_status == "pass":
            if rate_variance_percent <= 1.0:
                return 1.0
            elif rate_variance_percent <= 3.0:
                return 0.95
            elif rate_variance_percent <= 5.0:
                return 0.85
            else:
                return 0.75
        else:
            return 0.5
    
    @staticmethod
    def score_duplicate_check(duplicate_detected: bool) -> float:
        return 0.0 if duplicate_detected else 1.0
    
    @classmethod
    def calculate_overall_confidence(
        cls,
        carrier_match_confidence: float,
        carrier_match_method: str,
        contract_match_confidence: float,
        num_contract_candidates: int,
        contract_status: str,
        weight_variance_percent: float,
        weight_validation_status: str,
        rate_variance_percent: float,
        rate_validation_status: str,
        duplicate_detected: bool
    ) -> Dict[str, Any]:
        carrier_score = cls.score_carrier_match(carrier_match_confidence, carrier_match_method)
        contract_score = cls.score_contract_match(contract_match_confidence, num_contract_candidates, contract_status)
        weight_score = cls.score_weight_validation(weight_variance_percent, weight_validation_status)
        rate_score = cls.score_rate_validation(rate_variance_percent, rate_validation_status)
        duplicate_score = cls.score_duplicate_check(duplicate_detected)
        
        overall = (
            carrier_score * cls.WEIGHTS["carrier_match"] +
            contract_score * cls.WEIGHTS["contract_match"] +
            weight_score * cls.WEIGHTS["weight_validation"] +
            rate_score * cls.WEIGHTS["rate_validation"] +
            duplicate_score * cls.WEIGHTS["duplicate_check"]
        )
        
        breakdown = {
            "carrier_match": round(carrier_score, 4),
            "contract_match": round(contract_score, 4),
            "weight_validation": round(weight_score, 4),
            "rate_validation": round(rate_score, 4),
            "duplicate_check": round(duplicate_score, 4),
            "weights": cls.WEIGHTS,
        }
        
        return {
            "overall_confidence": round(overall, 4),
            "breakdown": breakdown,
        }
    
    @staticmethod
    def determine_decision(
        overall_confidence: float,
        validation_errors: list,
        duplicate_detected: bool
    ) -> tuple[str, str]:
        if duplicate_detected:
            return "auto_dispute", "Duplicate bill detected"

        if validation_errors:
            critical_errors = [e for e in validation_errors if "over-billing" in e.lower() or "exceeds" in e.lower()]
            if critical_errors:
                return "auto_dispute", f"Critical validation errors: {'; '.join(critical_errors)}"
            return "auto_dispute", f"Validation errors: {'; '.join(validation_errors)}"

        if overall_confidence >= settings.AUTO_APPROVE_THRESHOLD:
            return "auto_approve", f"High confidence ({overall_confidence:.2f})"
        return "needs_review", f"Requires human review ({overall_confidence:.2f})"
    
    @staticmethod
    def calculate_review_priority(
        overall_confidence: float,
        total_amount: Decimal,
        duplicate_detected: bool,
        unknown_carrier: bool
    ) -> str:
        if duplicate_detected or unknown_carrier:
            return "high"
        
        if total_amount > settings.HIGH_PRIORITY_AMOUNT_THRESHOLD:
            return "high"
        
        if overall_confidence < 0.50:
            return "high"
        elif overall_confidence < 0.70:
            return "medium"
        else:
            return "low"
