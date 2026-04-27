from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.audit import AuditLog, GraphEdge
from app.repositories.base import BaseRepository
from app.core.logging import get_logger

logger = get_logger(__name__)


# Standard event types for consistency
class AuditEventTypes:
    """Standard audit event types for consistent logging."""
    
    # Freight Bill Events
    BILL_SUBMITTED = "freight_bill.submitted"
    BILL_VALIDATED = "freight_bill.validated"
    BILL_APPROVED = "freight_bill.approved"
    BILL_REJECTED = "freight_bill.rejected"
    BILL_FLAGGED = "freight_bill.flagged"
    
    # Workflow Events
    WORKFLOW_STARTED = "workflow.started"
    WORKFLOW_COMPLETED = "workflow.completed"
    WORKFLOW_INTERRUPTED = "workflow.interrupted"
    WORKFLOW_RESUMED = "workflow.resumed"
    WORKFLOW_ERROR = "workflow.error"
    
    # Matching Events
    CARRIER_MATCHED = "carrier.matched"
    CONTRACT_MATCHED = "contract.matched"
    SHIPMENT_MATCHED = "shipment.matched"
    
    # Validation Events
    VALIDATION_PASSED = "validation.passed"
    VALIDATION_FAILED = "validation.failed"
    VALIDATION_WARNING = "validation.warning"
    DUPLICATE_DETECTED = "validation.duplicate_detected"
    
    # Review Events
    REVIEW_QUEUED = "review.queued"
    REVIEW_STARTED = "review.started"
    REVIEW_COMPLETED = "review.completed"
    REVIEW_ESCALATED = "review.escalated"
    
    # Decision Events
    DECISION_AUTO_APPROVE = "decision.auto_approved"
    DECISION_AUTO_REJECT = "decision.auto_rejected"
    DECISION_NEEDS_REVIEW = "decision.needs_review"


class AuditRepository(BaseRepository[AuditLog]):
    def __init__(self, db: Session):
        super().__init__(AuditLog, db)
    
    def log_event(
        self,
        event_type: str,
        actor: str,
        freight_bill_id: Optional[UUID] = None,
        event_data: Optional[dict] = None,
        correlation_id: Optional[UUID] = None,
        severity: str = "info"
    ) -> AuditLog:
        """
        Log an audit event.
        
        Args:
            event_type: Type of event (use AuditEventTypes constants)
            actor: Who/what triggered the event (user_id, "system", "api", "workflow")
            freight_bill_id: Associated freight bill if applicable
            event_data: Additional event context
            correlation_id: Request correlation ID for tracing
            severity: Event severity (info, warning, error)
        """
        log = AuditLog(
            freight_bill_id=freight_bill_id,
            event_type=event_type,
            actor=actor,
            event_data={
                **(event_data or {}),
                "severity": severity,
                "logged_at": datetime.utcnow().isoformat(),
            },
            correlation_id=correlation_id
        )
        
        logger.info(
            f"Audit: {event_type}",
            extra={
                "freight_bill_id": str(freight_bill_id) if freight_bill_id else None,
                "actor": actor,
                "event_data": event_data,
            }
        )
        
        return self.create(log)
    
    def log_workflow_event(
        self,
        freight_bill_id: UUID,
        node: str,
        action: str,
        details: Dict[str, Any],
        correlation_id: Optional[UUID] = None
    ) -> AuditLog:
        """Log a workflow node execution event."""
        return self.log_event(
            event_type=f"workflow.node.{node}",
            actor="workflow",
            freight_bill_id=freight_bill_id,
            event_data={
                "node": node,
                "action": action,
                **details
            },
            correlation_id=correlation_id
        )
    
    def log_decision(
        self,
        freight_bill_id: UUID,
        decision: str,
        confidence: float,
        reason: str,
        correlation_id: Optional[UUID] = None
    ) -> AuditLog:
        """Log a decision event with full context."""
        event_type = {
            "auto_approve": AuditEventTypes.DECISION_AUTO_APPROVE,
            "auto_reject": AuditEventTypes.DECISION_AUTO_REJECT,
            "needs_review": AuditEventTypes.DECISION_NEEDS_REVIEW,
        }.get(decision, f"decision.{decision}")
        
        return self.log_event(
            event_type=event_type,
            actor="system",
            freight_bill_id=freight_bill_id,
            event_data={
                "decision": decision,
                "confidence": confidence,
                "reason": reason,
            },
            correlation_id=correlation_id
        )
    
    def get_freight_bill_history(self, freight_bill_id: UUID) -> List[AuditLog]:
        """Get complete audit history for a freight bill."""
        return self.db.query(AuditLog).filter(
            AuditLog.freight_bill_id == freight_bill_id
        ).order_by(AuditLog.timestamp.asc()).all()
    
    def get_recent_events(
        self,
        hours: int = 24,
        event_type: Optional[str] = None
    ) -> List[AuditLog]:
        """Get recent audit events for monitoring."""
        since = datetime.utcnow() - timedelta(hours=hours)
        query = self.db.query(AuditLog).filter(AuditLog.timestamp >= since)
        
        if event_type:
            query = query.filter(AuditLog.event_type == event_type)
        
        return query.order_by(AuditLog.timestamp.desc()).limit(1000).all()
    
    def get_event_counts(self, hours: int = 24) -> Dict[str, int]:
        """Get event counts by type for metrics."""
        since = datetime.utcnow() - timedelta(hours=hours)
        results = self.db.query(
            AuditLog.event_type,
            func.count(AuditLog.id)
        ).filter(
            AuditLog.timestamp >= since
        ).group_by(AuditLog.event_type).all()
        
        return {event_type: count for event_type, count in results}


class GraphEdgeRepository(BaseRepository[GraphEdge]):
    def __init__(self, db: Session):
        super().__init__(GraphEdge, db)
    
    def create_edge(
        self,
        source_type: str,
        source_id: str,
        edge_type: str,
        target_type: str,
        target_id: str,
        properties: Optional[dict] = None
    ) -> GraphEdge:
        edge = GraphEdge(
            source_entity_type=source_type,
            source_entity_id=source_id,
            edge_type=edge_type,
            target_entity_type=target_type,
            target_entity_id=target_id,
            properties=properties
        )
        return self.create(edge)
    
    def find_edges_from(self, entity_type: str, entity_id: str) -> List[GraphEdge]:
        return self.db.query(GraphEdge).filter(
            GraphEdge.source_entity_type == entity_type,
            GraphEdge.source_entity_id == entity_id
        ).all()
    
    def find_edges_to(self, entity_type: str, entity_id: str) -> List[GraphEdge]:
        return self.db.query(GraphEdge).filter(
            GraphEdge.target_entity_type == entity_type,
            GraphEdge.target_entity_id == entity_id
        ).all()
    
    def get_all_edges(self) -> List[GraphEdge]:
        return self.db.query(GraphEdge).all()
