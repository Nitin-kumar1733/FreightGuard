from typing import Optional, List
from datetime import date
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.models.contract import CarrierContract, ContractRateCard
from app.repositories.base import BaseRepository


class ContractRepository(BaseRepository[CarrierContract]):
    def __init__(self, db: Session):
        super().__init__(CarrierContract, db)
    
    def find_active_contracts_for_carrier(
        self, 
        carrier_id: str, 
        as_of_date: date
    ) -> List[CarrierContract]:
        return self.db.query(CarrierContract).filter(
            and_(
                CarrierContract.carrier_id == carrier_id,
                CarrierContract.effective_date <= as_of_date,
                CarrierContract.expiry_date >= as_of_date,
                CarrierContract.status == "active"
            )
        ).all()
    
    def find_contracts_for_lane(
        self,
        carrier_id: str,
        lane: str,
        as_of_date: date
    ) -> List[tuple[CarrierContract, ContractRateCard]]:
        results = self.db.query(CarrierContract, ContractRateCard).join(
            ContractRateCard,
            ContractRateCard.contract_id == CarrierContract.id
        ).filter(
            and_(
                CarrierContract.carrier_id == carrier_id,
                ContractRateCard.lane == lane,
                CarrierContract.effective_date <= as_of_date,
                CarrierContract.expiry_date >= as_of_date
            )
        ).all()
        return results
    
    def get_rate_card(self, contract_id: str, lane: str) -> Optional[ContractRateCard]:
        return self.db.query(ContractRateCard).filter(
            and_(
                ContractRateCard.contract_id == contract_id,
                ContractRateCard.lane == lane
            )
        ).first()
    
    def get_all_rate_cards_for_contract(self, contract_id: str) -> List[ContractRateCard]:
        return self.db.query(ContractRateCard).filter(
            ContractRateCard.contract_id == contract_id
        ).all()
