from sqlalchemy import Column, String, Date, ForeignKey, Numeric, DateTime, Index, Boolean
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin
from app.models.enums import FreightBillStatus, db_enum
from datetime import datetime
import uuid


class FreightBill(Base, TimestampMixin):
    __tablename__ = "freight_bills"
    __table_args__ = (
        Index('idx_freight_bill_carrier_number', 'carrier_id', 'bill_number'),
        Index('idx_freight_bill_status', 'current_status'),
        Index('idx_freight_bill_submitted', 'submitted_at'),
        Index('idx_freight_bill_shipment', 'shipment_reference'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    carrier_id = Column(String(50), ForeignKey("carriers.id", ondelete="SET NULL"), nullable=True)
    carrier_name_raw = Column(String(255), nullable=False)
    bill_number = Column(String(100), nullable=False)
    bill_date = Column(Date, nullable=False)
    shipment_reference = Column(String(50), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True)
    lane = Column(String(50), nullable=False)
    billed_weight_kg = Column(Numeric(10, 2), nullable=False)
    rate_per_kg = Column(Numeric(10, 2), nullable=False)
    billing_unit = Column(String(10), nullable=False, default="kg")
    base_charge = Column(Numeric(12, 2), nullable=False)
    fuel_surcharge = Column(Numeric(12, 2), nullable=False)
    gst_amount = Column(Numeric(12, 2), nullable=False)
    total_amount = Column(Numeric(12, 2), nullable=False)
    submitted_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    current_status = Column(db_enum(FreightBillStatus, "freightbillstatus"), nullable=False, default=FreightBillStatus.INGESTED)
    is_duplicate_attempt = Column(Boolean, nullable=False, default=False)
    raw_payload = Column(JSONB, nullable=True)
    
    carrier = relationship("Carrier", back_populates="freight_bills")
    shipment = relationship("Shipment", back_populates="freight_bills")
    validation = relationship(
        "FreightBillValidation",
        back_populates="freight_bill",
        uselist=False,
        cascade="all, delete-orphan",
        foreign_keys="FreightBillValidation.freight_bill_id",
    )
    workflow_state = relationship("WorkflowState", back_populates="freight_bill", uselist=False, cascade="all, delete-orphan")
    review_queue_item = relationship("ReviewQueue", back_populates="freight_bill", uselist=False, cascade="all, delete-orphan")
    review_decisions = relationship("HumanReviewDecision", back_populates="freight_bill", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="freight_bill", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<FreightBill(id={self.id}, bill_number={self.bill_number}, status={self.current_status.value})>"
