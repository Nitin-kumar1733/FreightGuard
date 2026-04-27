from app.services.llm_service import LLMService
from app.services.ollama_provider import OllamaProvider
from app.services.openai_provider import OpenAIProvider
from app.config import settings


def get_llm_service() -> LLMService:
    if settings.LLM_PROVIDER == "ollama":
        return OllamaProvider()
    elif settings.LLM_PROVIDER == "openai":
        return OpenAIProvider()
    else:
        raise ValueError(f"Unknown LLM provider: {settings.LLM_PROVIDER}")
