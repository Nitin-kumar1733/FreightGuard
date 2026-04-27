"""
LangGraph workflow state definition.

This defines the state structure that flows through the workflow nodes.
State is persisted to Postgres for interrupt/resume capability.
"""

from typing import TypedDict, Optional, List, Dict, Any
from datetime import datetime
from decimal import Decimal
from uuid import UUID


class FreightBillWorkflowState(TypedDict, total=False):
    """
    State for freight bill processing workflow.
    
    This state flows through all workflow nodes and is persisted
    to the workflow_states table for interrupt/resume.
    """
    
    # ========================================================================
    # INPUT DATA
    # ========================================================================
    
    freight_bill_id: str  # UUID as string
    bill_data: Dict[str, Any]  # Raw freight bill data
    
    # ========================================================================
    # MATCHING RESULTS
    # ========================================================================
    
    # Carrier matching
    carrier_match_result: Optional[Dict[str, Any]]
    matched_carrier_id: Optional[str]
    carrier_match_confidence: float
    carrier_match_method: str
    
    # Contract matching
    contract_match_result: Optional[Dict[str, Any]]
    matched_contract_id: Optional[str]
    contract_match_confidence: float
    contract_candidates: List[Dict[str, Any]]
    
    # Shipment matching
    shipment_match_result: Optional[Dict[str, Any]]
    matched_shipment_id: Optional[str]
    shipment_match_confidence: float
    prior_billed_weight_kg: float
    total_allowed_weight_kg: float
    
    # BOL matching
    bol_match_result: Optional[Dict[str, Any]]
    matched_bol_id: Optional[str]
    
    # ========================================================================
    # VALIDATION RESULTS
    # ========================================================================
    
    weight_validation: Optional[Dict[str, Any]]
    rate_validation: Optional[Dict[str, Any]]
    duplicate_detection: Optional[Dict[str, Any]]
    unit_reconciliation: Optional[Dict[str, Any]]
    
    validation_errors: List[str]
    validation_warnings: List[str]
    
    # ========================================================================
    # CONFIDENCE & DECISION
    # ========================================================================
    
    confidence_components: Dict[str, float]
    overall_confidence: float
    
    decision: str  # "auto_approve", "auto_dispute", "needs_review"
    decision_reason: str
    
    # ========================================================================
    # HUMAN REVIEW (if needed)
    # ========================================================================
    
    needs_review: bool
    review_priority: str  # "high", "medium", "low"
    review_reason: str
    review_context: Dict[str, Any]
    
    # Human decision
    human_decision: Optional[str]  # "approve", "dispute", "modify"
    human_reviewer_id: Optional[str]
    human_reviewer_name: Optional[str]
    human_notes: Optional[str]
    
    # Modifications (if decision = "modify")
    modifications: Optional[Dict[str, Any]]
    modified_values: Optional[Dict[str, Any]]
    
    # ========================================================================
    # WORKFLOW CONTROL
    # ========================================================================
    
    current_node: str
    next_node: Optional[str]
    interrupted: bool
    interrupt_reason: Optional[str]
    
    # Timestamps
    started_at: str  # ISO format
    interrupted_at: Optional[str]
    resumed_at: Optional[str]
    completed_at: Optional[str]
    
    # ========================================================================
    # AUDIT TRAIL
    # ========================================================================
    
    workflow_events: List[Dict[str, Any]]
    
    # ========================================================================
    # EVIDENCE (for storage)
    # ========================================================================
    
    carrier_match_evidence: Optional[Dict[str, Any]]
    contract_match_evidence: Optional[Dict[str, Any]]
    shipment_match_evidence: Optional[Dict[str, Any]]
    weight_validation_evidence: Optional[Dict[str, Any]]
    rate_validation_evidence: Optional[Dict[str, Any]]
    duplicate_evidence: Optional[Dict[str, Any]]


def create_initial_state(freight_bill_id: UUID, bill_data: Dict[str, Any]) -> FreightBillWorkflowState:
    """
    Create initial workflow state for a new freight bill.
    
    Args:
        freight_bill_id: Freight bill UUID
        bill_data: Raw freight bill data
    
    Returns:
        Initial workflow state
    """
    return FreightBillWorkflowState(
        # Input
        freight_bill_id=str(freight_bill_id),
        bill_data=bill_data,
        
        # Matching results (to be populated)
        carrier_match_result=None,
        matched_carrier_id=None,
        carrier_match_confidence=0.0,
        carrier_match_method="unknown",
        
        contract_match_result=None,
        matched_contract_id=None,
        contract_match_confidence=0.0,
        contract_candidates=[],
        
        shipment_match_result=None,
        matched_shipment_id=None,
        shipment_match_confidence=0.0,
        prior_billed_weight_kg=0.0,
        total_allowed_weight_kg=0.0,
        
        bol_match_result=None,
        matched_bol_id=None,
        
        # Validation results (to be populated)
        weight_validation=None,
        rate_validation=None,
        duplicate_detection=None,
        unit_reconciliation=None,
        
        validation_errors=[],
        validation_warnings=[],
        
        # Confidence & decision (to be calculated)
        confidence_components={},
        overall_confidence=0.0,
        
        decision="pending",
        decision_reason="",
        
        # Review (to be determined)
        needs_review=False,
        review_priority="medium",
        review_reason="",
        review_context={},
        
        human_decision=None,
        human_reviewer_id=None,
        human_reviewer_name=None,
        human_notes=None,
        
        modifications=None,
        modified_values=None,
        
        # Workflow control
        current_node="start",
        next_node="match_carrier",
        interrupted=False,
        interrupt_reason=None,
        
        # Timestamps
        started_at=datetime.utcnow().isoformat(),
        interrupted_at=None,
        resumed_at=None,
        completed_at=None,
        
        # Audit trail
        workflow_events=[
            {
                "node": "start",
                "timestamp": datetime.utcnow().isoformat(),
                "event": "workflow_started",
            }
        ],
        
        # Evidence
        carrier_match_evidence=None,
        contract_match_evidence=None,
        shipment_match_evidence=None,
        weight_validation_evidence=None,
        rate_validation_evidence=None,
        duplicate_evidence=None,
    )


def add_workflow_event(state: FreightBillWorkflowState, node: str, event: str, data: Optional[Dict[str, Any]] = None):
    """Add an event to the workflow audit trail."""
    event_entry = {
        "node": node,
        "timestamp": datetime.utcnow().isoformat(),
        "event": event,
    }
    if data:
        event_entry["data"] = data
    
    state["workflow_events"].append(event_entry)
