"""
Core constants and configuration for freight bill processing.

These values define thresholds, tolerances, and weights used throughout
the validation and confidence scoring system.
"""

from decimal import Decimal
from typing import Dict


# ============================================================================
# VALIDATION TOLERANCES
# ============================================================================

class ValidationTolerances:
    """Tolerances for validation checks."""
    
    # Weight validation
    WEIGHT_VARIANCE_ACCEPTABLE_PERCENT = Decimal("2.0")  # 2% acceptable variance
    WEIGHT_VARIANCE_WARNING_PERCENT = Decimal("5.0")     # 5% triggers warning
    WEIGHT_VARIANCE_FAIL_PERCENT = Decimal("10.0")       # 10% fails validation
    
    # Rate validation
    RATE_VARIANCE_ACCEPTABLE_PERCENT = Decimal("1.0")    # 1% acceptable variance
    RATE_VARIANCE_WARNING_PERCENT = Decimal("3.0")       # 3% triggers warning
    RATE_VARIANCE_FAIL_PERCENT = Decimal("5.0")          # 5% fails validation
    
    # Charge validation
    CHARGE_VARIANCE_ACCEPTABLE_PERCENT = Decimal("1.0")  # 1% acceptable variance
    CHARGE_VARIANCE_WARNING_PERCENT = Decimal("2.0")     # 2% triggers warning
    CHARGE_VARIANCE_FAIL_PERCENT = Decimal("5.0")        # 5% fails validation
    
    # Date proximity for shipment matching (days)
    SHIPMENT_DATE_PROXIMITY_DAYS = 30
    
    # Bill date proximity for BOL matching (days)
    BOL_DATE_PROXIMITY_DAYS = 45


# ============================================================================
# CONFIDENCE SCORING
# ============================================================================

class ConfidenceWeights:
    """Component weights for overall confidence calculation."""
    
    CARRIER_MATCH = Decimal("0.25")      # 25%
    CONTRACT_MATCH = Decimal("0.30")     # 30%
    SHIPMENT_MATCH = Decimal("0.15")     # 15%
    WEIGHT_VALIDATION = Decimal("0.15")  # 15%
    RATE_VALIDATION = Decimal("0.10")    # 10%
    DUPLICATE_CHECK = Decimal("0.05")    # 5%
    
    @classmethod
    def validate_weights(cls) -> bool:
        """Ensure weights sum to 1.0."""
        total = (
            cls.CARRIER_MATCH +
            cls.CONTRACT_MATCH +
            cls.SHIPMENT_MATCH +
            cls.WEIGHT_VALIDATION +
            cls.RATE_VALIDATION +
            cls.DUPLICATE_CHECK
        )
        return abs(total - Decimal("1.0")) < Decimal("0.001")


class ConfidenceThresholds:
    """Decision thresholds based on overall confidence score."""
    
    AUTO_APPROVE_THRESHOLD = Decimal("0.85")    # >= 0.85: Auto-approve
    NEEDS_REVIEW_THRESHOLD = Decimal("0.60")    # 0.60-0.84: Manual review
    # < 0.60: Auto-dispute or reject


class ComponentScores:
    """Score values for individual components."""
    
    # Carrier match scores
    CARRIER_EXACT_ID = Decimal("1.0")
    CARRIER_EXACT_NAME = Decimal("0.95")
    CARRIER_FUZZY_HIGH = Decimal("0.85")
    CARRIER_FUZZY_MEDIUM = Decimal("0.70")
    CARRIER_FUZZY_LOW = Decimal("0.50")
    CARRIER_UNKNOWN = Decimal("0.0")
    
    # Contract match scores
    CONTRACT_SINGLE_ACTIVE = Decimal("1.0")
    CONTRACT_MULTIPLE_ACTIVE = Decimal("0.80")
    CONTRACT_EXPIRED_RECENT = Decimal("0.40")
    CONTRACT_EXPIRED_OLD = Decimal("0.20")
    CONTRACT_NO_MATCH = Decimal("0.0")
    
    # Shipment match scores
    SHIPMENT_EXACT_REFERENCE = Decimal("1.0")
    SHIPMENT_HEURISTIC_HIGH = Decimal("0.85")
    SHIPMENT_HEURISTIC_MEDIUM = Decimal("0.70")
    SHIPMENT_NO_MATCH = Decimal("0.50")  # Not critical
    
    # Weight validation scores
    WEIGHT_EXACT = Decimal("1.0")
    WEIGHT_ACCEPTABLE = Decimal("0.95")
    WEIGHT_WARNING = Decimal("0.85")
    WEIGHT_FAIL = Decimal("0.0")
    
    # Rate validation scores
    RATE_EXACT = Decimal("1.0")
    RATE_ACCEPTABLE = Decimal("0.95")
    RATE_WARNING = Decimal("0.85")
    RATE_FAIL = Decimal("0.0")
    
    # Duplicate check scores
    DUPLICATE_NOT_DETECTED = Decimal("1.0")
    DUPLICATE_DETECTED = Decimal("0.0")


# ============================================================================
# MATCHING CONFIGURATION
# ============================================================================

