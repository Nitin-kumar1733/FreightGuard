"""
Integration tests for the freight bill workflow.

Tests the complete flow from submission to decision.
"""

import pytest
from decimal import Decimal
from datetime import date
from unittest.mock import Mock, patch, AsyncMock

from app.core.validators import WeightValidator, RateValidator, DuplicateValidator
from app.core.confidence import ConfidenceScorer
from app.core.matchers import ContractMatcher, ShipmentMatcher


class TestWeightValidatorEdgeCases:
    """Test edge cases for weight validation."""
    
    def test_zero_actual_weight_no_division_error(self):
        """Ensure no division by zero when actual weight is zero."""
        result = WeightValidator.validate(
            billed_weight_kg=Decimal("100"),
            actual_weight_kg=Decimal("0"),
            prior_billed_weight_kg=Decimal("0"),
            total_allowed_weight_kg=Decimal("100")
        )
        # Should handle gracefully
        assert result is not None
    
    def test_none_actual_weight_skips_variance_check(self):
        """When actual weight is None, skip variance check."""
        result = WeightValidator.validate(
            billed_weight_kg=Decimal("100"),
            actual_weight_kg=None,
            prior_billed_weight_kg=Decimal("0"),
            total_allowed_weight_kg=Decimal("100")
        )
        assert result.is_pass()
    
    def test_over_billing_exact_boundary(self):
        """Test over-billing at exact boundary."""
        result = WeightValidator.validate(
            billed_weight_kg=Decimal("500"),
            actual_weight_kg=Decimal("500"),
            prior_billed_weight_kg=Decimal("500"),
            total_allowed_weight_kg=Decimal("1000")
        )
        # Exactly at boundary - should pass
        assert result.is_pass()
    
    def test_over_billing_one_kg_over(self):
        """Test over-billing by 1 kg."""
        result = WeightValidator.validate(
            billed_weight_kg=Decimal("501"),
            actual_weight_kg=Decimal("501"),
            prior_billed_weight_kg=Decimal("500"),
            total_allowed_weight_kg=Decimal("1000")
        )
        # 1 kg over - should fail
        assert result.is_fail()
        assert any("over-billing" in e.lower() for e in result.errors)


class TestRateValidatorEdgeCases:
    """Test edge cases for rate validation."""
    
    def test_none_contract_rate_skips_check(self):
        """When contract rate is None, skip rate check."""
        result = RateValidator.validate(
            billed_rate_per_kg=Decimal("15.00"),
            contract_rate_per_kg=None,
            billed_base_charge=Decimal("1500"),
            expected_base_charge=None,
            billed_fuel_surcharge=Decimal("120"),
            expected_fuel_surcharge=None
        )
        assert result.is_pass()
    
    def test_exact_rate_match(self):
        """Exact rate match should pass."""
        result = RateValidator.validate(
            billed_rate_per_kg=Decimal("12.50"),
            contract_rate_per_kg=Decimal("12.50"),
            billed_base_charge=Decimal("1250"),
            expected_base_charge=Decimal("1250"),
            billed_fuel_surcharge=Decimal("100"),
            expected_fuel_surcharge=Decimal("100")
        )
        assert result.is_pass()
        assert len(result.errors) == 0


class TestConfidenceScorerBoundaries:
    """Test confidence scorer at decision boundaries."""
    
    def test_exactly_at_auto_approve_threshold(self):
        """Test decision at exactly 0.85 threshold."""
        decision, reason = ConfidenceScorer.determine_decision(
            overall_confidence=0.85,
            validation_errors=[],
            duplicate_detected=False
        )
        assert decision == "auto_approve"
    
    def test_just_below_auto_approve_threshold(self):
        """Test decision at 0.849 (just below threshold)."""
        decision, reason = ConfidenceScorer.determine_decision(
            overall_confidence=0.849,
            validation_errors=[],
            duplicate_detected=False
        )
        assert decision == "needs_review"
    
    def test_exactly_at_auto_reject_threshold(self):
        """Test decision at exactly 0.60 threshold."""
        decision, reason = ConfidenceScorer.determine_decision(
            overall_confidence=0.60,
            validation_errors=[],
            duplicate_detected=False
        )
        assert decision == "needs_review"
    
    def test_just_below_auto_reject_threshold(self):
        """Low-confidence clean cases should still go to review under the assignment-aligned policy."""
        decision, reason = ConfidenceScorer.determine_decision(
            overall_confidence=0.59,
            validation_errors=[],
            duplicate_detected=False
        )
        assert decision == "needs_review"
    
    def test_validation_errors_override_high_confidence(self):
        """Critical validation errors should reject even with high confidence."""
        decision, reason = ConfidenceScorer.determine_decision(
            overall_confidence=0.95,
            validation_errors=["Over-billing detected: 500 kg exceeds shipment total"],
            duplicate_detected=False
        )
        assert decision == "auto_dispute"
        assert "over-billing" in reason.lower()


