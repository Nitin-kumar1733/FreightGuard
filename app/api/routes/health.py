"""
Health check endpoint.

Provides system health status and dependency checks.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import Dict, Any
import httpx
from datetime import datetime

from app.api.deps import get_database
from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["Health"])


@router.get("/health", status_code=status.HTTP_200_OK)
async def health_check(db: Session = Depends(get_database)) -> Dict[str, Any]:
    """
    Comprehensive health check.
    
    Checks:
    - API server status
    - Database connectivity
    - Ollama/LLM service (if configured)
    
    Returns:
        Health status with component details
    """
    settings = get_settings()
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "environment": settings.ENVIRONMENT,
        "version": "1.0.0",
        "components": {}
    }
    
    # Check database
    try:
        db.execute(text("SELECT 1"))
        health_status["components"]["database"] = {
            "status": "healthy",
            "type": "postgresql",
        }
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        health_status["components"]["database"] = {
            "status": "unhealthy",
            "error": str(e),
        }
        health_status["status"] = "degraded"
    
    # Check LLM service (if Ollama)
    if settings.LLM_PROVIDER == "ollama":
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
                if response.status_code == 200:
                    health_status["components"]["llm"] = {
                        "status": "healthy",
                        "provider": "ollama",
                        "url": settings.OLLAMA_BASE_URL,
                    }
                else:
                    health_status["components"]["llm"] = {
                        "status": "unhealthy",
                        "provider": "ollama",
                        "error": f"HTTP {response.status_code}",
                    }
                    health_status["status"] = "degraded"
        except Exception as e:
            logger.warning(f"Ollama health check failed: {e}")
            health_status["components"]["llm"] = {
                "status": "unhealthy",
                "provider": "ollama",
                "error": str(e),
            }
            # LLM is optional, so don't mark overall as degraded
    elif settings.LLM_PROVIDER == "openai":
        health_status["components"]["llm"] = {
            "status": "configured",
            "provider": "openai",
            "note": "External service - not health checked",
        }
    
    return health_status


@router.get("/health/ready", status_code=status.HTTP_200_OK)
async def readiness_check(db: Session = Depends(get_database)) -> Dict[str, str]:
    """
    Kubernetes-style readiness probe.
    
    Returns 200 if service is ready to accept traffic.
    """
    try:
        # Check database connectivity
        db.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        return {"status": "not_ready", "error": str(e)}


@router.get("/health/live", status_code=status.HTTP_200_OK)
async def liveness_check() -> Dict[str, str]:
    """
    Kubernetes-style liveness probe.
    
    Returns 200 if service is alive (doesn't check dependencies).
    """
    return {"status": "alive"}
