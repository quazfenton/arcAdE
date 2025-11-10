"""Configuration management for arcAdE orchestrator."""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings."""
    
    # Docker Configuration
    docker_host: str = "unix:///var/run/docker.sock"
    
    # Container Limits
    max_containers: int = 10
    default_ram: int = 128
    default_cpu_cores: int = 1
    
    # Storage
    storage_path: str = "../vm_images"
    
    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    debug: bool = True
    
    # Cleanup Settings
    container_timeout: int = 3600  # 1 hour
    cleanup_interval: int = 300    # 5 minutes
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
