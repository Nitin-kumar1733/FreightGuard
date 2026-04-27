import pytest
from decimal import Decimal
from app.core.confidence import ConfidenceScorer


class TestConfidenceScorer:
    def test_perfect_match_high_confidence(self):
        result = ConfidenceScorer.calculate_overall_confidence(
            carrier_match_confidence=1.0,
            carrier_match_method="exact",
            contract_match_confidence=1.0,
            num_contract_candidates=1,
            contract_status="active",
            weight_variance_percent=0.0,
            weight_validation_status="pass",
            rate_variance_percent=0.0,
            rate_validation_status="pass",
            duplicate_detected=False
        )
        
        assert result["overall_confidence"] >= 0.95
        assert result["breakdown"]["carrier_match"] == 1.0
        assert result["breakdown"]["contract_match"] == 1.0
    
    def test_fuzzy_match_medium_confidence(self):
        result = ConfidenceScorer.calculate_overall_confidence(
            carrier_match_confidence=0.75,
            carrier_match_method="fuzzy_llm",
            contract_match_confidence=0.7,
            num_contract_candidates=2,
            contract_status="active",
            weight_variance_percent=3.0,
            weight_validation_status="pass",
            rate_variance_percent=2.0,
            rate_validation_status="pass",
            duplicate_detected=False
        )
        
        assert 0.70 <= result["overall_confidence"] <= 0.90
    
    def test_duplicate_zero_confidence(self):
        result = ConfidenceScorer.calculate_overall_confidence(
            carrier_match_confidence=1.0,
            carrier_match_method="exact",
            contract_match_confidence=1.0,
            num_contract_candidates=1,
            contract_status="active",
            weight_variance_percent=0.0,
            weight_validation_status="pass",
            rate_variance_percent=0.0,
            rate_validation_status="pass",
            duplicate_detected=True
        )
        
        assert result["breakdown"]["duplicate_check"] == 0.0
    
    def test_auto_approve_decision(self):
        decision, reason = ConfidenceScorer.determine_decision(
            overall_confidence=0.90,
            validation_errors=[],
            duplicate_detected=False
        )
        
        assert decision == "auto_approve"
    
    def test_needs_review_decision(self):
        decision, reason = ConfidenceScorer.determine_decision(
            overall_confidence=0.75,
            validation_errors=[],
            duplicate_detected=False
        )
        
        assert decision == "needs_review"
    
    def test_auto_reject_duplicate(self):
        decision, reason = ConfidenceScorer.determine_decision(
            overall_confidence=0.90,
            validation_errors=[],
            duplicate_detected=True
        )
        
        assert decision == "auto_dispute"
        assert "duplicate" in reason.lower()
    
    def test_review_priority_high_for_unknown_carrier(self):
        priority = ConfidenceScorer.calculate_review_priority(
            overall_confidence=0.50,
            total_amount=Decimal("10000"),
            duplicate_detected=False,
            unknown_carrier=True
        )
        
        assert priority == "high"
    
    def test_review_priority_medium(self):
        priority = ConfidenceScorer.calculate_review_priority(
            overall_confidence=0.65,
            total_amount=Decimal("10000"),
            duplicate_detected=False,
            unknown_carrier=False
        )
        
        assert priority == "medium"
