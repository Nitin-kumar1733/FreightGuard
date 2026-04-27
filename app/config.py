from pydantic_settings import BaseSettings
from pydantic import field_validator, model_validator
from typing import Literal, Optional
from functools import lru_cache
import warnings


class Settings(BaseSettings):
    """
    Application configuration with validation.
    
    All settings can be overridden via environment variables.
    Sensitive values (API keys, database URLs) should NEVER be committed.
    """
    
    # Database
    DATABASE_URL: str = "postgresql://freightguard:freightguard_dev_pass@postgres:5432/freightguard"

    # Host / public URL configuration
    PUBLIC_PROTOCOL: str = "http"
    PUBLIC_HOST: str = "127.0.0.1"
    API_PORT: int = 8010
    UI_PORT: int = 4000
    
    # LLM Configuration
    LLM_PROVIDER: Literal["ollama", "openai"] = "ollama"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2:3b"
    OLLAMA_TIMEOUT: int = 30
    
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o-mini"
    
    # Environment
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    
    # Confidence Thresholds (must be between 0 and 1)
    AUTO_APPROVE_THRESHOLD: float = 0.85
    AUTO_REJECT_THRESHOLD: float = 0.60
    
    # Validation Tolerances
    WEIGHT_VARIANCE_TOLERANCE_PERCENT: float = 2.0
    RATE_VARIANCE_TOLERANCE_PERCENT: float = 1.0
    HIGH_PRIORITY_AMOUNT_THRESHOLD: float = 50000.00
    
    # API Configuration
    API_TITLE: str = "FreightGuard API"
    API_VERSION: str = "1.0.0"
    CORS_ORIGINS: Optional[str] = None
    
    class Config:
        env_file = ".env"
        case_sensitive = True
    
    @field_validator("AUTO_APPROVE_THRESHOLD", "AUTO_REJECT_THRESHOLD")
    @classmethod
    def validate_threshold(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("Threshold must be between 0.0 and 1.0")
        return v

    @field_validator("API_PORT", "UI_PORT", "OLLAMA_TIMEOUT")
    @classmethod
    def validate_positive_int(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("Port and timeout values must be positive integers")
        return v
    
    @model_validator(mode="after")
    def validate_thresholds_order(self) -> "Settings":
        if self.AUTO_REJECT_THRESHOLD >= self.AUTO_APPROVE_THRESHOLD:
            raise ValueError("AUTO_REJECT_THRESHOLD must be less than AUTO_APPROVE_THRESHOLD")
        return self
    
    @model_validator(mode="after")
    def warn_production_settings(self) -> "Settings":
        if self.is_production:
            if self.LLM_PROVIDER == "ollama":
                warnings.warn(
                    "Using Ollama in production. Ensure Ollama is deployed on a dedicated VM.",
                    UserWarning
                )
            if "localhost" in self.DATABASE_URL:
                warnings.warn(
                    "DATABASE_URL contains 'localhost' in production mode.",
                    UserWarning
                )
            if self.PUBLIC_HOST in {"localhost", "127.0.0.1"}:
                warnings.warn(
                    "PUBLIC_HOST points to localhost in production mode.",
                    UserWarning
                )
        return self
    
    @property
    def cors_origins_list(self) -> list[str]:
        if self.CORS_ORIGINS:
            return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

        generated = [
            f"{self.PUBLIC_PROTOCOL}://{self.PUBLIC_HOST}:{self.UI_PORT}",
            f"{self.PUBLIC_PROTOCOL}://{self.PUBLIC_HOST}:{self.API_PORT}",
            f"{self.PUBLIC_PROTOCOL}://localhost:{self.UI_PORT}",
            f"{self.PUBLIC_PROTOCOL}://localhost:{self.API_PORT}",
            f"{self.PUBLIC_PROTOCOL}://127.0.0.1:{self.UI_PORT}",
            f"{self.PUBLIC_PROTOCOL}://127.0.0.1:{self.API_PORT}",
        ]
        seen: set[str] = set()
        return [origin for origin in generated if not (origin in seen or seen.add(origin))]
    
    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT == "development"
    
    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"
    
    @property
    def database_url_safe(self) -> str:
        """Return database URL with password masked for logging."""
        if "@" in self.DATABASE_URL:
            parts = self.DATABASE_URL.split("@")
            return f"***@{parts[-1]}"
        return self.DATABASE_URL

    @property
    def api_base_url(self) -> str:
        return f"{self.PUBLIC_PROTOCOL}://{self.PUBLIC_HOST}:{self.API_PORT}"

    @property
    def ui_base_url(self) -> str:
        return f"{self.PUBLIC_PROTOCOL}://{self.PUBLIC_HOST}:{self.UI_PORT}"


settings = Settings()


@lru_cache
def get_settings() -> Settings:
    return settings
