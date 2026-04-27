"""
Metrics and summary endpoints.

Provides operational metrics and statistics.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Dict, Any
from datetime import datetime, timedelta

from app.api.deps import get_database
from app.models.freight_bill import FreightBill
from app.models.review import ReviewQueue, HumanReviewDecision
from app.models.enums import FreightBillStatus, ReviewPriority
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/metrics", tags=["Metrics"])


@router.get("/summary")
async def get_summary(db: Session = Depends(get_database)) -> Dict[str, Any]:
    """
    Get system summary metrics.
    
    Returns:
        Summary statistics including counts by status, decision, and review metrics
    """
    
    # Freight bills by status
    status_counts = db.query(
        FreightBill.current_status,
        func.count(FreightBill.id).label('count')
    ).group_by(FreightBill.current_status).all()
    
    bills_by_status = {
        status.value: count
        for status, count in status_counts
    }
    
    # Total bills
    total_bills = db.query(func.count(FreightBill.id)).scalar() or 0
    
    # Review queue metrics
    pending_reviews = db.query(func.count(ReviewQueue.id)).filter(
        ReviewQueue.reviewed_at.is_(None)
    ).scalar() or 0
    
    completed_reviews = db.query(func.count(ReviewQueue.id)).filter(
        ReviewQueue.reviewed_at.isnot(None)
    ).scalar() or 0
    
    # Review queue by priority
    priority_counts = db.query(
        ReviewQueue.priority,
        func.count(ReviewQueue.id).label('count')
    ).filter(
        ReviewQueue.reviewed_at.is_(None)
    ).group_by(ReviewQueue.priority).all()
    
    reviews_by_priority = {
        priority.value: count
        for priority, count in priority_counts
    }
    
    # Human review decisions
    decision_counts = db.query(
        HumanReviewDecision.decision,
        func.count(HumanReviewDecision.id).label('count')
    ).group_by(HumanReviewDecision.decision).all()
    
    decisions_by_type = {
        decision.value: count
        for decision, count in decision_counts
    }
    
    # Automation rate (auto-approved + auto-disputed / total)
    auto_approved = bills_by_status.get(FreightBillStatus.APPROVED.value, 0)
    auto_disputed = bills_by_status.get(FreightBillStatus.DISPUTED.value, 0)
    automation_rate = (auto_approved + auto_disputed) / total_bills if total_bills > 0 else 0.0
    
    # Average review time (for completed reviews in last 24h)
    yesterday = datetime.utcnow() - timedelta(days=1)
    recent_reviews = db.query(ReviewQueue).filter(
        ReviewQueue.reviewed_at.isnot(None),
        ReviewQueue.reviewed_at >= yesterday
    ).all()
    
    if recent_reviews:
        review_times = [
            (review.reviewed_at - review.queued_at).total_seconds()
            for review in recent_reviews
        ]
        avg_review_time_seconds = sum(review_times) / len(review_times)
    else:
        avg_review_time_seconds = None
    
    return {
        "timestamp": datetime.utcnow().isoformat(),
        "freight_bills": {
            "total": total_bills,
            "by_status": bills_by_status,
        },
        "review_queue": {
            "pending": pending_reviews,
            "completed": completed_reviews,
            "by_priority": reviews_by_priority,
        },
        "human_decisions": {
            "total": sum(decisions_by_type.values()),
            "by_type": decisions_by_type,
        },
        "automation": {
            "rate": round(automation_rate, 4),
            "auto_approved": auto_approved,
            "auto_disputed": auto_disputed,
            "needs_review": bills_by_status.get(FreightBillStatus.AWAITING_REVIEW.value, 0),
        },
        "performance": {
            "avg_review_time_seconds": round(avg_review_time_seconds, 2) if avg_review_time_seconds else None,
            "avg_review_time_minutes": round(avg_review_time_seconds / 60, 2) if avg_review_time_seconds else None,
        }
    }


@router.get("/stats/daily")
async def get_daily_stats(
    days: int = 7,
    db: Session = Depends(get_database)
) -> Dict[str, Any]:
    """
    Get daily statistics for the last N days.
    
    Args:
        days: Number of days to include (default: 7)
    
    Returns:
        Daily breakdown of submissions and decisions
    """
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # Bills submitted per day
    daily_submissions = db.query(
        func.date(FreightBill.submitted_at).label('date'),
        func.count(FreightBill.id).label('count')
    ).filter(
        FreightBill.submitted_at >= start_date
    ).group_by(
        func.date(FreightBill.submitted_at)
    ).order_by(
        func.date(FreightBill.submitted_at)
    ).all()
    
    submissions_by_date = {
        str(date): count
        for date, count in daily_submissions
    }
    
    # Reviews completed per day
    daily_reviews = db.query(
        func.date(ReviewQueue.reviewed_at).label('date'),
        func.count(ReviewQueue.id).label('count')
    ).filter(
        ReviewQueue.reviewed_at >= start_date,
        ReviewQueue.reviewed_at.isnot(None)
    ).group_by(
        func.date(ReviewQueue.reviewed_at)
    ).order_by(
        func.date(ReviewQueue.reviewed_at)
    ).all()
    
    reviews_by_date = {
        str(date): count
        for date, count in daily_reviews
    }
    
    return {
        "period": {
            "start_date": start_date.date().isoformat(),
            "end_date": datetime.utcnow().date().isoformat(),
            "days": days,
        },
        "daily_submissions": submissions_by_date,
        "daily_reviews": reviews_by_date,
    }
