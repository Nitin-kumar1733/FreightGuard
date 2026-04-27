from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from pydantic import BaseModel


class CarrierMatchResult(BaseModel):
    matched_carrier_id: Optional[str]
    confidence: float
    reasoning: str
    method: str


class LLMService(ABC):
    @abstractmethod
    async def match_carrier(
        self,
        carrier_name_raw: str,
        known_carriers: list[Dict[str, str]]
    ) -> CarrierMatchResult:
        pass
    
    @abstractmethod
    async def generate_explanation(
        self,
        validation_results: Dict[str, Any],
        decision: str
    ) -> str:
        pass
    
    @abstractmethod
    async def normalize_field(
        self,
        field_name: str,
        field_value: str,
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        pass
