from typing import Optional, List, Dict, Any, Tuple
from decimal import Decimal
from datetime import date
from sqlalchemy.orm import Session
from app.models.contract import CarrierContract, ContractRateCard
from app.models.shipment import Shipment
from app.models.bol import BillOfLading
from app.repositories.contract import ContractRepository
from app.core.logging import get_logger

logger = get_logger(__name__)


class ContractMatch:
    def __init__(
        self,
        contract: CarrierContract,
        rate_card: ContractRateCard,
        confidence: float,
        reason: str
    ):
        self.contract = contract
        self.rate_card = rate_card
        self.confidence = confidence
        self.reason = reason
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "contract_id": self.contract.id,
            "confidence": self.confidence,
            "reason": self.reason,
            "rate_per_kg": float(self.rate_card.rate_per_kg) if self.rate_card.rate_per_kg else None,
            "rate_per_unit": float(self.rate_card.rate_per_unit) if self.rate_card.rate_per_unit else None,
            "unit": self.rate_card.unit,
            "fuel_surcharge_percent": float(self.rate_card.fuel_surcharge_percent),
        }


class ContractMatcher:
    def __init__(self, db: Session):
        self.db = db
        self.contract_repo = ContractRepository(db)
    
    def find_matching_contracts(
        self,
        carrier_id: str,
        lane: str,
        bill_date: date
    ) -> List[ContractMatch]:
        results = self.contract_repo.find_contracts_for_lane(carrier_id, lane, bill_date)
        
        if not results:
            logger.info(f"No contracts found for carrier {carrier_id}, lane {lane}, date {bill_date}")
            return []
        
        matches = []
        for contract, rate_card in results:
            confidence = 1.0
            reason = "Active contract covering lane and date"
            
            if contract.status != "active":
                confidence = 0.3
                reason = f"Contract status: {contract.status}"
            
            if bill_date > contract.expiry_date:
                days_expired = (bill_date - contract.expiry_date).days
                confidence = max(0.3, 1.0 - (days_expired / 90))
                reason = f"Contract expired {days_expired} days ago"
            
            matches.append(ContractMatch(contract, rate_card, confidence, reason))
        
        matches.sort(key=lambda m: (m.confidence, m.contract.effective_date), reverse=True)
        
        return matches
    
    def select_best_contract(
        self,
        matches: List[ContractMatch],
        billed_rate: Optional[Decimal] = None
    ) -> Tuple[Optional[ContractMatch], float]:
        if not matches:
            return None, 0.0
        
        if len(matches) == 1:
            return matches[0], matches[0].confidence
        
        if billed_rate:
            for match in matches:
                rate_card_rate = match.rate_card.rate_per_kg or match.rate_card.alternate_rate_per_kg
                if rate_card_rate and abs(float(rate_card_rate) - float(billed_rate)) < 0.01:
                    return match, 1.0
        
        best_match = matches[0]
        confidence = 0.7 if len(matches) > 1 else best_match.confidence
        
        return best_match, confidence
    
    def calculate_expected_charges(
        self,
        rate_card: ContractRateCard,
        billed_weight_kg: Decimal,
        bill_date: date,
        billing_unit: str = "kg"
    ) -> Dict[str, Decimal]:
        if billing_unit == "FTL" and rate_card.rate_per_unit:
            base_charge = rate_card.rate_per_unit
        elif rate_card.rate_per_kg:
            base_charge = rate_card.rate_per_kg * billed_weight_kg
        elif rate_card.alternate_rate_per_kg:
            base_charge = rate_card.alternate_rate_per_kg * billed_weight_kg
        else:
            base_charge = Decimal(0)
        
        base_charge = max(base_charge, rate_card.min_charge)
        
        fuel_surcharge_percent = rate_card.fuel_surcharge_percent
        if rate_card.revised_on and bill_date >= rate_card.revised_on:
            if rate_card.revised_fuel_surcharge_percent:
                fuel_surcharge_percent = rate_card.revised_fuel_surcharge_percent
        
        fuel_surcharge = base_charge * (fuel_surcharge_percent / Decimal(100))
        
        return {
            "base_charge": base_charge,
            "fuel_surcharge": fuel_surcharge,
            "fuel_surcharge_percent": fuel_surcharge_percent,
        }


class ShipmentMatcher:
    def __init__(self, db: Session):
        self.db = db
    
    def find_shipment(
        self,
        shipment_reference: Optional[str],
        carrier_id: str,
        lane: str,
        bill_date: date
    ) -> Optional[Shipment]:
        if shipment_reference:
            shipment = self.db.query(Shipment).filter(
                Shipment.id == shipment_reference
            ).first()
            
            if shipment:
                if shipment.carrier_id != carrier_id:
                    logger.warning(f"Shipment {shipment_reference} carrier mismatch")
                return shipment
        
        shipments = self.db.query(Shipment).filter(
            Shipment.carrier_id == carrier_id,
            Shipment.lane == lane
        ).order_by(Shipment.shipment_date.desc()).limit(10).all()
        
        for shipment in shipments:
            date_diff = abs((bill_date - shipment.shipment_date).days)
            if date_diff <= 30:
                return shipment
        
        return None
    
    def get_bol_for_shipment(self, shipment_id: str) -> List[BillOfLading]:
        return self.db.query(BillOfLading).filter(
            BillOfLading.shipment_id == shipment_id
        ).all()
    
    def calculate_prior_billed_weight(
        self,
        shipment_id: str,
        current_bill_id: Optional[str] = None
    ) -> Decimal:
        from app.models.freight_bill import FreightBill
        
        query = self.db.query(FreightBill).filter(
            FreightBill.shipment_reference == shipment_id
        )
        
        if current_bill_id:
            query = query.filter(FreightBill.id != current_bill_id)
        
        bills = query.all()
        
        total = sum(bill.billed_weight_kg for bill in bills)
        return Decimal(total)