class MatchingConfig:
    """Configuration for matching algorithms."""
    
    # Carrier name matching
    CARRIER_NAME_SIMILARITY_THRESHOLD = 0.80  # 80% similarity for fuzzy match
    
    # Contract matching
    CONTRACT_EXPIRED_GRACE_DAYS = 7  # Allow 7 days grace for expired contracts
    
    # Shipment matching heuristics
    SHIPMENT_WEIGHT_TOLERANCE_PERCENT = Decimal("10.0")  # 10% weight tolerance
    SHIPMENT_LANE_EXACT_MATCH_REQUIRED = True
    
    # BOL matching
    BOL_WEIGHT_TOLERANCE_PERCENT = Decimal("5.0")  # 5% weight tolerance


# ============================================================================
# DUPLICATE DETECTION
# ============================================================================

class DuplicateDetectionConfig:
    """Configuration for duplicate detection."""
    
    # Exact duplicate: same carrier + bill_number
    CHECK_CARRIER_BILL_NUMBER = True
    
    # Fuzzy duplicate: similar bill with same carrier/lane/amount/date
    FUZZY_DUPLICATE_ENABLED = True
    FUZZY_AMOUNT_TOLERANCE_PERCENT = Decimal("1.0")  # 1% amount tolerance
    FUZZY_DATE_PROXIMITY_DAYS = 7  # Within 7 days
    FUZZY_WEIGHT_TOLERANCE_PERCENT = Decimal("2.0")  # 2% weight tolerance


# ============================================================================
# REVIEW PRIORITY
# ============================================================================

class ReviewPriorityConfig:
    """Configuration for review priority calculation."""
    
    # High priority conditions
    HIGH_PRIORITY_AMOUNT_THRESHOLD = Decimal("50000.00")  # > 50K
    HIGH_PRIORITY_CONFIDENCE_THRESHOLD = Decimal("0.40")  # < 0.40 confidence
    
    # Medium priority conditions
    MEDIUM_PRIORITY_AMOUNT_THRESHOLD = Decimal("10000.00")  # > 10K
    MEDIUM_PRIORITY_CONFIDENCE_THRESHOLD = Decimal("0.60")  # < 0.60 confidence


# ============================================================================
# UNIT RECONCILIATION
# ============================================================================

class UnitReconciliationConfig:
    """Configuration for FTL vs per-kg billing reconciliation."""
    
    # FTL (Full Truck Load) billing
    FTL_UNIT_NAME = "FTL"
    
    # When billed as FTL but contract has per-kg alternate rate
    ALLOW_FTL_TO_KG_CONVERSION = True
    
    # When billed as kg but contract has FTL rate
    ALLOW_KG_TO_FTL_CONVERSION = True
    
    # Tolerance for converted amounts
    CONVERSION_TOLERANCE_PERCENT = Decimal("2.0")  # 2% tolerance


# ============================================================================
# CONTRACT REVISION HANDLING
# ============================================================================

class ContractRevisionConfig:
    """Configuration for handling contract revisions."""
    
    # Fuel surcharge revision handling
    APPLY_REVISED_SURCHARGE_IF_AVAILABLE = True
    
    # Grace period for applying old vs new surcharge
    REVISION_GRACE_DAYS = 0  # No grace period - use revision date exactly


# ============================================================================
# LLM CONFIGURATION
# ============================================================================

class LLMConfig:
    """Configuration for LLM usage."""
    
    # Ollama settings
    OLLAMA_TIMEOUT_SECONDS = 30
    OLLAMA_MAX_RETRIES = 2
    
    # LLM usage boundaries
    USE_LLM_FOR_CARRIER_NORMALIZATION = True
    USE_LLM_FOR_EXPLANATIONS = True
    USE_LLM_FOR_FINANCIAL_DECISIONS = False  # NEVER
    
    # Carrier name normalization
    CARRIER_NORMALIZATION_PROMPT_TEMPLATE = """
Given the raw carrier name "{raw_name}" and a list of known carriers,
identify the most likely match.

Known carriers:
{known_carriers}

Respond with ONLY the carrier ID of the best match, or "UNKNOWN" if no good match exists.
Consider common abbreviations, typos, and variations.
"""
    
    # Explanation generation
    EXPLANATION_PROMPT_TEMPLATE = """
Generate a clear, concise explanation for why this freight bill {decision}.

Bill Details:
- Carrier: {carrier_name}
- Bill Number: {bill_number}
- Amount: {total_amount}
- Lane: {lane}

Validation Results:
{validation_summary}

Confidence Score: {confidence_score}

Provide a 2-3 sentence explanation suitable for operations staff.
"""


# ============================================================================
# VALIDATION
# ============================================================================

# Validate that confidence weights sum to 1.0
assert ConfidenceWeights.validate_weights(), "Confidence weights must sum to 1.0"


# ============================================================================
# EXPORTS
# ============================================================================

__all__ = [
    "ValidationTolerances",
    "ConfidenceWeights",
    "ConfidenceThresholds",
    "ComponentScores",
    "MatchingConfig",
    "DuplicateDetectionConfig",
    "ReviewPriorityConfig",
    "UnitReconciliationConfig",
    "ContractRevisionConfig",
    "LLMConfig",
]
