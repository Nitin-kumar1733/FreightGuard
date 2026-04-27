import httpx
import json
from typing import Optional, Dict, Any
from app.services.llm_service import LLMService, CarrierMatchResult
from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class OllamaProvider(LLMService):
    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL
        self.timeout = settings.OLLAMA_TIMEOUT
    
    async def _call_ollama(self, prompt: str, system: Optional[str] = None) -> str:
        url = f"{self.base_url}/api/generate"
        
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.1,
                "top_p": 0.9,
            }
        }
        
        if system:
            payload["system"] = system
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
                return result.get("response", "").strip()
        except Exception as e:
            logger.error(f"Ollama API error: {e}")
            raise
    
    async def match_carrier(
        self,
        carrier_name_raw: str,
        known_carriers: list[Dict[str, str]]
    ) -> CarrierMatchResult:
        if not known_carriers:
            return CarrierMatchResult(
                matched_carrier_id=None,
                confidence=0.0,
                reasoning="No known carriers in system",
                method="unknown"
            )
        
        exact_match = next(
            (c for c in known_carriers if c["name"].lower() == carrier_name_raw.lower()),
            None
        )
        if exact_match:
            return CarrierMatchResult(
                matched_carrier_id=exact_match["id"],
                confidence=1.0,
                reasoning=f"Exact match: '{carrier_name_raw}' == '{exact_match['name']}'",
                method="exact"
            )
        
        carriers_list = "\n".join([
            f"- ID: {c['id']}, Name: {c['name']}, Code: {c['code']}"
            for c in known_carriers
        ])
        
        system_prompt = """You are a logistics data matching expert. Your task is to match carrier names from freight bills to known carriers in the system.
Consider common variations, abbreviations, and typos. Return ONLY a JSON object with no additional text."""
        
        prompt = f"""Match the following carrier name to one of the known carriers:

Carrier name from bill: "{carrier_name_raw}"

Known carriers:
{carriers_list}

Return a JSON object with:
- "matched_id": the carrier ID if there's a match, or null if no match
- "confidence": a number between 0.0 and 1.0 indicating match confidence
- "reasoning": brief explanation of why you matched or didn't match

Example response:
{{"matched_id": "CAR001", "confidence": 0.85, "reasoning": "Safexpress Logistics matches SafeX - common abbreviation"}}

Your response (JSON only):"""
        
        try:
            response = await self._call_ollama(prompt, system_prompt)
            
            response = response.strip()
            if response.startswith("```json"):
                response = response[7:]
            if response.startswith("```"):
                response = response[3:]
            if response.endswith("```"):
                response = response[:-3]
            response = response.strip()
            
            result = json.loads(response)
            
            matched_id = result.get("matched_id")
            confidence = float(result.get("confidence", 0.0))
            reasoning = result.get("reasoning", "LLM match")
            
            if matched_id and matched_id not in [c["id"] for c in known_carriers]:
                matched_id = None
                confidence = 0.0
                reasoning = "LLM returned invalid carrier ID"
            
            return CarrierMatchResult(
                matched_carrier_id=matched_id,
                confidence=confidence,
                reasoning=reasoning,
                method="fuzzy_llm"
            )
        
        except Exception as e:
            logger.error(f"LLM carrier matching failed: {e}")
            return CarrierMatchResult(
                matched_carrier_id=None,
                confidence=0.0,
                reasoning=f"LLM matching error: {str(e)}",
                method="error"
            )
    
    async def generate_explanation(
        self,
        validation_results: Dict[str, Any],
        decision: str
    ) -> str:
        prompt = f"""Generate a brief, professional explanation for this freight bill validation decision.

Decision: {decision}
Validation Results: {json.dumps(validation_results, indent=2)}

Provide a 2-3 sentence explanation suitable for an operations team member.
Focus on the key factors that led to this decision."""
        
        try:
            return await self._call_ollama(prompt)
        except Exception as e:
            logger.error(f"LLM explanation generation failed: {e}")
            return f"Automated decision: {decision}"
    
    async def normalize_field(
        self,
        field_name: str,
        field_value: str,
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        prompt = f"""Normalize this field value for database storage:

Field: {field_name}
Value: "{field_value}"

Return ONLY the normalized value, nothing else."""
        
        try:
            return await self._call_ollama(prompt)
        except Exception as e:
            logger.error(f"LLM field normalization failed: {e}")
            return field_value
