import pytest
from decimal import Decimal
from datetime import date
from app.core.validators import WeightValidator, RateValidator, ContractDateValidator, DuplicateValidator


class TestWeightValidator:
    def test_exact_match(self):
        result = WeightValidator.validate(
            billed_weight_kg=Decimal("1000"),
            actual_weight_kg=Decimal("1000"),
            prior_billed_weight_kg=Decimal("0"),
            total_allowed_weight_kg=Decimal("1000")
        )
        assert result.is_pass()
        assert len(result.errors) == 0
    
    def test_weight_variance_within_tolerance(self):
        result = WeightValidator.validate(
            billed_weight_kg=Decimal("1030"),
            actual_weight_kg=Decimal("1000"),
            prior_billed_weight_kg=Decimal("0"),
            total_allowed_weight_kg=Decimal("1030")
        )
        assert result.status == "warning"
        assert len(result.errors) == 0
        assert len(result.warnings) > 0
    
    def test_weight_variance_exceeds_threshold(self):
        result = WeightValidator.validate(
            billed_weight_kg=Decimal("1200"),
            actual_weight_kg=Decimal("1000"),
            prior_billed_weight_kg=Decimal("0"),
            total_allowed_weight_kg=Decimal("1200")
        )
        assert result.is_fail()
        assert len(result.errors) > 0
    
    def test_over_billing_detection(self):
        result = WeightValidator.validate(
            billed_weight_kg=Decimal("801"),
            actual_weight_kg=Decimal("801"),
            prior_billed_weight_kg=Decimal("1200"),
            total_allowed_weight_kg=Decimal("2000")
        )
        assert result.is_fail()
        assert any("over-billing" in e.lower() for e in result.errors)


class TestRateValidator:
    def test_exact_rate_match(self):
        result = RateValidator.validate(
            billed_rate_per_kg=Decimal("12.50"),
            contract_rate_per_kg=Decimal("12.50"),
            billed_base_charge=Decimal("12500"),
            expected_base_charge=Decimal("12500"),
            billed_fuel_surcharge=Decimal("1000"),
            expected_fuel_surcharge=Decimal("1000")
        )
        assert result.is_pass()
        assert len(result.errors) == 0
    
    def test_rate_variance_within_tolerance(self):
        result = RateValidator.validate(
            billed_rate_per_kg=Decimal("12.70"),
            contract_rate_per_kg=Decimal("12.50"),
            billed_base_charge=Decimal("12600"),
            expected_base_charge=Decimal("12500"),
            billed_fuel_surcharge=Decimal("1000"),
            expected_fuel_surcharge=Decimal("1000")
        )
        assert result.status == "warning"
    
    def test_rate_variance_exceeds_threshold(self):
        result = RateValidator.validate(
            billed_rate_per_kg=Decimal("13.50"),
            contract_rate_per_kg=Decimal("12.50"),
            billed_base_charge=Decimal("13500"),
            expected_base_charge=Decimal("12500"),
            billed_fuel_surcharge=Decimal("1000"),
            expected_fuel_surcharge=Decimal("1000")
        )
        assert result.is_fail()
        assert len(result.errors) > 0


class TestContractDateValidator:
    def test_valid_date_within_contract(self):
        result = ContractDateValidator.validate(
            bill_date=date(2024, 6, 15),
            contract_effective_date=date(2024, 1, 1),
            contract_expiry_date=date(2024, 12, 31)
        )
        assert result.is_pass()
    
    def test_bill_before_contract_effective(self):
        result = ContractDateValidator.validate(
            bill_date=date(2023, 12, 15),
            contract_effective_date=date(2024, 1, 1),
            contract_expiry_date=date(2024, 12, 31)
        )
        assert result.is_fail()
    
    def test_bill_after_contract_expiry(self):
        result = ContractDateValidator.validate(
            bill_date=date(2025, 2, 15),
            contract_effective_date=date(2024, 1, 1),
            contract_expiry_date=date(2024, 12, 31)
        )
        assert result.is_fail()


class TestDuplicateValidator:
    def test_no_duplicate(self):
        result = DuplicateValidator.validate(
            carrier_id="CAR001",
            bill_number="BILL123",
            existing_bill_id=None
        )
        assert result.is_pass()
        assert result.details["duplicate_detected"] is False
    
    def test_duplicate_detected(self):
        result = DuplicateValidator.validate(
            carrier_id="CAR001",
            bill_number="BILL123",
            existing_bill_id="existing-uuid"
        )
        assert result.is_fail()
        assert result.details["duplicate_detected"] is True
