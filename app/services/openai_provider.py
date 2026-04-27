import httpx
import json
from typing import Optional, Dict, Any
from app.services.llm_service import LLMService, CarrierMatchResult
from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class OpenAIProvider(LLMService):
    def __init__(self):
        self.base_url = settings.OPENAI_BASE_URL
        self.model = settings.OPENAI_MODEL
        self.api_key = settings.OPENAI_API_KEY
    
    async def _call_openai(self, messages: list[Dict[str, str]]) -> str:
        url = f"{self.base_url}/chat/completions"
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.1,
            "max_tokens": 500
        }
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                result = response.json()
                return result["choices"][0]["message"]["content"].strip()
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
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
        
        messages = [
            {
                "role": "system",
                "content": "You are a logistics data matching expert. Match carrier names considering variations, abbreviations, and typos. Return only valid JSON."
            },
            {
                "role": "user",
                "content": f"""Match this carrier name to a known carrier:

Carrier name: "{carrier_name_raw}"

Known carriers:
{carriers_list}

Return JSON with: matched_id (or null), confidence (0.0-1.0), reasoning"""
            }
        ]
        
        try:
            response = await self._call_openai(messages)
            result = json.loads(response)
            
            matched_id = result.get("matched_id")
            confidence = float(result.get("confidence", 0.0))
            reasoning = result.get("reasoning", "LLM match")
            
            if matched_id and matched_id not in [c["id"] for c in known_carriers]:
                matched_id = None
                confidence = 0.0
            
            return CarrierMatchResult(
                matched_carrier_id=matched_id,
                confidence=confidence,
                reasoning=reasoning,
                method="fuzzy_llm"
            )
        
        except Exception as e:
            logger.error(f"OpenAI carrier matching failed: {e}")
            return CarrierMatchResult(
                matched_carrier_id=None,
                confidence=0.0,
                reasoning=f"LLM error: {str(e)}",
                method="error"
            )
    
    async def generate_explanation(
        self,
        validation_results: Dict[str, Any],
        decision: str
    ) -> str:
        messages = [
            {
                "role": "system",
                "content": "Generate brief, professional explanations for freight bill validation decisions."
            },
            {
                "role": "user",
                "content": f"Decision: {decision}\nValidation: {json.dumps(validation_results)}\n\nProvide 2-3 sentence explanation."
            }
        ]
        
        try:
            return await self._call_openai(messages)
        except Exception as e:
            logger.error(f"OpenAI explanation failed: {e}")
            return f"Automated decision: {decision}"
    
    async def normalize_field(
        self,
        field_name: str,
        field_value: str,
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        messages = [
            {
                "role": "user",
                "content": f"Normalize this {field_name}: '{field_value}'. Return only the normalized value."
            }
        ]
        
        try:
            return await self._call_openai(messages)
        except Exception as e:
            logger.error(f"OpenAI normalization failed: {e}")
            return field_value
