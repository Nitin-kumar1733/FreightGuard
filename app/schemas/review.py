from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Dict, Any
from decimal import Decimal
from uuid import UUID
from datetime import datetime
from app.models.enums import ReviewPriority, ReviewAction


class ReviewQueueItem(BaseModel):
    id: UUID
    freight_bill_id: UUID
    bill_number: str
    carrier_name: str
    lane: str
    total_amount: Decimal
    priority: ReviewPriority
    review_reason: str
    review_context: Optional[Dict[str, Any]]
    queued_at: datetime
    assigned_to: Optional[str]
    confidence_score: Optional[Decimal]
    
    model_config = ConfigDict(from_attributes=True)


class HumanReviewSubmit(BaseModel):
    decision: ReviewAction = Field(..., description="Review decision: approve, dispute, modify, request_info")
    reviewer_id: str = Field(..., description="ID of the reviewer")
    reviewer_name: Optional[str] = Field(None, description="Name of the reviewer")
    notes: Optional[str] = Field(None, description="Review notes")
    override_reason: Optional[str] = Field(None, description="Reason for overriding system decision")
    adjusted_amount: Optional[Decimal] = Field(None, description="Adjusted bill amount if modified")
    modifications: Optional[Dict[str, Any]] = Field(None, description="Specific modifications made")
    
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "decision": "approve",
            "reviewer_id": "ops_user_123",
            "reviewer_name": "John Doe",
            "notes": "Verified rate increase with carrier via email",
            "override_reason": "Carrier confirmed new rate effective from Feb 1"
        }
    })


class HumanReviewResponse(BaseModel):
    id: UUID
    freight_bill_id: UUID
    reviewer_id: str
    reviewer_name: Optional[str]
    decision: ReviewAction
    override_reason: Optional[str]
    adjusted_amount: Optional[Decimal]
    modifications: Optional[Dict[str, Any]]
    reviewed_at: datetime
    notes: Optional[str]
    
    model_config = ConfigDict(from_attributes=True)
