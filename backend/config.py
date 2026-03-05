"""
Configuration management for arcAdE orchestrator.
Production-ready configuration with validation and secrets management.
"""
import os
import re
from pathlib import Path
from typing import Optional, List
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with validation."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # ==========================================================================
    # Environment Configuration
    # ==========================================================================
    environment: str = Field(default="development", pattern="^(development|staging|production)$")
    debug: bool = Field(default=False)

    @field_validator('debug')
    @classmethod
    def force_debug_off_in_production(cls, v, info):
        """Force debug mode off in production environment."""
        if info.data.get('environment') == 'production':
            return False
        return v

    # ==========================================================================
    # Docker Configuration
    # ==========================================================================
    docker_host: str = Field(default="unix:///var/run/docker.sock")
    docker_api_version: str = Field(default="auto")

    # ==========================================================================
    # Container Limits
    # ==========================================================================
    max_containers: int = Field(default=10, ge=1, le=100)
    default_ram: int = Field(default=128, ge=16, le=4096)
    default_cpu_cores: int = Field(default=1, ge=1, le=16)

    # ==========================================================================
    # Storage Configuration
    # ==========================================================================
    storage_path: str = Field(default="/var/lib/arcade/vm_images")

    @field_validator('storage_path')
    @classmethod
    def validate_storage_path(cls, v):
        """Ensure storage path is absolute."""
        path = Path(v)
        if not path.is_absolute():
            raise ValueError("STORAGE_PATH must be an absolute path")
        return str(path.resolve())

    # ==========================================================================
    # API Configuration
    # ==========================================================================
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000, ge=1, le=65535)

    # ==========================================================================
    # Cleanup Settings
    # ==========================================================================
    container_timeout: int = Field(default=3600, ge=60, le=86400)  # 1 min to 24 hours
    cleanup_interval: int = Field(default=300, ge=60, le=3600)  # 1 min to 1 hour

    @field_validator('cleanup_interval')
    @classmethod
    def validate_cleanup_interval(cls, v, info):
        """Ensure cleanup interval is less than container timeout."""
        timeout = info.data.get('container_timeout', 3600)
        if v >= timeout:
            raise ValueError("CLEANUP_INTERVAL must be less than CONTAINER_TIMEOUT")
        return v

    # ==========================================================================
    # Security Settings
    # ==========================================================================
    jwt_secret_key: str = Field(default="dev-secret-key-change-in-production")
    jwt_token_expire_hours: int = Field(default=24, ge=1, le=720)

    allowed_origins: str = Field(default="http://localhost:3000,http://localhost:8000")

    @field_validator('allowed_origins')
    @classmethod
    def parse_allowed_origins(cls, v) -> List[str]:
        """Parse comma-separated origins into list."""
        return [origin.strip() for origin in v.split(",") if origin.strip()]

    rate_limit_per_minute: int = Field(default=30, ge=1, le=1000)

    # ==========================================================================
    # Database Configuration
    # ==========================================================================
    database_url: Optional[str] = Field(default=None)

    @field_validator('database_url')
    @classmethod
    def validate_database_url(cls, v, info):
        """Validate database URL format if provided."""
        if v is None and info.data.get('environment') == 'production':
            # Database is required in production
            return None  # Will be caught by model_validator
        if v and not v.startswith(('postgresql://', 'postgresql+asyncpg://')):
            raise ValueError("DATABASE_URL must be a valid PostgreSQL connection string")
        return v

    encryption_key: Optional[str] = Field(default=None)

    # ==========================================================================
    # Redis Configuration
    # ==========================================================================
    redis_url: str = Field(default="redis://redis:6379/0")
    redis_password: Optional[str] = Field(default=None)

    # ==========================================================================
    # Monitoring Configuration
    # ==========================================================================
    enable_metrics: bool = Field(default=True)
    metrics_path: str = Field(default="/metrics")

    # ==========================================================================
    # Logging Configuration
    # ==========================================================================
    log_level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    log_format: str = Field(default="json", pattern="^(json|text)$")

    # ==========================================================================
    # Production Validation
    # ==========================================================================
    @model_validator(mode='after')
    def validate_production_requirements(self):
        """Validate required settings for production environment."""
        if self.environment == 'production':
            errors = []

            # Check JWT secret
            if self.jwt_secret_key == "dev-secret-key-change-in-production":
                errors.append("JWT_SECRET_KEY must be changed in production")
            elif len(self.jwt_secret_key) < 32:
                errors.append("JWT_SECRET_KEY must be at least 32 characters")

            # Check database URL
            if not self.database_url:
                errors.append("DATABASE_URL is required in production")

            # Check encryption key
            if not self.encryption_key:
                errors.append("ENCRYPTION_KEY is required in production")

            # Check allowed origins
            if 'http://localhost' in self.allowed_origins:
                # Warning only, not an error
                pass

            if errors:
                raise ValueError("; ".join(errors))

        return self

    # ==========================================================================
    # Helper Methods
    # ==========================================================================
    @property
    def allowed_origins_list(self) -> List[str]:
        """Get allowed origins as a list."""
        return self.parse_allowed_origins(self.allowed_origins)

    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == 'production'

    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.environment == 'development'

    def get_redis_url_with_auth(self) -> str:
        """Get Redis URL with authentication if password is set."""
        if self.redis_password:
            # Insert password into Redis URL
            if '://' in self.redis_url:
                scheme, rest = self.redis_url.split('://', 1)
                return f"{scheme}://:{self.redis_password}@{rest}"
        return self.redis_url

    def get_memory_limit_for_vm(self, ram_mb: int) -> str:
        """
        Calculate proper memory limit for a VM container.
        
        Formula: Guest RAM + QEMU overhead (50%) + websockify (50MB) + 
                 supervisord (20MB) + safety margin (50MB)
        """
        qemu_overhead = int(ram_mb * 0.5)
        websockify_memory = 50
        supervisord_memory = 20
        safety_margin = 50

        total_overhead = qemu_overhead + websockify_memory + supervisord_memory + safety_margin
        total_memory = ram_mb + total_overhead

        return f"{total_memory}m"


