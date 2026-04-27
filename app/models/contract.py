from sqlalchemy import Column, String, Date, Text, ForeignKey, Numeric, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin
from app.models.enums import ContractStatus, db_enum
import uuid


class CarrierContract(Base, TimestampMixin):
    __tablename__ = "carrier_contracts"
    __table_args__ = (
        Index('idx_contract_carrier_dates', 'carrier_id', 'effective_date', 'expiry_date'),
        Index('idx_contract_status', 'status'),
    )
    
    id = Column(String(50), primary_key=True)
    carrier_id = Column(String(50), ForeignKey("carriers.id", ondelete="CASCADE"), nullable=False)
    effective_date = Column(Date, nullable=False)
    expiry_date = Column(Date, nullable=False)
    status = Column(db_enum(ContractStatus, "contractstatus"), nullable=False, default=ContractStatus.ACTIVE)
    notes = Column(Text, nullable=True)
    
    carrier = relationship("Carrier", back_populates="contracts")
    rate_cards = relationship("ContractRateCard", back_populates="contract", cascade="all, delete-orphan", lazy="select")
    shipments = relationship("Shipment", back_populates="contract", lazy="select")
    
    def __repr__(self):
        return f"<CarrierContract(id={self.id}, carrier_id={self.carrier_id}, status={self.status.value})>"


class ContractRateCard(Base, TimestampMixin):
    __tablename__ = "contract_rate_cards"
    __table_args__ = (
        Index('idx_rate_card_contract_lane', 'contract_id', 'lane'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id = Column(String(50), ForeignKey("carrier_contracts.id", ondelete="CASCADE"), nullable=False)
    lane = Column(String(50), nullable=False)
    description = Column(Text, nullable=True)
    rate_per_kg = Column(Numeric(10, 2), nullable=True)
    rate_per_unit = Column(Numeric(10, 2), nullable=True)
    unit = Column(String(10), nullable=True)
    unit_capacity_kg = Column(Numeric(10, 2), nullable=True)
    alternate_rate_per_kg = Column(Numeric(10, 2), nullable=True)
    min_charge = Column(Numeric(10, 2), nullable=False)
    fuel_surcharge_percent = Column(Numeric(5, 2), nullable=False)
    revised_on = Column(Date, nullable=True)
    revised_fuel_surcharge_percent = Column(Numeric(5, 2), nullable=True)
    
    contract = relationship("CarrierContract", back_populates="rate_cards")
    
    def __repr__(self):
        return f"<ContractRateCard(id={self.id}, contract_id={self.contract_id}, lane={self.lane})>"
