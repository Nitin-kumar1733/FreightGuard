from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any, Generic, TypeVar
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID
from enum import Enum

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    success: bool = True
    data: Optional[T] = None
    error: Optional[str] = None
    message: Optional[str] = None
    request_id: Optional[str] = None


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int = 1
    page_size: int = 50
    has_more: bool = False


class ReviewDecision(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"
    DISPUTE = "dispute"
    MODIFY = "modify"
    REQUEST_INFO = "request_info"


class BillingUnit(str, Enum):
    KG = "kg"
    FTL = "FTL"
    UNIT = "unit"


class FreightBillSubmit(BaseModel):
    carrier_id: Optional[str] = None
    carrier_name: str = Field(..., description="Carrier name as it appears on the bill")
    bill_number: str
    bill_date: date
    shipment_reference: Optional[str] = None
    lane: str
    billed_weight_kg: Decimal = Field(..., gt=0, description="Weight must be positive")
    rate_per_kg: Decimal = Field(..., ge=0, description="Rate must be non-negative")
    billing_unit: str = "kg"
    base_charge: Decimal = Field(..., ge=0)
    fuel_surcharge: Decimal = Field(..., ge=0)
    gst_amount: Decimal = Field(..., ge=0)
    total_amount: Decimal = Field(..., gt=0)
    idempotency_key: Optional[str] = Field(None, description="Client-provided key for duplicate request protection")

    @field_validator("bill_number")
    @classmethod
    def validate_bill_number(cls, v: str) -> str:
        if not v or len(v.strip()) < 3:
            raise ValueError("Bill number must be at least 3 characters")
        return v.strip()

    @field_validator("lane")
    @classmethod
    def validate_lane(cls, v: str) -> str:
        if not v or "-" not in v:
            raise ValueError("Lane must be in format 'ORIGIN-DESTINATION' (e.g., 'DEL-BLR')")
        return v.strip().upper()


class FreightBillResponse(BaseModel):
    id: UUID
    carrier_id: Optional[str]
    carrier_name_raw: str
    bill_number: str
    bill_date: date
    shipment_reference: Optional[str]
    lane: str
    billed_weight_kg: Decimal
    rate_per_kg: Decimal
    billing_unit: str
    base_charge: Decimal
    fuel_surcharge: Decimal
    gst_amount: Decimal
    total_amount: Decimal
    current_status: str
    submitted_at: datetime

    class Config:
        from_attributes = True


class FreightBillListItem(BaseModel):
    id: UUID
    bill_number: str
    carrier_name: str
    lane: str
    bill_date: date
    total_amount: Decimal
    current_status: str
    overall_confidence_score: Optional[Decimal] = None
    status_reason: Optional[str] = None
    submitted_at: datetime


class FreightBillImportRequest(BaseModel):
    bills: List[FreightBillSubmit]


class FreightBillImportResult(BaseModel):
    bill_number: str
    success: bool
    freight_bill_id: Optional[UUID] = None
    status: Optional[str] = None
    error: Optional[str] = None


class FreightBillImportResponse(BaseModel):
    submitted_count: int
    failed_count: int
    results: List[FreightBillImportResult]


class ValidationResponse(BaseModel):
    freight_bill_id: UUID
    matched_carrier_id: Optional[str] = None
    carrier_match_confidence: Optional[Decimal] = None
    carrier_match_method: Optional[str] = None
    carrier_match_evidence: Optional[Dict[str, Any]] = None

    matched_contract_id: Optional[str] = None
    contract_match_confidence: Optional[Decimal] = None
    contract_candidates: Optional[List[Dict[str, Any]]] = None
    contract_match_evidence: Optional[Dict[str, Any]] = None

    matched_shipment_id: Optional[str] = None
    shipment_match_confidence: Optional[Decimal] = None
    shipment_match_evidence: Optional[Dict[str, Any]] = None
    matched_bol_id: Optional[str] = None

    weight_validation_status: Optional[str] = None
    weight_variance_kg: Optional[Decimal] = None
    weight_validation_evidence: Optional[Dict[str, Any]] = None

    rate_validation_status: Optional[str] = None
    rate_variance_percent: Optional[Decimal] = None
    rate_validation_evidence: Optional[Dict[str, Any]] = None

    duplicate_detected: bool = False
    duplicate_evidence: Optional[Dict[str, Any]] = None

    prior_billed_weight_kg: Optional[Decimal] = None
    total_allowed_weight_kg: Optional[Decimal] = None

    validation_errors: Optional[List[str]] = None
    validation_warnings: Optional[List[str]] = None
    overall_confidence_score: Optional[Decimal] = None
    confidence_breakdown: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class FreightBillDetail(BaseModel):
    freight_bill: FreightBillResponse
    validation: Optional[ValidationResponse]
    workflow_state: Optional[Dict[str, Any]]
    audit_trail: List[Dict[str, Any]]
    review_status: Optional[Dict[str, Any]] = None
    status_reason: Optional[str] = None


class ReviewQueueItem(BaseModel):
    id: UUID
    freight_bill_id: UUID
    bill_number: str
    carrier_name: str
    lane: str
    total_amount: Decimal
    priority: str
    review_reason: str
    review_context: Optional[Dict[str, Any]] = None
    queued_at: datetime
    assigned_to: Optional[str] = None
    confidence_score: Optional[Decimal]


class HumanReviewSubmit(BaseModel):
    decision: ReviewDecision = Field(..., description="Review decision")
    reviewer_id: str = Field(..., min_length=1)
    reviewer_name: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = Field(None, max_length=2000)
    adjusted_amount: Optional[Decimal] = Field(None, ge=0)
    override_reason: Optional[str] = Field(None, max_length=500)
    modifications: Optional[Dict[str, Any]] = Field(None, description="Field modifications for 'modify' decision")

    @field_validator("override_reason")
    @classmethod
    def require_override_reason_for_dispute(cls, v: Optional[str], info) -> Optional[str]:
        return v


class HumanReviewResponse(BaseModel):
    freight_bill_id: UUID
    decision: str
    reviewer_id: str
    reviewed_at: datetime
    notes: Optional[str]

    class Config:
        from_attributes = True
