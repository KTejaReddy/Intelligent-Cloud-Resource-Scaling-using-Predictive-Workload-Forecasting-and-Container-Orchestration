"""Application configuration via environment variables (pydantic-settings)."""
import base64
import hashlib
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "CloudPilot Intelligence Platform"
    VERSION: str = "1.0.0"
    SECRET_KEY: str = "change-me-in-production-9f8a7b6c5d4e3f2a1b0c"
    ENCRYPTION_KEY: str = "change-me-encryption-key-32-bytes"
    DATABASE_URL: str = "sqlite:///./cloudpilot.db"
    TOKEN_EXPIRE_MINUTES: int = 480
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    SIMULATION_ENABLED: bool = True
    REQUEST_LIMIT_PER_MINUTE: int = 300

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def fernet_key(self) -> bytes:
        """Derive a stable 32-byte urlsafe key for Fernet encryption."""
        return base64.urlsafe_b64encode(hashlib.sha256(self.ENCRYPTION_KEY.encode()).digest())

    class Config:
        env_file = ".env"
        env_prefix = "CLOUDPILOT_"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
