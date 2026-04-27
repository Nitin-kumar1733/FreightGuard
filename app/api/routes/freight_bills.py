from fastapi import APIRouter, Depends, HTTPException, status, Header, UploadFile, File, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Any, List, Optional
from uuid import UUID
import csv
import hashlib
import io
import json

from app.api.deps import get_database
from app.api.schemas import (
    FreightBillSubmit,
    FreightBillImportRequest,
    FreightBillImportResponse,
    FreightBillImportResult,
    FreightBillResponse,
    FreightBillDetail,
    FreightBillListItem,
    ReviewQueueItem,
    HumanReviewSubmit,
    HumanReviewResponse,
    ValidationResponse,
    ReviewDecision,
)
from app.models.freight_bill import FreightBill
from app.models.validation import FreightBillValidation
from app.models.workflow_state import WorkflowState
from app.models.review import ReviewQueue, HumanReviewDecision
from app.models.enums import FreightBillStatus, ReviewAction
from app.repositories.freight_bill import FreightBillRepository
from app.repositories.audit import AuditRepository
from app.services.processing_service import ProcessingService
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["Freight Bills"])


def generate_idempotency_key(bill_data: FreightBillSubmit) -> str:
    key_parts = f"{bill_data.carrier_name}:{bill_data.bill_number}:{bill_data.bill_date}"
    return hashlib.sha256(key_parts.encode()).hexdigest()[:32]


def _extract_error_message(detail: Any) -> str:
    if isinstance(detail, dict):
        return str(detail.get("message") or detail.get("error") or detail)
    return str(detail)


def _normalize_upload_payload(payload: Any) -> List[dict]:
    if isinstance(payload, dict):
        if isinstance(payload.get("bills"), list):
            return payload["bills"]
        return [payload]
    if isinstance(payload, list):
        return payload
    raise ValueError("Uploaded payload must be a freight bill object, a list of objects, or an object with a 'bills' array.")


def _parse_bills_from_file(filename: str, raw_content: bytes) -> List[FreightBillSubmit]:
    lower_name = filename.lower()

    if lower_name.endswith(".json"):
        payload = json.loads(raw_content.decode("utf-8"))
        return [FreightBillSubmit.model_validate(item) for item in _normalize_upload_payload(payload)]

    if lower_name.endswith(".csv"):
        text = raw_content.decode("utf-8-sig")
        rows = csv.DictReader(io.StringIO(text))
        normalized_rows = []
        for row in rows:
            normalized_rows.append({
                key: (value.strip() if isinstance(value, str) else value)
                for key, value in row.items()
                if key
            })
        return [FreightBillSubmit.model_validate(row) for row in normalized_rows]

    raise ValueError("Unsupported file type. Upload a .json or .csv file.")


def _submit_and_process_bill(
    bill_data: FreightBillSubmit,
    db: Session,
    x_idempotency_key: Optional[str] = None,
) -> FreightBill:
    logger.info(f"Submitting freight bill: {bill_data.bill_number}")

    _ = x_idempotency_key or bill_data.idempotency_key or generate_idempotency_key(bill_data)

    freight_bill_repo = FreightBillRepository(db)
    existing = freight_bill_repo.find_duplicate(bill_data.carrier_id, bill_data.bill_number)
    if existing:
        logger.warning(f"Duplicate bill submission detected: {bill_data.bill_number}")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": "Duplicate freight bill",
                "message": f"Bill {bill_data.bill_number} already exists",
                "existing_id": str(existing.id),
                "existing_status": existing.current_status,
            }
        )

    freight_bill = FreightBill(
        carrier_id=bill_data.carrier_id,
        carrier_name_raw=bill_data.carrier_name,
        bill_number=bill_data.bill_number,
        bill_date=bill_data.bill_date,
        shipment_reference=bill_data.shipment_reference,
        lane=bill_data.lane,
        billed_weight_kg=bill_data.billed_weight_kg,
        rate_per_kg=bill_data.rate_per_kg,
        billing_unit=bill_data.billing_unit,
        base_charge=bill_data.base_charge,
        fuel_surcharge=bill_data.fuel_surcharge,
        gst_amount=bill_data.gst_amount,
        total_amount=bill_data.total_amount,
        current_status=FreightBillStatus.INGESTED,
        raw_payload=bill_data.model_dump(mode="json"),
    )

    try:
        db.add(freight_bill)
        db.flush()
    except IntegrityError as e:
        db.rollback()
        logger.error(f"Database integrity error: {e}")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": "Duplicate entry", "message": str(e)}
        ) from e

    audit_repo = AuditRepository(db)
    audit_repo.log_event(
        event_type="freight_bill.submitted",
        actor="api",
        freight_bill_id=freight_bill.id,
        event_data={"bill_number": bill_data.bill_number}
    )

    try:
        db.refresh(freight_bill)
        ProcessingService(db).process_freight_bill(freight_bill)
        db.refresh(freight_bill)
        logger.info(f"Freight bill {freight_bill.id} processed: {freight_bill.current_status}")
        return freight_bill
    except Exception as e:
        logger.error(f"Workflow execution failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Workflow execution failed: {str(e)}"
        ) from e


