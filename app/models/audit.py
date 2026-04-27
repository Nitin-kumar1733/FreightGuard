from sqlalchemy import Column, String, ForeignKey, DateTime, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin
from app.models.enums import AuditEventType, db_enum
from datetime import datetime
import uuid


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index('idx_audit_freight_bill_time', 'freight_bill_id', 'timestamp'),
        Index('idx_audit_event_type', 'event_type'),
        Index('idx_audit_correlation', 'correlation_id'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    freight_bill_id = Column(UUID(as_uuid=True), ForeignKey("freight_bills.id", ondelete="CASCADE"), nullable=True)
    event_type = Column(db_enum(AuditEventType, "auditeventtype"), nullable=False)
    actor = Column(String(50), nullable=False)
    actor_details = Column(JSONB, nullable=True)
    event_data = Column(JSONB, nullable=True)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    correlation_id = Column(UUID(as_uuid=True), nullable=True)
    
    freight_bill = relationship("FreightBill", back_populates="audit_logs")
    
    def __repr__(self):
        return f"<AuditLog(id={self.id}, event_type={self.event_type.value}, actor={self.actor})>"


class GraphEdge(Base, TimestampMixin):
    __tablename__ = "graph_edges"
    __table_args__ = (
        Index('idx_graph_edge_source', 'source_entity_type', 'source_entity_id'),
        Index('idx_graph_edge_target', 'target_entity_type', 'target_entity_id'),
        Index('idx_graph_edge_type', 'edge_type'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_entity_type = Column(String(30), nullable=False)
    source_entity_id = Column(String(100), nullable=False)
    edge_type = Column(String(50), nullable=False)
    target_entity_type = Column(String(30), nullable=False)
    target_entity_id = Column(String(100), nullable=False)
    properties = Column(JSONB, nullable=True)
    
    def __repr__(self):
        return f"<GraphEdge(id={self.id}, {self.source_entity_type}:{self.source_entity_id} --{self.edge_type}-> {self.target_entity_type}:{self.target_entity_id})>"
