from sqlalchemy import Column, String, Date, Text, ForeignKey, Numeric, Index
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin
from app.models.enums import ShipmentStatus, db_enum


class Shipment(Base, TimestampMixin):
    __tablename__ = "shipments"
    __table_args__ = (
        Index('idx_shipment_carrier_lane', 'carrier_id', 'lane'),
        Index('idx_shipment_date', 'shipment_date'),
    )
    
    id = Column(String(50), primary_key=True)
    carrier_id = Column(String(50), ForeignKey("carriers.id", ondelete="CASCADE"), nullable=False)
    contract_id = Column(String(50), ForeignKey("carrier_contracts.id", ondelete="SET NULL"), nullable=True)
    lane = Column(String(50), nullable=False)
    shipment_date = Column(Date, nullable=False)
    status = Column(db_enum(ShipmentStatus, "shipmentstatus"), nullable=False, default=ShipmentStatus.PLANNED)
    total_weight_kg = Column(Numeric(10, 2), nullable=False)
    notes = Column(Text, nullable=True)
    
    carrier = relationship("Carrier", back_populates="shipments")
    contract = relationship("CarrierContract", back_populates="shipments")
    bols = relationship("BillOfLading", back_populates="shipment", cascade="all, delete-orphan", lazy="select")
    freight_bills = relationship("FreightBill", back_populates="shipment", lazy="select")
    
    def __repr__(self):
        return f"<Shipment(id={self.id}, lane={self.lane}, status={self.status.value})>"
