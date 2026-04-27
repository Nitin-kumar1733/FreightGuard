from sqlalchemy import Column, String, ForeignKey, Numeric, Boolean, DateTime, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.db.base import Base
from app.models.enums import ValidationStatus, CarrierMatchMethod, db_enum
from datetime import datetime
import uuid


class FreightBillValidation(Base):
    __tablename__ = "freight_bill_validations"
    __table_args__ = (
        Index('idx_validation_freight_bill', 'freight_bill_id'),
        Index('idx_validation_confidence', 'overall_confidence_score'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    freight_bill_id = Column(UUID(as_uuid=True), ForeignKey("freight_bills.id", ondelete="CASCADE"), nullable=False, unique=True)
    
    matched_carrier_id = Column(String(50), ForeignKey("carriers.id", ondelete="SET NULL"), nullable=True)
    carrier_match_confidence = Column(Numeric(5, 4), nullable=True)
    carrier_match_method = Column(db_enum(CarrierMatchMethod, "carriermatchmethod"), nullable=True)
    carrier_match_evidence = Column(JSONB, nullable=True)
    
    matched_contract_id = Column(String(50), ForeignKey("carrier_contracts.id", ondelete="SET NULL"), nullable=True)
    contract_match_confidence = Column(Numeric(5, 4), nullable=True)
    contract_candidates = Column(JSONB, nullable=True)
    contract_match_evidence = Column(JSONB, nullable=True)
    
    matched_shipment_id = Column(String(50), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True)
    shipment_match_confidence = Column(Numeric(5, 4), nullable=True)
    shipment_match_evidence = Column(JSONB, nullable=True)
    
    matched_bol_id = Column(String(50), ForeignKey("bills_of_lading.id", ondelete="SET NULL"), nullable=True)
    
    weight_validation_status = Column(db_enum(ValidationStatus, "validationstatus"), nullable=True)
    weight_variance_kg = Column(Numeric(10, 2), nullable=True)
    weight_validation_evidence = Column(JSONB, nullable=True)
    
    rate_validation_status = Column(db_enum(ValidationStatus, "validationstatus"), nullable=True)
    rate_variance_percent = Column(Numeric(5, 2), nullable=True)
    rate_validation_evidence = Column(JSONB, nullable=True)
    
    duplicate_detected = Column(Boolean, nullable=False, default=False)
    duplicate_of_bill_id = Column(UUID(as_uuid=True), ForeignKey("freight_bills.id", ondelete="SET NULL"), nullable=True)
    duplicate_evidence = Column(JSONB, nullable=True)
    
    prior_billed_weight_kg = Column(Numeric(10, 2), nullable=True)
    total_allowed_weight_kg = Column(Numeric(10, 2), nullable=True)
    
    validation_errors = Column(JSONB, nullable=True)
    validation_warnings = Column(JSONB, nullable=True)
    
    overall_confidence_score = Column(Numeric(5, 4), nullable=True)
    confidence_breakdown = Column(JSONB, nullable=True)
    
    validated_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    freight_bill = relationship(
        "FreightBill",
        back_populates="validation",
        foreign_keys=[freight_bill_id],
    )
    
    def __repr__(self):
        return f"<FreightBillValidation(id={self.id}, freight_bill_id={self.freight_bill_id}, confidence={self.overall_confidence_score})>"
