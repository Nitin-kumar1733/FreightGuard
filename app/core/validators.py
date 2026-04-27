from typing import Optional, Dict, Any, List
from decimal import Decimal
from datetime import date
from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class ValidationResult:
    def __init__(self):
        self.status: str = "pass"
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.details: Dict[str, Any] = {}
    
    def add_error(self, message: str):
        self.errors.append(message)
        self.status = "fail"
    
    def add_warning(self, message: str):
        self.warnings.append(message)
        if self.status == "pass":
            self.status = "warning"
    
    def is_pass(self) -> bool:
        return self.status == "pass"
    
    def is_fail(self) -> bool:
        return self.status == "fail"


class WeightValidator:
    @staticmethod
    def validate(
        billed_weight_kg: Decimal,
        actual_weight_kg: Optional[Decimal],
        prior_billed_weight_kg: Decimal,
        total_allowed_weight_kg: Optional[Decimal]
    ) -> ValidationResult:
        result = ValidationResult()
        
        if actual_weight_kg:
            variance_kg = abs(billed_weight_kg - actual_weight_kg)
            variance_percent = (variance_kg / actual_weight_kg * 100) if actual_weight_kg > 0 else 0
            
            result.details["actual_weight_kg"] = float(actual_weight_kg)
            result.details["variance_kg"] = float(variance_kg)
            result.details["variance_percent"] = float(variance_percent)
            
            if variance_percent > 10:
                result.add_error(f"Weight variance {variance_percent:.1f}% exceeds 10% threshold")
            elif variance_percent > settings.WEIGHT_VARIANCE_TOLERANCE_PERCENT:
                result.add_warning(f"Weight variance {variance_percent:.1f}% exceeds {settings.WEIGHT_VARIANCE_TOLERANCE_PERCENT}% tolerance")
        
        if total_allowed_weight_kg:
            total_billed = prior_billed_weight_kg + billed_weight_kg
            
            result.details["prior_billed_weight_kg"] = float(prior_billed_weight_kg)
            result.details["total_billed_weight_kg"] = float(total_billed)
            result.details["total_allowed_weight_kg"] = float(total_allowed_weight_kg)
            
            if total_billed > total_allowed_weight_kg:
                over_billing = total_billed - total_allowed_weight_kg
                result.add_error(f"Over-billing detected: {over_billing:.2f} kg exceeds shipment total")
        
        return result


class RateValidator:
    @staticmethod
    def validate(
        billed_rate_per_kg: Decimal,
        contract_rate_per_kg: Optional[Decimal],
        billed_base_charge: Decimal,
        expected_base_charge: Optional[Decimal],
        billed_fuel_surcharge: Decimal,
        expected_fuel_surcharge: Optional[Decimal]
    ) -> ValidationResult:
        result = ValidationResult()
        
        if contract_rate_per_kg:
            rate_variance = abs(billed_rate_per_kg - contract_rate_per_kg)
            rate_variance_percent = (rate_variance / contract_rate_per_kg * 100) if contract_rate_per_kg > 0 else 0
            
            result.details["contract_rate_per_kg"] = float(contract_rate_per_kg)
            result.details["rate_variance_percent"] = float(rate_variance_percent)
            
            if rate_variance_percent > 5:
                result.add_error(f"Rate variance {rate_variance_percent:.1f}% exceeds 5% threshold")
            elif rate_variance_percent > settings.RATE_VARIANCE_TOLERANCE_PERCENT:
                result.add_warning(f"Rate variance {rate_variance_percent:.1f}% exceeds {settings.RATE_VARIANCE_TOLERANCE_PERCENT}% tolerance")
        
        if expected_base_charge:
            base_variance = abs(billed_base_charge - expected_base_charge)
            base_variance_percent = (base_variance / expected_base_charge * 100) if expected_base_charge > 0 else 0
            
            result.details["expected_base_charge"] = float(expected_base_charge)
            result.details["base_charge_variance_percent"] = float(base_variance_percent)
            
            if base_variance_percent > 5:
                result.add_error(f"Base charge variance {base_variance_percent:.1f}% exceeds 5%")
            elif base_variance_percent > 2:
                result.add_warning(f"Base charge variance {base_variance_percent:.1f}% detected")
        
        if expected_fuel_surcharge:
            fuel_variance = abs(billed_fuel_surcharge - expected_fuel_surcharge)
            fuel_variance_percent = (fuel_variance / expected_fuel_surcharge * 100) if expected_fuel_surcharge > 0 else 0
            
            result.details["expected_fuel_surcharge"] = float(expected_fuel_surcharge)
            result.details["fuel_surcharge_variance_percent"] = float(fuel_variance_percent)
            
            if fuel_variance_percent > 5:
                result.add_error(f"Fuel surcharge variance {fuel_variance_percent:.1f}% exceeds 5%")
        
        return result


class ContractDateValidator:
    @staticmethod
    def validate(
        bill_date: date,
        contract_effective_date: date,
        contract_expiry_date: date
    ) -> ValidationResult:
        result = ValidationResult()
        
        result.details["bill_date"] = bill_date.isoformat()
        result.details["contract_effective_date"] = contract_effective_date.isoformat()
        result.details["contract_expiry_date"] = contract_expiry_date.isoformat()
        
        if bill_date < contract_effective_date:
            result.add_error(f"Bill date {bill_date} is before contract effective date {contract_effective_date}")
        elif bill_date > contract_expiry_date:
            days_expired = (bill_date - contract_expiry_date).days
            if days_expired > 30:
                result.add_error(f"Bill date is {days_expired} days after contract expiry")
            else:
                result.add_warning(f"Bill date is {days_expired} days after contract expiry (grace period)")
        
        return result


class DuplicateValidator:
    @staticmethod
    def validate(
        carrier_id: Optional[str],
        bill_number: str,
        existing_bill_id: Optional[str]
    ) -> ValidationResult:
        result = ValidationResult()
        
        if existing_bill_id:
            result.add_error(f"Duplicate bill detected: {bill_number} already exists (ID: {existing_bill_id})")
            result.details["duplicate_of"] = existing_bill_id
            result.details["duplicate_detected"] = True
        else:
            result.details["duplicate_detected"] = False
        
        return result
