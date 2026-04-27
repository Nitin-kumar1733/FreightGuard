from typing import Optional, List
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.models.freight_bill import FreightBill
from app.models.validation import FreightBillValidation
from app.models.review import ReviewQueue
from app.repositories.base import BaseRepository


class FreightBillRepository(BaseRepository[FreightBill]):
    def __init__(self, db: Session):
        super().__init__(FreightBill, db)
    
    def find_duplicate(
        self,
        carrier_id: Optional[str],
        bill_number: str,
        exclude_bill_id: Optional[UUID | str] = None,
    ) -> Optional[FreightBill]:
        if carrier_id:
            query = self.db.query(FreightBill).filter(
                and_(
                    FreightBill.carrier_id == carrier_id,
                    FreightBill.bill_number == bill_number
                )
            )
        else:
            query = self.db.query(FreightBill).filter(
                FreightBill.bill_number == bill_number
            )

        if exclude_bill_id:
            query = query.filter(FreightBill.id != exclude_bill_id)

        return query.first()
    
    def find_by_shipment_reference(self, shipment_reference: str) -> List[FreightBill]:
        return self.db.query(FreightBill).filter(
            FreightBill.shipment_reference == shipment_reference
        ).all()
    
    def get_validation(self, freight_bill_id: UUID) -> Optional[FreightBillValidation]:
        return self.db.query(FreightBillValidation).filter(
            FreightBillValidation.freight_bill_id == freight_bill_id
        ).first()
    
    def create_validation(self, validation: FreightBillValidation) -> FreightBillValidation:
        self.db.add(validation)
        self.db.commit()
        self.db.refresh(validation)
        return validation
    
    def update_status(self, freight_bill_id: UUID, status: str) -> None:
        freight_bill = self.get(freight_bill_id)
        if freight_bill:
            freight_bill.current_status = status
            self.db.commit()
    
    def get_review_queue(self, status: str = "pending") -> List[tuple[FreightBill, ReviewQueue]]:
        query = self.db.query(FreightBill, ReviewQueue).join(
            ReviewQueue,
            ReviewQueue.freight_bill_id == FreightBill.id
        )
        
        if status == "pending":
            query = query.filter(ReviewQueue.reviewed_at.is_(None))
        elif status == "reviewed":
            query = query.filter(ReviewQueue.reviewed_at.isnot(None))
        
        return query.order_by(ReviewQueue.priority.desc(), ReviewQueue.queued_at.asc()).all()
