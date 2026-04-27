from sqlalchemy import Column, String, ForeignKey, DateTime, Text, Numeric, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.db.base import Base
from app.models.enums import ReviewPriority, ReviewAction, db_enum
from datetime import datetime
import uuid


class ReviewQueue(Base):
    __tablename__ = "review_queue"
    __table_args__ = (
        Index('idx_review_queue_status', 'reviewed_at'),
        Index('idx_review_queue_priority', 'priority', 'queued_at'),
        Index('idx_review_queue_assigned', 'assigned_to'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    freight_bill_id = Column(UUID(as_uuid=True), ForeignKey("freight_bills.id", ondelete="CASCADE"), nullable=False, unique=True)
    assigned_to = Column(String(100), nullable=True)
    priority = Column(db_enum(ReviewPriority, "reviewpriority"), nullable=False, default=ReviewPriority.MEDIUM)
    review_reason = Column(Text, nullable=False)
    review_context = Column(JSONB, nullable=True)
    queued_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    reviewed_at = Column(DateTime, nullable=True)
    review_notes = Column(Text, nullable=True)
    
    freight_bill = relationship("FreightBill", back_populates="review_queue_item")
    
    def __repr__(self):
        return f"<ReviewQueue(id={self.id}, freight_bill_id={self.freight_bill_id}, priority={self.priority.value})>"


class HumanReviewDecision(Base):
    __tablename__ = "human_review_decisions"
    __table_args__ = (
        Index('idx_review_decision_freight_bill', 'freight_bill_id'),
        Index('idx_review_decision_reviewer', 'reviewer_id'),
        Index('idx_review_decision_date', 'reviewed_at'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    freight_bill_id = Column(UUID(as_uuid=True), ForeignKey("freight_bills.id", ondelete="CASCADE"), nullable=False)
    reviewer_id = Column(String(100), nullable=False)
    reviewer_name = Column(String(255), nullable=True)
    decision = Column(db_enum(ReviewAction, "reviewaction"), nullable=False)
    override_reason = Column(Text, nullable=True)
    adjusted_amount = Column(Numeric(12, 2), nullable=True)
    modifications = Column(JSONB, nullable=True)
    reviewed_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    notes = Column(Text, nullable=True)
    
    freight_bill = relationship("FreightBill", back_populates="review_decisions")
    
    def __repr__(self):
        return f"<HumanReviewDecision(id={self.id}, freight_bill_id={self.freight_bill_id}, decision={self.decision.value})>"
