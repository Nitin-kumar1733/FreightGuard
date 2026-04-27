from sqlalchemy import Column, String, Date, Text, ForeignKey, Numeric, Index
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin


class BillOfLading(Base, TimestampMixin):
    __tablename__ = "bills_of_lading"
    __table_args__ = (
        Index('idx_bol_shipment', 'shipment_id'),
        Index('idx_bol_delivery_date', 'delivery_date'),
    )
    
    id = Column(String(50), primary_key=True)
    shipment_id = Column(String(50), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False)
    delivery_date = Column(Date, nullable=False)
    actual_weight_kg = Column(Numeric(10, 2), nullable=False)
    notes = Column(Text, nullable=True)
    
    shipment = relationship("Shipment", back_populates="bols")
    
    def __repr__(self):
        return f"<BillOfLading(id={self.id}, shipment_id={self.shipment_id})>"