def _import_bills(
    bills: List[FreightBillSubmit],
    db: Session,
) -> FreightBillImportResponse:
    results: List[FreightBillImportResult] = []

    for bill in bills:
        try:
            freight_bill = _submit_and_process_bill(bill, db)
            results.append(
                FreightBillImportResult(
                    bill_number=bill.bill_number,
                    success=True,
                    freight_bill_id=freight_bill.id,
                    status=freight_bill.current_status,
                )
            )
        except HTTPException as exc:
            db.rollback()
            results.append(
                FreightBillImportResult(
                    bill_number=bill.bill_number,
                    success=False,
                    error=_extract_error_message(exc.detail),
                )
            )
        except Exception as exc:
            db.rollback()
            logger.error(f"Unexpected bill import failure for {bill.bill_number}: {exc}", exc_info=True)
            results.append(
                FreightBillImportResult(
                    bill_number=bill.bill_number,
                    success=False,
                    error=str(exc),
                )
            )

    submitted_count = sum(1 for result in results if result.success)
    failed_count = len(results) - submitted_count
    return FreightBillImportResponse(
        submitted_count=submitted_count,
        failed_count=failed_count,
        results=results,
    )


@router.post("/freight-bills", response_model=FreightBillResponse, status_code=status.HTTP_201_CREATED)
async def submit_freight_bill(
    bill_data: FreightBillSubmit,
    db: Session = Depends(get_database),
    x_idempotency_key: Optional[str] = Header(None, alias="X-Idempotency-Key"),
):
    freight_bill = _submit_and_process_bill(bill_data, db, x_idempotency_key)
    return FreightBillResponse.model_validate(freight_bill)


@router.get("/freight-bills", response_model=List[FreightBillListItem])
def list_freight_bills(
    status: Optional[str] = Query(None, description="Optional bill status filter"),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_database),
):
    query = db.query(FreightBill)
    if status:
        normalized_status = status.strip().lower()
        query = query.filter(FreightBill.current_status == normalized_status)

    bills = query.order_by(FreightBill.submitted_at.desc()).limit(limit).all()
    items: List[FreightBillListItem] = []

    for bill in bills:
        validation = db.query(FreightBillValidation).filter(
            FreightBillValidation.freight_bill_id == bill.id
        ).first()
        workflow_state = db.query(WorkflowState).filter(
            WorkflowState.freight_bill_id == bill.id
        ).first()
        review_queue = db.query(ReviewQueue).filter(
            ReviewQueue.freight_bill_id == bill.id
        ).first()

        state_data = workflow_state.state_data if workflow_state else {}
        status_reason = None
        if isinstance(state_data, dict):
            status_reason = state_data.get("decision_reason") or state_data.get("review_reason")
        if not status_reason and review_queue:
            status_reason = review_queue.review_reason

        items.append(FreightBillListItem(
            id=bill.id,
            bill_number=bill.bill_number,
            carrier_name=bill.carrier_name_raw,
            lane=bill.lane,
            bill_date=bill.bill_date,
            total_amount=bill.total_amount,
            current_status=str(bill.current_status),
            overall_confidence_score=validation.overall_confidence_score if validation else None,
            status_reason=status_reason,
            submitted_at=bill.submitted_at,
        ))

    return items


@router.post("/freight-bills/import", response_model=FreightBillImportResponse, status_code=status.HTTP_201_CREATED)
def import_freight_bills(
    payload: FreightBillImportRequest,
    db: Session = Depends(get_database),
):
    if not payload.bills:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one bill is required")
    return _import_bills(payload.bills, db)


@router.post("/freight-bills/upload", response_model=FreightBillImportResponse, status_code=status.HTTP_201_CREATED)
async def upload_freight_bills(
    file: UploadFile = File(...),
    db: Session = Depends(get_database),
):
    try:
        raw_content = await file.read()
        bills = _parse_bills_from_file(file.filename or "upload", raw_content)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid JSON file: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unable to parse file: {exc}") from exc

    if not bills:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No bills found in uploaded file")

    return _import_bills(bills, db)


