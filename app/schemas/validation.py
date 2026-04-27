from pydantic import BaseModel, ConfigDict
from typing import Optional, Dict, Any, List
from decimal import Decimal
from uuid import UUID
from datetime import datetime
from app.models.enums import ValidationStatus, CarrierMatchMethod


class EvidenceDetail(BaseModel):
    source: str
    confidence: float
    reasoning: str
    data: Optional[Dict[str, Any]] = None


class ConfidenceBreakdown(BaseModel):
    carrier_match: float
    contract_match: float
    weight_validation: float
    rate_validation: float
    duplicate_check: float
    weights: Dict[str, float]


class ValidationResponse(BaseModel):
    id: UUID
    freight_bill_id: UUID
    
    matched_carrier_id: Optional[str]
    carrier_match_confidence: Optional[Decimal]
    carrier_match_method: Optional[CarrierMatchMethod]
    carrier_match_evidence: Optional[Dict[str, Any]]
    
    matched_contract_id: Optional[str]
    contract_match_confidence: Optional[Decimal]
    contract_candidates: Optional[List[Dict[str, Any]]]
    contract_match_evidence: Optional[Dict[str, Any]]
    
    matched_shipment_id: Optional[str]
    shipment_match_confidence: Optional[Decimal]
    shipment_match_evidence: Optional[Dict[str, Any]]
    
    matched_bol_id: Optional[str]
    
    weight_validation_status: Optional[ValidationStatus]
    weight_variance_kg: Optional[Decimal]
    weight_validation_evidence: Optional[Dict[str, Any]]
    
    rate_validation_status: Optional[ValidationStatus]
    rate_variance_percent: Optional[Decimal]
    rate_validation_evidence: Optional[Dict[str, Any]]
    
    duplicate_detected: bool
    duplicate_of_bill_id: Optional[UUID]
    duplicate_evidence: Optional[Dict[str, Any]]
    
    prior_billed_weight_kg: Optional[Decimal]
    total_allowed_weight_kg: Optional[Decimal]
    
    validation_errors: Optional[List[str]]
    validation_warnings: Optional[List[str]]
    
    overall_confidence_score: Optional[Decimal]
    confidence_breakdown: Optional[Dict[str, Any]]
    
    validated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)
