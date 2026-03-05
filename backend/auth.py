"""
Authentication module for arcAdE.
JWT-based authentication with user management.
"""
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, Field, field_validator
import re

from config import settings

# ==============================================================================
# Password Hashing
# ==============================================================================
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ==============================================================================
# JWT Utilities
# ==============================================================================
def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=settings.jwt_token_expire_hours)
    
    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    encoded_jwt = jwt.encode(to_encode, settings.jwt_secret_key, algorithm="HS256")
    
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
        return payload
    except JWTError:
        return None


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


# ==============================================================================
# User Models
# ==============================================================================
class UserBase(BaseModel):
    """Base user model."""
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., min_length=5, max_length=255)
    
    @field_validator('username')
    @classmethod
    def validate_username(cls, v):
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError('Username must be alphanumeric')
        return v
    
    @field_validator('email')
    @classmethod
    def validate_email(cls, v):
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', v):
            raise ValueError('Invalid email format')
        return v.lower()


class UserCreate(UserBase):
    """User creation model."""
    password: str = Field(..., min_length=8, max_length=128)
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters')
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one number')
        return v


class UserLogin(BaseModel):
    """User login model."""
    username: str
    password: str


class UserResponse(UserBase):
    """User response model (excludes password)."""
    id: int
    is_active: bool = True
    is_superuser: bool = False
    created_at: datetime
    
    class Config:
        from_attributes = True


class Token(BaseModel):
    """Token response model."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenData(BaseModel):
    """Token data model."""
    username: Optional[str] = None
    user_id: Optional[int] = None


# ==============================================================================
# User Service (In-memory for now, will be replaced with DB)
# ==============================================================================
class UserService:
    """User service for managing users."""
    
    def __init__(self):
        # In-memory user store (replace with database in production)
        self._users: Dict[str, Dict[str, Any]] = {}
        self._user_id_counter = 0
        
        # Create default admin user
        self._create_default_admin()
    
    def _create_default_admin(self):
        """Create default admin user."""
        admin_user = {
            'id': 1,
            'username': 'admin',
            'email': 'admin@arcade.local',
            'hashed_password': get_password_hash('Admin123!'),  # Change in production!
            'is_active': True,
            'is_superuser': True,
            'created_at': datetime.utcnow()
        }
        self._users['admin'] = admin_user
        self._user_id_counter = 1
    
    def create_user(self, user_data: UserCreate) -> UserResponse:
        """Create a new user."""
        # Check if username exists
        if user_data.username in self._users:
            raise ValueError("Username already exists")
        
        # Check if email exists
        for existing_user in self._users.values():
            if existing_user['email'] == user_data.email:
                raise ValueError("Email already registered")
        
        # Create user
        self._user_id_counter += 1
        user = {
            'id': self._user_id_counter,
            'username': user_data.username,
            'email': user_data.email,
            'hashed_password': get_password_hash(user_data.password),
            'is_active': True,
            'is_superuser': False,
            'created_at': datetime.utcnow()
        }
        self._users[user_data.username] = user
        
        return UserResponse(
            id=user['id'],
            username=user['username'],
            email=user['email'],
            is_active=user['is_active'],
            is_superuser=user['is_superuser'],
            created_at=user['created_at']
        )
    
    def authenticate_user(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        """Authenticate a user."""
        user = self._users.get(username)
        if not user:
            return None
        if not verify_password(password, user['hashed_password']):
            return None
        if not user['is_active']:
            return None
        return user
    
    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Get user by username."""
        return self._users.get(username)
    
    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        for user in self._users.values():
            if user['id'] == user_id:
                return user
        return None


# Global user service instance
user_service = UserService()