class TestDuplicateValidator:
    """Test duplicate detection."""
    
    def test_no_duplicate_returns_pass(self):
        result = DuplicateValidator.validate(
            carrier_id="CAR001",
            bill_number="BILL-001",
            existing_bill_id=None
        )
        assert result.is_pass()
        assert result.details["duplicate_detected"] is False
    
    def test_duplicate_returns_fail(self):
        result = DuplicateValidator.validate(
            carrier_id="CAR001",
            bill_number="BILL-001",
            existing_bill_id="existing-uuid-123"
        )
        assert result.is_fail()
        assert result.details["duplicate_detected"] is True
        assert "existing-uuid-123" in result.details["duplicate_of"]


class TestConfidenceWeights:
    """Test that confidence weights are properly applied."""
    
    def test_weights_sum_to_one(self):
        """Verify confidence weights sum to 1.0."""
        from app.core.confidence import ConfidenceScorer
        total = sum(ConfidenceScorer.WEIGHTS.values())
        assert abs(total - 1.0) < 0.001
    
    def test_carrier_weight_impact(self):
        """Test that carrier match has 25% weight."""
        # Perfect except carrier
        result_good = ConfidenceScorer.calculate_overall_confidence(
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
        
        result_bad = ConfidenceScorer.calculate_overall_confidence(
            carrier_match_confidence=0.0,
            carrier_match_method="unknown",
            contract_match_confidence=1.0,
            num_contract_candidates=1,
            contract_status="active",
            weight_variance_percent=0.0,
            weight_validation_status="pass",
            rate_variance_percent=0.0,
            rate_validation_status="pass",
            duplicate_detected=False
        )
        
        # Difference should be approximately 0.25 (carrier weight)
        diff = result_good["overall_confidence"] - result_bad["overall_confidence"]
        assert 0.20 <= diff <= 0.30  # Allow some tolerance


class TestEndToEndScenarios:
    """Test complete validation scenarios."""
    
    def test_scenario_clean_exact_match(self):
        """Scenario: Perfect bill with exact matches."""
        # Weight validation
        weight_result = WeightValidator.validate(
            billed_weight_kg=Decimal("1000"),
            actual_weight_kg=Decimal("1000"),
            prior_billed_weight_kg=Decimal("0"),
            total_allowed_weight_kg=Decimal("1000")
        )
        assert weight_result.is_pass()
        
        # Rate validation
        rate_result = RateValidator.validate(
            billed_rate_per_kg=Decimal("12.50"),
            contract_rate_per_kg=Decimal("12.50"),
            billed_base_charge=Decimal("12500"),
            expected_base_charge=Decimal("12500"),
            billed_fuel_surcharge=Decimal("1000"),
            expected_fuel_surcharge=Decimal("1000")
        )
        assert rate_result.is_pass()
        
        # Confidence scoring
        confidence = ConfidenceScorer.calculate_overall_confidence(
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
        assert confidence["overall_confidence"] >= 0.85
        
        # Decision
        decision, _ = ConfidenceScorer.determine_decision(
            overall_confidence=confidence["overall_confidence"],
            validation_errors=[],
            duplicate_detected=False
        )
        assert decision == "auto_approve"
    
    def test_scenario_rate_drift(self):
        """Scenario: Bill with 8% rate variance."""
        rate_result = RateValidator.validate(
            billed_rate_per_kg=Decimal("13.50"),
            contract_rate_per_kg=Decimal("12.50"),
            billed_base_charge=Decimal("13500"),
            expected_base_charge=Decimal("12500"),
            billed_fuel_surcharge=Decimal("1000"),
            expected_fuel_surcharge=Decimal("1000")
        )
        # 8% variance should fail
        assert rate_result.is_fail()
    
    def test_scenario_duplicate_bill(self):
        """Scenario: Duplicate bill submission."""
        dup_result = DuplicateValidator.validate(
            carrier_id="CAR001",
            bill_number="BILL-001",
            existing_bill_id="existing-uuid"
        )
        assert dup_result.is_fail()
        
        # Even with high confidence, duplicate should reject
        decision, reason = ConfidenceScorer.determine_decision(
            overall_confidence=0.95,
            validation_errors=[],
            duplicate_detected=True
        )
        assert decision == "auto_dispute"
        assert "duplicate" in reason.lower()
