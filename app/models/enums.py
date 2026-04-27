from enum import Enum
from sqlalchemy import Enum as SQLEnum


class FreightBillStatus(str, Enum):
    INGESTED = "ingested"
    MATCHING = "matching"
    AWAITING_REVIEW = "awaiting_review"
    APPROVED = "approved"
    DISPUTED = "disputed"
    FLAGGED = "flagged"
    COMPLETED = "completed"
    REJECTED = "rejected"


class ReviewAction(str, Enum):
    APPROVE = "approve"
    DISPUTE = "dispute"
    MODIFY = "modify"
    REQUEST_INFO = "request_info"


class CarrierMatchMethod(str, Enum):
    EXACT = "exact"
    FUZZY_LLM = "fuzzy_llm"
    MANUAL = "manual"
    UNKNOWN = "unknown"


class ValidationStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    WARNING = "warning"
    NOT_APPLICABLE = "not_applicable"


class ContractStatus(str, Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    SUPERSEDED = "superseded"
    DRAFT = "draft"


class ShipmentStatus(str, Enum):
    PLANNED = "planned"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    PARTIALLY_DELIVERED = "partially_delivered"
    CANCELLED = "cancelled"


class ReviewPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class AuditEventType(str, Enum):
    FREIGHT_BILL_SUBMITTED = "freight_bill.submitted"
    CARRIER_MATCHED = "carrier.matched"
    CONTRACT_MATCHED = "contract.matched"
    SHIPMENT_MATCHED = "shipment.matched"
    VALIDATION_COMPLETED = "validation.completed"
    CONFIDENCE_SCORED = "confidence.scored"
    DECISION_AUTO_APPROVED = "decision.auto_approved"
    DECISION_AUTO_REJECTED = "decision.auto_rejected"
    REVIEW_QUEUED = "review.queued"
    REVIEW_ASSIGNED = "review.assigned"
    REVIEW_COMPLETED = "review.completed"
    FREIGHT_BILL_APPROVED = "freight_bill.approved"
    FREIGHT_BILL_REJECTED = "freight_bill.rejected"
    FREIGHT_BILL_DISPUTED = "freight_bill.disputed"
    FREIGHT_BILL_MODIFIED = "freight_bill.modified"
    DUPLICATE_DETECTED = "duplicate.detected"
    WORKFLOW_INTERRUPTED = "workflow.interrupted"
    WORKFLOW_RESUMED = "workflow.resumed"


def db_enum(enum_cls: type[Enum], name: str) -> SQLEnum:
    return SQLEnum(
        enum_cls,
        name=name,
        values_callable=lambda members: [member.value for member in members],
        validate_strings=True,
    )
