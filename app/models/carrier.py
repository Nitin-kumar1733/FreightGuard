from sqlalchemy import Column, String, Date, Text, Index
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin


class Carrier(Base, TimestampMixin):
    __tablename__ = "carriers"
    __table_args__ = (
        Index('idx_carrier_name', 'name'),
        Index('idx_carrier_code', 'carrier_code'),
    )
    
    id = Column(String(50), primary_key=True)
    name = Column(String(255), nullable=False)
    carrier_code = Column(String(10), nullable=False, unique=True)
    gstin = Column(String(20), nullable=True)
    bank_account = Column(String(100), nullable=True)
    status = Column(String(20), nullable=False, default="active")
    onboarded_on = Column(Date, nullable=False)
    notes = Column(Text, nullable=True)
    
    contracts = relationship("CarrierContract", back_populates="carrier", lazy="select")
    shipments = relationship("Shipment", back_populates="carrier", lazy="select")
    freight_bills = relationship("FreightBill", back_populates="carrier", lazy="select")
    
    def __repr__(self):
        return f"<Carrier(id={self.id}, name={self.name}, code={self.carrier_code})>"
