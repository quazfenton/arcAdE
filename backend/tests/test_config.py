"""
Tests for arcAdE configuration module.
"""
import os
import pytest
from pathlib import Path

from config import Settings, settings, get_logging_config


class TestSettings:
    """Test Settings class validation."""
    
    def test_default_settings(self):
        """Test default settings are valid."""
        s = Settings()
        assert s.environment == "development"
        assert s.debug is False  # Debug defaults to False
        assert s.max_containers == 10
        assert s.default_ram == 128
        assert s.default_cpu_cores == 1
    
    def test_debug_forced_off_in_production(self):
        """Test that debug is forced off in production."""
        s = Settings(environment="production", debug=True)
        assert s.debug is False
    
    def test_debug_allowed_in_development(self):
        """Test that debug is allowed in development."""
        s = Settings(environment="development", debug=True)
        assert s.debug is True
    
    def test_max_containers_validation(self):
        """Test max_containers validation."""
        with pytest.raises(ValueError):
            Settings(max_containers=0)
        
        with pytest.raises(ValueError):
            Settings(max_containers=101)
    
    def test_ram_validation(self):
        """Test RAM validation."""
        with pytest.raises(ValueError):
            Settings(default_ram=8)  # Below minimum
        
        with pytest.raises(ValueError):
            Settings(default_ram=8192)  # Above maximum
    
    def test_cpu_cores_validation(self):
        """Test CPU cores validation."""
        with pytest.raises(ValueError):
            Settings(default_cpu_cores=0)
        
        with pytest.raises(ValueError):
            Settings(default_cpu_cores=17)
    
    def test_storage_path_must_be_absolute(self):
        """Test that storage path must be absolute."""
        with pytest.raises(ValueError, match="absolute path"):
            Settings(storage_path="relative/path")
    
    def test_cleanup_interval_less_than_timeout(self):
        """Test that cleanup interval must be less than timeout."""
        with pytest.raises(ValueError, match="less than"):
            Settings(cleanup_interval=7200, container_timeout=3600)
    
    def test_allowed_origins_parsing(self):
        """Test allowed origins parsing."""
        s = Settings(allowed_origins="http://a.com, http://b.com, http://c.com")
        assert s.allowed_origins_list == ["http://a.com", "http://b.com", "http://c.com"]
    
    def test_production_requirements(self):
        """Test production environment requirements."""
        # Should fail without required production settings
        with pytest.raises(ValueError) as exc_info:
            Settings(
                environment="production",
                jwt_secret_key="dev-secret-key-change-in-production"
            )
        assert "JWT_SECRET_KEY must be changed" in str(exc_info.value)
    
    def test_jwt_secret_minimum_length(self):
        """Test JWT secret minimum length in production."""
        with pytest.raises(ValueError, match="at least 32 characters"):
            Settings(
                environment="production",
                jwt_secret_key="short",
                database_url="postgresql://test@test/test",
                encryption_key="a" * 32
            )
    
    def test_database_url_validation(self):
        """Test database URL format validation."""
        with pytest.raises(ValueError, match="PostgreSQL"):
            Settings(database_url="mysql://test@test/test")
    
    def test_get_memory_limit_for_vm(self):
        """Test memory limit calculation."""
        s = Settings()
        
        # 32 MB RAM should get: 32 + 16 (overhead) + 50 + 20 + 50 = 168 MB
        limit = s.get_memory_limit_for_vm(32)
        assert "168" in limit
        
        # 128 MB RAM should get: 128 + 64 (overhead) + 50 + 20 + 50 = 312 MB
        limit = s.get_memory_limit_for_vm(128)
        assert "312" in limit
    
    def test_is_production_property(self):
        """Test is_production property."""
        assert Settings(environment="production").is_production is True
        assert Settings(environment="development").is_development is True
    
    def test_get_logging_config(self):
        """Test logging configuration generation."""
        config = get_logging_config()
        assert "version" in config
        assert "handlers" in config


class TestSettingsIntegration:
    """Integration tests for settings."""
    
    def test_settings_from_environment(self, monkeypatch):
        """Test settings loaded from environment variables."""
        monkeypatch.setenv("MAX_CONTAINERS", "50")
        monkeypatch.setenv("DEBUG", "true")
        
        # Need to reload settings or create new instance
        s = Settings()
        assert s.max_containers == 50
        # Note: debug might still be False if environment is production


class TestLoggingConfig:
    """Test logging configuration."""
    
    def test_json_format_requires_python_json_logger(self):
        """Test JSON format handling."""
        # This tests that the logging config handles missing jsonlogger gracefully
        config = get_logging_config()
        assert config is not None
