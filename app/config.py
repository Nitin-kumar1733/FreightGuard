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
    CORS_ORIGINS: str = "http://localhost:4000,http://127.0.0.1:4000,http://localhost:8010,http://127.0.0.1:8010"
    
    class Config:
        env_file = ".env"
        case_sensitive = True
    
    @field_validator("AUTO_APPROVE_THRESHOLD", "AUTO_REJECT_THRESHOLD")
    @classmethod
    def validate_threshold(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("Threshold must be between 0.0 and 1.0")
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
        return self
    
    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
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


settings = Settings()


@lru_cache
def get_settings() -> Settings:
    return settings
