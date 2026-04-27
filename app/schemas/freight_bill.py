from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID
from app.models.enums import FreightBillStatus


class FreightBillCreate(BaseModel):
    carrier_id: Optional[str] = Field(None, description="Known carrier ID if available")
    carrier_name: str = Field(..., description="Carrier name as it appears on the bill")
    bill_number: str = Field(..., description="Unique bill number from carrier")
    bill_date: date = Field(..., description="Date on the freight bill")
    shipment_reference: Optional[str] = Field(None, description="Reference to existing shipment")
    lane: str = Field(..., description="Route/lane (e.g., DEL-BOM)")
    billed_weight_kg: Decimal = Field(..., gt=0, description="Weight billed in kilograms")
    rate_per_kg: Decimal = Field(..., gt=0, description="Rate per kilogram")
    billing_unit: str = Field(default="kg", description="Billing unit (kg or FTL)")
    base_charge: Decimal = Field(..., ge=0, description="Base transportation charge")
    fuel_surcharge: Decimal = Field(..., ge=0, description="Fuel surcharge amount")
    gst_amount: Decimal = Field(..., ge=0, description="GST/tax amount")
    total_amount: Decimal = Field(..., gt=0, description="Total bill amount")
    
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "carrier_id": "CAR001",
            "carrier_name": "Safexpress Logistics",
            "bill_number": "SFX/2025/00234",
            "bill_date": "2025-02-15",
            "shipment_reference": "SHP-2025-002",
            "lane": "DEL-BLR",
            "billed_weight_kg": 850,
            "rate_per_kg": 15.00,
            "billing_unit": "kg",
            "base_charge": 12750.00,
            "fuel_surcharge": 1020.00,
            "gst_amount": 2479.00,
            "total_amount": 16249.00
        }
    })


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
    current_status: FreightBillStatus
    is_duplicate_attempt: bool
    submitted_at: datetime
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class FreightBillDetail(BaseModel):
    freight_bill: FreightBillResponse
    validation: Optional[Dict[str, Any]] = None
    workflow_state: Optional[Dict[str, Any]] = None
    audit_trail: List[Dict[str, Any]] = []
    review_status: Optional[Dict[str, Any]] = None
    
    model_config = ConfigDict(from_attributes=True)
