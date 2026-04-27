"""
Freight bill processing service.

Orchestrates the workflow execution and state persistence.
"""

from typing import Dict, Any, Optional
from uuid import UUID
from datetime import datetime
from sqlalchemy.orm import Session

from app.agent.state import create_initial_state, FreightBillWorkflowState
from app.agent.graph import create_workflow_graph, should_interrupt
from app.models.freight_bill import FreightBill
from app.models.validation import FreightBillValidation
from app.models.workflow_state import WorkflowState
from app.models.review import ReviewQueue
from app.models.enums import FreightBillStatus, ReviewPriority
from app.core.logging import get_logger
from app.utils.serialization import to_jsonable

logger = get_logger(__name__)


class ProcessingService:
    """Service for processing freight bills through the workflow."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def process_freight_bill(self, freight_bill: FreightBill) -> FreightBillWorkflowState:
        """
        Process a freight bill through the workflow.
        
        This method:
        1. Creates initial workflow state
        2. Runs the workflow graph
        3. Persists state to database
        4. Creates validation record
        5. Creates review queue entry if needed
        
        Args:
            freight_bill: FreightBill to process
        
        Returns:
            Final workflow state
        """
        logger.info(f"Processing freight bill {freight_bill.id}")
        
        # Create initial state
        bill_data = {
            "carrier_id": freight_bill.carrier_id,
            "carrier_name": freight_bill.carrier_name_raw,
            "bill_number": freight_bill.bill_number,
            "bill_date": freight_bill.bill_date.isoformat(),
            "shipment_reference": freight_bill.shipment_reference,
            "lane": freight_bill.lane,
            "billed_weight_kg": float(freight_bill.billed_weight_kg),
            "rate_per_kg": float(freight_bill.rate_per_kg),
            "billing_unit": freight_bill.billing_unit,
            "base_charge": float(freight_bill.base_charge),
            "fuel_surcharge": float(freight_bill.fuel_surcharge),
            "gst_amount": float(freight_bill.gst_amount),
            "total_amount": float(freight_bill.total_amount),
        }
        
        initial_state = create_initial_state(freight_bill.id, bill_data)
        
        # Create and run workflow
        graph = create_workflow_graph(self.db)
        
        try:
            # Run workflow
            final_state = graph.invoke(initial_state)
            
            logger.info(f"Workflow completed for {freight_bill.id}: {final_state['current_node']}")
            
            # Persist state
            self._persist_workflow_state(freight_bill.id, final_state)
            
            # Create validation record
            self._create_validation_record(freight_bill.id, final_state)
            
            # Update freight bill status
            self._update_freight_bill_status(freight_bill, final_state)
            
            # Create review queue entry if needed
            if final_state.get("needs_review"):
                self._create_review_queue_entry(freight_bill.id, final_state)
            
            self.db.commit()
            
            return final_state
        
        except Exception as e:
            logger.error(f"Workflow execution failed for {freight_bill.id}: {e}", exc_info=True)
            self.db.rollback()
            
            # Update freight bill to error status
            freight_bill.current_status = FreightBillStatus.FLAGGED
            self.db.commit()
            
            raise
    
    def resume_workflow(
        self,
        freight_bill_id: UUID,
        human_decision: str,
        reviewer_id: str,
        reviewer_name: Optional[str] = None,
        notes: Optional[str] = None,
        modifications: Optional[Dict[str, Any]] = None,
    ) -> FreightBillWorkflowState:
        """
        Resume a paused workflow with human decision.
        
        Args:
            freight_bill_id: Freight bill UUID
            human_decision: "approve", "dispute", or "modify"
            reviewer_id: Reviewer user ID
            reviewer_name: Reviewer name
            notes: Review notes
            modifications: Modified values (if decision = "modify")
        
        Returns:
            Final workflow state after resume
        """
        logger.info(f"Resuming workflow for {freight_bill_id} with decision: {human_decision}")
        
        # Load existing workflow state
        workflow_state_record = self.db.query(WorkflowState).filter(
            WorkflowState.freight_bill_id == freight_bill_id
        ).first()
        
        if not workflow_state_record:
            raise ValueError(f"No workflow state found for freight bill {freight_bill_id}")
        
        if not workflow_state_record.interrupted:
            raise ValueError(f"Workflow for {freight_bill_id} is not interrupted")
        
        # Load state data
        state: FreightBillWorkflowState = workflow_state_record.state_data
        
        # Update state with human decision
        state["human_decision"] = human_decision
        state["human_reviewer_id"] = reviewer_id
        state["human_reviewer_name"] = reviewer_name
        state["human_notes"] = notes
        
        if modifications:
            state["modifications"] = modifications
        
        # Create graph and resume from resume_from_review node
        graph = create_workflow_graph(self.db)
        
        try:
            # Resume workflow from resume_from_review node
            # We manually set the entry point to resume_from_review
            state["current_node"] = "resume_from_review"
            
            # Run from resume node
            final_state = graph.invoke(state)
            
            logger.info(f"Workflow resumed and completed for {freight_bill_id}")
            
            # Update workflow state
            self._persist_workflow_state(freight_bill_id, final_state)
            
            # Update validation record
            self._update_validation_record(freight_bill_id, final_state)
            
            # Update freight bill status
            freight_bill = self.db.query(FreightBill).filter(
                FreightBill.id == freight_bill_id
            ).first()
            self._update_freight_bill_status(freight_bill, final_state)
            
            # Mark review as completed
            review_queue = self.db.query(ReviewQueue).filter(
                ReviewQueue.freight_bill_id == freight_bill_id
            ).first()
            if review_queue:
                review_queue.reviewed_at = datetime.utcnow()
                review_queue.review_notes = notes
            
            self.db.commit()
            
            return final_state
        
        except Exception as e:
            logger.error(f"Workflow resume failed for {freight_bill_id}: {e}", exc_info=True)
            self.db.rollback()
            raise
    
    def _persist_workflow_state(self, freight_bill_id: UUID, state: FreightBillWorkflowState):
        """Persist workflow state to database."""
        workflow_state = self.db.query(WorkflowState).filter(
            WorkflowState.freight_bill_id == freight_bill_id
        ).first()
        
        if workflow_state:
            # Update existing
            workflow_state.current_node = state["current_node"]
            workflow_state.state_data = to_jsonable(state)
            workflow_state.interrupted = state.get("interrupted", False)
            workflow_state.interrupt_reason = state.get("interrupt_reason")
            workflow_state.resumed_at = datetime.fromisoformat(state["resumed_at"]) if state.get("resumed_at") else None
            workflow_state.completed_at = datetime.fromisoformat(state["completed_at"]) if state.get("completed_at") else None
        else:
            # Create new
            workflow_state = WorkflowState(
                freight_bill_id=freight_bill_id,
                current_node=state["current_node"],
                state_data=to_jsonable(state),
                interrupted=state.get("interrupted", False),
                interrupt_reason=state.get("interrupt_reason"),
                resumed_at=datetime.fromisoformat(state["resumed_at"]) if state.get("resumed_at") else None,
                completed_at=datetime.fromisoformat(state["completed_at"]) if state.get("completed_at") else None,
            )
            self.db.add(workflow_state)
    
    def _create_validation_record(self, freight_bill_id: UUID, state: FreightBillWorkflowState):
        """Create freight bill validation record."""
        validation = FreightBillValidation(
            freight_bill_id=freight_bill_id,
            matched_carrier_id=state.get("matched_carrier_id"),
            carrier_match_confidence=state.get("carrier_match_confidence"),
            carrier_match_method=state.get("carrier_match_method"),
            carrier_match_evidence=to_jsonable(state.get("carrier_match_evidence")),
            matched_contract_id=state.get("matched_contract_id"),
            contract_match_confidence=state.get("contract_match_confidence"),
            contract_candidates=to_jsonable(state.get("contract_candidates")),
            contract_match_evidence=to_jsonable(state.get("contract_match_evidence")),
            matched_shipment_id=state.get("matched_shipment_id"),
            shipment_match_confidence=state.get("shipment_match_confidence"),
            shipment_match_evidence=to_jsonable(state.get("shipment_match_evidence")),
            matched_bol_id=state.get("matched_bol_id"),
            weight_validation_status=state.get("weight_validation", {}).get("status"),
            weight_variance_kg=state.get("weight_validation_evidence", {}).get("variance_kg"),
            weight_validation_evidence=to_jsonable(state.get("weight_validation_evidence")),
            rate_validation_status=state.get("rate_validation", {}).get("status"),
            rate_variance_percent=state.get("rate_validation_evidence", {}).get("rate_variance_percent"),
            rate_validation_evidence=to_jsonable(state.get("rate_validation_evidence")),
            duplicate_detected=state.get("duplicate_detection", {}).get("is_duplicate", False),
            duplicate_evidence=to_jsonable(state.get("duplicate_evidence")),
            prior_billed_weight_kg=state.get("prior_billed_weight_kg"),
            total_allowed_weight_kg=state.get("total_allowed_weight_kg"),
            validation_errors=to_jsonable(state.get("validation_errors")),
            validation_warnings=to_jsonable(state.get("validation_warnings")),
            overall_confidence_score=state.get("overall_confidence"),
            confidence_breakdown=to_jsonable(state.get("confidence_components")),
        )
        self.db.add(validation)
    
    def _update_validation_record(self, freight_bill_id: UUID, state: FreightBillWorkflowState):
        """Update existing validation record after resume."""
        validation = self.db.query(FreightBillValidation).filter(
            FreightBillValidation.freight_bill_id == freight_bill_id
        ).first()
        
        if validation:
            # Update with any new evidence from resume
            if state.get("modified_values"):
                validation.confidence_breakdown = state.get("confidence_components")
    
    def _update_freight_bill_status(self, freight_bill: FreightBill, state: FreightBillWorkflowState):
        """Update freight bill status based on workflow state."""
        decision = state.get("decision")
        
        if decision == "approved" or decision == "auto_approve":
            freight_bill.current_status = FreightBillStatus.APPROVED
        elif decision == "disputed" or decision == "auto_dispute":
            freight_bill.current_status = FreightBillStatus.DISPUTED
        elif decision == "auto_reject":
            freight_bill.current_status = FreightBillStatus.REJECTED
        elif decision == "needs_review":
            freight_bill.current_status = FreightBillStatus.AWAITING_REVIEW
        else:
            freight_bill.current_status = FreightBillStatus.FLAGGED
    
    def _create_review_queue_entry(self, freight_bill_id: UUID, state: FreightBillWorkflowState):
        """Create review queue entry for manual review."""
        priority_str = state.get("review_priority", "medium")
        priority = ReviewPriority[priority_str.upper()]
        
        review_entry = ReviewQueue(
            freight_bill_id=freight_bill_id,
            priority=priority,
            review_reason=state.get("review_reason", "Requires manual review"),
            review_context=to_jsonable(state.get("review_context")),
        )
        self.db.add(review_entry)
