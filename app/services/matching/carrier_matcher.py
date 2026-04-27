"""
Carrier matching service.

Matches freight bill carrier information to known carriers using:
1. Exact ID match
2. Exact name match
3. Normalized name match (with LLM assistance if needed)
"""

from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from decimal import Decimal
from sqlalchemy.orm import Session
from difflib import SequenceMatcher

from app.models.carrier import Carrier
from app.models.enums import CarrierMatchMethod
from app.core.constants import ComponentScores, MatchingConfig
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class CarrierMatchResult:
    """Result of carrier matching operation."""
    
    matched_carrier_id: Optional[str]
    matched_carrier: Optional[Carrier]
    confidence: Decimal
    method: CarrierMatchMethod
    evidence: Dict[str, Any]
    alternatives: List[Dict[str, Any]]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            "matched_carrier_id": self.matched_carrier_id,
            "confidence": float(self.confidence),
            "method": self.method.value,
            "evidence": self.evidence,
            "alternatives": self.alternatives,
        }


class CarrierMatcher:
    """Matches freight bill carriers to known carriers."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def match(
        self,
        carrier_id: Optional[str],
        carrier_name_raw: str,
        use_llm: bool = True
    ) -> CarrierMatchResult:
        """
        Match carrier using multiple strategies.
        
        Args:
            carrier_id: Carrier ID if provided
            carrier_name_raw: Raw carrier name from bill
            use_llm: Whether to use LLM for fuzzy matching
        
        Returns:
            CarrierMatchResult with match details
        """
        logger.info(f"Matching carrier: id={carrier_id}, name={carrier_name_raw}")
        
        # Strategy 1: Exact ID match
        if carrier_id:
            result = self._match_by_id(carrier_id)
            if result:
                return result
        
        # Strategy 2: Exact name match
        result = self._match_by_exact_name(carrier_name_raw)
        if result:
            return result
        
        # Strategy 3: Fuzzy name match
        result = self._match_by_fuzzy_name(carrier_name_raw)
        if result and result.confidence >= Decimal("0.80"):
            return result
        
        # Strategy 4: LLM-assisted normalization (if enabled)
        if use_llm:
            result = self._match_with_llm(carrier_name_raw)
            if result:
                return result
        
        # No match found
        return self._no_match_result(carrier_name_raw)
    
    def _match_by_id(self, carrier_id: str) -> Optional[CarrierMatchResult]:
        """Match by exact carrier ID."""
        carrier = self.db.query(Carrier).filter(
            Carrier.id == carrier_id,
            Carrier.status == "active"
        ).first()
        
        if not carrier:
            logger.warning(f"Carrier ID {carrier_id} not found or inactive")
            return None
        
        logger.info(f"Exact ID match: {carrier.id} - {carrier.name}")
        
        return CarrierMatchResult(
            matched_carrier_id=carrier.id,
            matched_carrier=carrier,
            confidence=ComponentScores.CARRIER_EXACT_ID,
            method=CarrierMatchMethod.EXACT,
            evidence={
                "match_type": "exact_id",
                "carrier_id": carrier.id,
                "carrier_name": carrier.name,
                "carrier_code": carrier.carrier_code,
            },
            alternatives=[]
        )
    
    def _match_by_exact_name(self, carrier_name_raw: str) -> Optional[CarrierMatchResult]:
        """Match by exact carrier name (case-insensitive)."""
        carrier = self.db.query(Carrier).filter(
            Carrier.name.ilike(carrier_name_raw),
            Carrier.status == "active"
        ).first()
        
        if not carrier:
            return None
        
        logger.info(f"Exact name match: {carrier.id} - {carrier.name}")
        
        return CarrierMatchResult(
            matched_carrier_id=carrier.id,
            matched_carrier=carrier,
            confidence=ComponentScores.CARRIER_EXACT_NAME,
            method=CarrierMatchMethod.EXACT,
            evidence={
                "match_type": "exact_name",
                "carrier_id": carrier.id,
                "carrier_name": carrier.name,
                "raw_name": carrier_name_raw,
            },
            alternatives=[]
        )
    
    def _match_by_fuzzy_name(self, carrier_name_raw: str) -> Optional[CarrierMatchResult]:
        """Match by fuzzy name similarity."""
        carriers = self.db.query(Carrier).filter(
            Carrier.status == "active"
        ).all()
        
        if not carriers:
            return None
        
        # Calculate similarity scores
        matches = []
        for carrier in carriers:
            similarity = self._calculate_similarity(
                carrier_name_raw.lower(),
                carrier.name.lower()
            )
            
            if similarity >= MatchingConfig.CARRIER_NAME_SIMILARITY_THRESHOLD:
                matches.append({
                    "carrier": carrier,
                    "similarity": similarity,
                    "carrier_id": carrier.id,
                    "carrier_name": carrier.name,
                })
        
        if not matches:
            return None
        
        # Sort by similarity (highest first)
        matches.sort(key=lambda x: x["similarity"], reverse=True)
        best_match = matches[0]
        
        # Determine confidence based on similarity
        similarity = best_match["similarity"]
        if similarity >= 0.95:
            confidence = ComponentScores.CARRIER_FUZZY_HIGH
        elif similarity >= 0.85:
            confidence = ComponentScores.CARRIER_FUZZY_MEDIUM
        else:
            confidence = ComponentScores.CARRIER_FUZZY_LOW
        
        logger.info(f"Fuzzy match: {best_match['carrier_id']} - {best_match['carrier_name']} (similarity: {similarity:.2f})")
        
        return CarrierMatchResult(
            matched_carrier_id=best_match["carrier_id"],
            matched_carrier=best_match["carrier"],
            confidence=confidence,
            method=CarrierMatchMethod.FUZZY_LLM,  # Will be updated if LLM used
            evidence={
                "match_type": "fuzzy_name",
                "carrier_id": best_match["carrier_id"],
                "carrier_name": best_match["carrier_name"],
                "raw_name": carrier_name_raw,
                "similarity_score": similarity,
            },
            alternatives=[
                {
                    "carrier_id": m["carrier_id"],
                    "carrier_name": m["carrier_name"],
                    "similarity": m["similarity"],
                }
                for m in matches[1:3]  # Top 2 alternatives
            ]
        )
    
    def _match_with_llm(self, carrier_name_raw: str) -> Optional[CarrierMatchResult]:
        """
        Match using LLM for normalization.
        
        Uses the LLM service to normalize carrier names with fuzzy matching.
        Note: This is a sync wrapper - for async contexts, use the LLM service directly.
        """
        try:
            import asyncio
            from app.services.llm_factory import get_llm_service
            
            # Get all active carriers for LLM context
            carriers = self.db.query(Carrier).filter(
                Carrier.status == "active"
            ).all()
            
            if not carriers:
                return None
            
            known_carriers = [
                {"id": c.id, "name": c.name, "code": c.carrier_code}
                for c in carriers
            ]
            
            llm_service = get_llm_service()
            
            # Run async LLM call in sync context
            loop = asyncio.new_event_loop()
            try:
                result = loop.run_until_complete(
                    llm_service.match_carrier(carrier_name_raw, known_carriers)
                )
            finally:
                loop.close()
            
            if result.matched_carrier_id:
                # Find the matched carrier
                matched_carrier = next(
                    (c for c in carriers if c.id == result.matched_carrier_id),
                    None
                )
                
                logger.info(f"LLM match: {result.matched_carrier_id} (confidence: {result.confidence})")
                
                return CarrierMatchResult(
                    matched_carrier_id=result.matched_carrier_id,
                    matched_carrier=matched_carrier,
                    confidence=Decimal(str(result.confidence)),
                    method=CarrierMatchMethod.FUZZY_LLM,
                    evidence={
                        "match_type": "llm_fuzzy",
                        "carrier_id": result.matched_carrier_id,
                        "raw_name": carrier_name_raw,
                        "llm_reasoning": result.reasoning,
                        "llm_confidence": result.confidence,
                    },
                    alternatives=[]
                )
            
            return None
            
        except Exception as e:
            logger.warning(f"LLM carrier matching failed: {e}")
            return None
    
    def _no_match_result(self, carrier_name_raw: str) -> CarrierMatchResult:
        """Return result for no match found."""
        logger.warning(f"No carrier match found for: {carrier_name_raw}")
        
        return CarrierMatchResult(
            matched_carrier_id=None,
            matched_carrier=None,
            confidence=ComponentScores.CARRIER_UNKNOWN,
            method=CarrierMatchMethod.UNKNOWN,
            evidence={
                "match_type": "no_match",
                "raw_name": carrier_name_raw,
                "reason": "No carrier found matching the provided name",
            },
            alternatives=[]
        )
    
    @staticmethod
    def _calculate_similarity(str1: str, str2: str) -> float:
        """Calculate similarity ratio between two strings."""
        return SequenceMatcher(None, str1, str2).ratio()