# ==============================================================================
# Global Settings Instance
# ==============================================================================
settings = Settings()


# ==============================================================================
# Logging Configuration Helper
# ==============================================================================
def get_logging_config() -> dict:
    """Get logging configuration based on settings."""
    import logging

    log_level = getattr(logging, settings.log_level.upper())

    if settings.log_format == 'json':
        try:
            from pythonjsonlogger import jsonlogger
            
            return {
                'version': 1,
                'disable_existing_loggers': False,
                'formatters': {
                    'json': {
                        '()': jsonlogger.JsonFormatter,
                        'format': '%(asctime)s %(name)s %(levelname)s %(message)s %(filename)s %(lineno)d',
                    }
                },
                'handlers': {
                    'console': {
                        'class': 'logging.StreamHandler',
                        'formatter': 'json',
                        'level': log_level,
                    },
                    'file': {
                        'class': 'logging.handlers.RotatingFileHandler',
                        'formatter': 'json',
                        'filename': '/var/log/arcade/api.log',
                        'maxBytes': 10 * 1024 * 1024,  # 10MB
                        'backupCount': 5,
                        'level': log_level,
                    }
                },
                'root': {
                    'level': log_level,
                    'handlers': ['console', 'file'] if settings.is_production else ['console'],
                },
            }
        except ImportError:
            # Fall back to text format if json logger not available
            pass

    # Text format
    return {
        'version': 1,
        'disable_existing_loggers': False,
        'formatters': {
            'default': {
                'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            }
        },
        'handlers': {
            'console': {
                'class': 'logging.StreamHandler',
                'formatter': 'default',
                'level': log_level,
            }
        },
        'root': {
            'level': log_level,
            'handlers': ['console'],
        },
    }
