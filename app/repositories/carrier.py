from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.models.carrier import Carrier
from app.repositories.base import BaseRepository


class CarrierRepository(BaseRepository[Carrier]):
    def __init__(self, db: Session):
        super().__init__(Carrier, db)
    
    def find_by_name_fuzzy(self, name: str) -> List[Carrier]:
        search_term = f"%{name}%"
        return self.db.query(Carrier).filter(
            or_(
                Carrier.name.ilike(search_term),
                Carrier.carrier_code.ilike(search_term)
            )
        ).all()
    
    def find_by_code(self, code: str) -> Optional[Carrier]:
        return self.db.query(Carrier).filter(Carrier.carrier_code == code).first()
    
    def get_active_carriers(self) -> List[Carrier]:
        return self.db.query(Carrier).filter(Carrier.status == "active").all()