@router.get("/freight-bills/{freight_bill_id}", response_model=FreightBillDetail)
def get_freight_bill(
    freight_bill_id: UUID,
    db: Session = Depends(get_database)
):
    freight_bill = db.query(FreightBill).filter(FreightBill.id == freight_bill_id).first()
    if not freight_bill:
        raise HTTPException(status_code=404, detail="Freight bill not found")

    validation = db.query(FreightBillValidation).filter(
        FreightBillValidation.freight_bill_id == freight_bill_id
    ).first()

    workflow_state = db.query(WorkflowState).filter(
        WorkflowState.freight_bill_id == freight_bill_id
    ).first()

    review_queue = db.query(ReviewQueue).filter(
        ReviewQueue.freight_bill_id == freight_bill_id
    ).first()

    latest_review = db.query(HumanReviewDecision).filter(
        HumanReviewDecision.freight_bill_id == freight_bill_id
    ).order_by(HumanReviewDecision.reviewed_at.desc()).first()

    audit_repo = AuditRepository(db)
    audit_trail = audit_repo.get_freight_bill_history(freight_bill_id)

    state_data = workflow_state.state_data if workflow_state else None
    status_reason = None
    if isinstance(state_data, dict):
        status_reason = state_data.get("decision_reason") or state_data.get("review_reason")
    if not status_reason and review_queue:
        status_reason = review_queue.review_reason

    review_status = None
    if review_queue or latest_review:
        review_status = {
            "priority": review_queue.priority.value if review_queue and review_queue.priority else None,
            "review_reason": review_queue.review_reason if review_queue else None,
            "review_context": review_queue.review_context if review_queue else None,
            "queued_at": review_queue.queued_at.isoformat() if review_queue and review_queue.queued_at else None,
            "reviewed_at": review_queue.reviewed_at.isoformat() if review_queue and review_queue.reviewed_at else None,
            "review_notes": review_queue.review_notes if review_queue else None,
            "last_decision": latest_review.decision.value if latest_review and latest_review.decision else None,
            "last_override_reason": latest_review.override_reason if latest_review else None,
            "last_reviewer_name": latest_review.reviewer_name if latest_review else None,
            "last_review_notes": latest_review.notes if latest_review else None,
            "last_modifications": latest_review.modifications if latest_review else None,
        }

    return FreightBillDetail(
        freight_bill=FreightBillResponse.model_validate(freight_bill),
        validation=ValidationResponse.model_validate(validation) if validation else None,
        workflow_state=state_data,
        audit_trail=[
            {
                "event_type": log.event_type,
                "actor": log.actor,
                "timestamp": log.timestamp.isoformat(),
                "data": log.event_data
            }
            for log in audit_trail
        ],
        review_status=review_status,
        status_reason=status_reason,
    )


@router.get("/review-queue", response_model=List[ReviewQueueItem])
def get_review_queue(
    status: str = "pending",
    priority: Optional[str] = None,
    db: Session = Depends(get_database)
):
    query = db.query(FreightBill, ReviewQueue, FreightBillValidation).join(
        ReviewQueue,
        ReviewQueue.freight_bill_id == FreightBill.id
    ).outerjoin(
        FreightBillValidation,
        FreightBillValidation.freight_bill_id == FreightBill.id
    )

    if status == "pending":
        query = query.filter(ReviewQueue.reviewed_at.is_(None))
    elif status == "reviewed":
        query = query.filter(ReviewQueue.reviewed_at.isnot(None))

    if priority:
        query = query.filter(ReviewQueue.priority == priority)

    results = query.order_by(
        ReviewQueue.priority.desc(),
        ReviewQueue.queued_at.asc()
    ).all()

    items = []
    for freight_bill, review, validation in results:
        items.append(ReviewQueueItem(
            id=review.id,
            freight_bill_id=freight_bill.id,
            bill_number=freight_bill.bill_number,
            carrier_name=freight_bill.carrier_name_raw,
            lane=freight_bill.lane,
            total_amount=freight_bill.total_amount,
            priority=review.priority,
            review_reason=review.review_reason,
            review_context=review.review_context,
            queued_at=review.queued_at,
            assigned_to=review.assigned_to,
            confidence_score=validation.overall_confidence_score if validation else None
        ))

    return items


@router.post("/review/{freight_bill_id}", response_model=HumanReviewResponse)
def submit_review(
    freight_bill_id: UUID,
    review_data: HumanReviewSubmit,
    db: Session = Depends(get_database)
):
    freight_bill = db.query(FreightBill).filter(FreightBill.id == freight_bill_id).first()
    if not freight_bill:
        raise HTTPException(status_code=404, detail="Freight bill not found")

    review_queue = db.query(ReviewQueue).filter(
        ReviewQueue.freight_bill_id == freight_bill_id
    ).first()

    if not review_queue:
        raise HTTPException(status_code=404, detail="Freight bill not in review queue")

    if review_data.decision == ReviewDecision.REJECT:
        normalized_decision = ReviewAction.DISPUTE
    else:
        normalized_decision = ReviewAction(review_data.decision.value)

    decision = HumanReviewDecision(
        freight_bill_id=freight_bill_id,
        reviewer_id=review_data.reviewer_id,
        reviewer_name=review_data.reviewer_name,
        decision=normalized_decision,
        override_reason=review_data.override_reason,
        adjusted_amount=review_data.adjusted_amount,
        modifications=review_data.modifications,
        notes=review_data.notes,
    )
    db.add(decision)
    db.flush()

    processing_service = ProcessingService(db)
    processing_service.resume_workflow(
        freight_bill_id=freight_bill_id,
        human_decision=normalized_decision.value,
        reviewer_id=review_data.reviewer_id,
        reviewer_name=review_data.reviewer_name,
        notes=review_data.notes,
        modifications=review_data.modifications,
    )

    return HumanReviewResponse(
        freight_bill_id=freight_bill_id,
        decision=normalized_decision.value,
        reviewer_id=review_data.reviewer_id,
        reviewed_at=decision.reviewed_at,
        notes=review_data.notes,
    )
