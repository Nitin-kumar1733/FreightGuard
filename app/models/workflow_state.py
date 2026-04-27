from sqlalchemy import Column, String, ForeignKey, Boolean, DateTime, Text, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin
from datetime import datetime
import uuid


class WorkflowState(Base, TimestampMixin):
    __tablename__ = "workflow_states"
    __table_args__ = (
        Index('idx_workflow_freight_bill', 'freight_bill_id'),
        Index('idx_workflow_interrupted', 'interrupted'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    freight_bill_id = Column(UUID(as_uuid=True), ForeignKey("freight_bills.id", ondelete="CASCADE"), nullable=False, unique=True)
    current_node = Column(String(50), nullable=False)
    state_data = Column(JSONB, nullable=False)
    interrupted = Column(Boolean, nullable=False, default=False)
    interrupt_reason = Column(Text, nullable=True)
    resumed_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    freight_bill = relationship("FreightBill", back_populates="workflow_state")
    
    def __repr__(self):
        return f"<WorkflowState(id={self.id}, freight_bill_id={self.freight_bill_id}, node={self.current_node})>"
