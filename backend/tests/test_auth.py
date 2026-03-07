"""
Tests for arcAdE authentication module.
"""
import pytest
from datetime import datetime, timedelta

from auth import (
    user_service,
    create_access_token,
    decode_access_token,
    verify_password,
    get_password_hash,
    UserCreate,
    UserLogin
)


class TestPasswordHashing:
    """Test password hashing functions."""
    
    def test_password_hashing(self):
        """Test password can be hashed and verified."""
        password = "TestPassword123!"
        hashed = get_password_hash(password)
        
        assert hashed != password
        assert verify_password(password, hashed)
        assert not verify_password("wrong", hashed)
    
    def test_different_hashes_for_same_password(self):
        """Test that same password produces different hashes."""
        password = "TestPassword123!"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)
        
        assert hash1 != hash2  # Different salts
        assert verify_password(password, hash1)
        assert verify_password(password, hash2)


class TestJWTToken:
    """Test JWT token creation and validation."""
    
    def test_create_access_token(self):
        """Test access token creation."""
        data = {"sub": "testuser", "user_id": 1}
        token = create_access_token(data)
        
        assert token is not None
        assert isinstance(token, str)
        assert len(token) > 0
    
    def test_decode_valid_token(self):
        """Test decoding valid token."""
        data = {"sub": "testuser", "user_id": 1}
        token = create_access_token(data)
        payload = decode_access_token(token)
        
        assert payload is not None
        assert payload["sub"] == "testuser"
        assert payload["user_id"] == 1
    
    def test_decode_invalid_token(self):
        """Test decoding invalid token returns None."""
        result = decode_access_token("invalid.token.here")
        assert result is None
    
    def test_decode_expired_token(self):
        """Test decoding expired token returns None."""
        data = {"sub": "testuser", "user_id": 1}
        token = create_access_token(data, expires_delta=timedelta(seconds=-1))
        payload = decode_access_token(token)
        
        # Token should be expired
        assert payload is None
    
    def test_custom_expiration(self):
        """Test custom token expiration."""
        data = {"sub": "testuser", "user_id": 1}
        token = create_access_token(data, expires_delta=timedelta(hours=2))
        payload = decode_access_token(token)
        
        assert payload is not None
        assert "exp" in payload


class TestUserCreate:
    """Test UserCreate model validation."""
    
    def test_valid_user_create(self):
        """Test creating valid user."""
        user = UserCreate(
            username="testuser",
            email="test@example.com",
            password="TestPassword123!"
        )
        
        assert user.username == "testuser"
        assert user.email == "test@example.com"
    
    def test_username_too_short(self):
        """Test username minimum length."""
        with pytest.raises(ValueError):
            UserCreate(
                username="ab",
                email="test@example.com",
                password="TestPassword123!"
            )
    
    def test_username_invalid_characters(self):
        """Test username alphanumeric validation."""
        with pytest.raises(ValueError):
            UserCreate(
                username="test@user",
                email="test@example.com",
                password="TestPassword123!"
            )
    
    def test_email_validation(self):
        """Test email format validation."""
        with pytest.raises(ValueError):
            UserCreate(
                username="testuser",
                email="invalid-email",
                password="TestPassword123!"
            )
    
    def test_password_too_short(self):
        """Test password minimum length."""
        with pytest.raises(ValueError):
            UserCreate(
                username="testuser",
                email="test@example.com",
                password="short"
            )
    
    def test_password_requires_uppercase(self):
        """Test password requires uppercase letter."""
        with pytest.raises(ValueError):
            UserCreate(
                username="testuser",
                email="test@example.com",
                password="lowercase123!"
            )
    
    def test_password_requires_lowercase(self):
        """Test password requires lowercase letter."""
        with pytest.raises(ValueError):
            UserCreate(
                username="testuser",
                email="test@example.com",
                password="UPPERCASE123!"
            )
    
    def test_password_requires_number(self):
        """Test password requires number."""
        with pytest.raises(ValueError):
            UserCreate(
                username="testuser",
                email="test@example.com",
                password="NoNumbers!"
            )
    
    def test_email_lowercased(self):
        """Test email is lowercased."""
        user = UserCreate(
            username="testuser",
            email="TEST@EXAMPLE.COM",
            password="TestPassword123!"
        )
        assert user.email == "test@example.com"


class TestUserService:
    """Test UserService functionality."""
    
    def test_create_user(self):
        """Test creating a new user."""
        user_data = UserCreate(
            username="newuser",
            email="newuser@example.com",
            password="TestPassword123!"
        )
        
        user = user_service.create_user(user_data)
        
        assert user.username == "newuser"
        assert user.email == "newuser@example.com"
        assert user.is_active is True
        assert user.is_superuser is False
    
    def test_duplicate_username(self):
        """Test duplicate username rejection."""
        user_data = UserCreate(
            username="duplicateuser",
            email="dup1@example.com",
            password="TestPassword123!"
        )
        
        user_service.create_user(user_data)
        
        with pytest.raises(ValueError, match="already exists"):
            user_service.create_user(UserCreate(
                username="duplicateuser",
                email="dup2@example.com",
                password="TestPassword123!"
            ))
    
    def test_duplicate_email(self):
        """Test duplicate email rejection."""
        user_data = UserCreate(
            username="uniqueuser",
            email="unique@example.com",
            password="TestPassword123!"
        )
        
        user_service.create_user(user_data)
        
        with pytest.raises(ValueError, match="already registered"):
            user_service.create_user(UserCreate(
                username="anotheruser",
                email="unique@example.com",
                password="TestPassword123!"
            ))
    
    def test_authenticate_user_success(self):
        """Test successful user authentication."""
        user_data = UserCreate(
            username="authuser",
            email="auth@example.com",
            password="TestPassword123!"
        )
        
        user_service.create_user(user_data)
        
        user = user_service.authenticate_user("authuser", "TestPassword123!")
        
        assert user is not None
        assert user["username"] == "authuser"
    
    def test_authenticate_user_wrong_password(self):
        """Test authentication with wrong password."""
        user = user_service.authenticate_user("authuser", "wrongpassword")
        assert user is None
    
    def test_authenticate_user_not_found(self):
        """Test authentication for non-existent user."""
        user = user_service.authenticate_user("nonexistent", "password")
        assert user is None
    
    def test_get_user_by_username(self):
        """Test getting user by username."""
        user = user_service.get_user_by_username("authuser")
        assert user is not None
        assert user["username"] == "authuser"
    
    def test_get_user_by_id(self):
        """Test getting user by ID."""
        # Admin user has ID 1
        user = user_service.get_user_by_id(1)
        assert user is not None
        assert user["id"] == 1
    
    def test_default_admin_exists(self):
        """Test default admin user exists."""
        admin = user_service.get_user_by_username("admin")
        assert admin is not None
        assert admin["is_superuser"] is True
    
    def test_admin_authentication(self):
        """Test admin user authentication."""
        user = user_service.authenticate_user("admin", "Admin123!")
        assert user is not None
        assert user["is_superuser"] is True
