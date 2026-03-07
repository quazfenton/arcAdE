"""
arcAdE - Containerized Retro Computing Emulator Farm
Production-ready FastAPI Orchestrator Backend
"""
import logging
import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks, Depends, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, field_validator
import re

from config import settings, get_logging_config
from container_manager import (
    container_manager,
    ContainerError,
    ContainerNotFoundError,
    ResourceExhaustedError,
    ContainerLimitReachedError,
    InvalidOSTypeError,
    PortAssignmentError
)
from auth import (
    user_service,
    create_access_token,
    decode_access_token,
    UserCreate,
    UserLogin,
    UserResponse,
    Token,
    TokenData
)

# ==============================================================================
# Logging Configuration
# ==============================================================================
logging_config = get_logging_config()
logging.config.dictConfig(logging_config)

logger = logging.getLogger(__name__)
audit_logger = logging.getLogger('audit')

# Create audit logger handler
audit_handler = logging.FileHandler('/var/log/arcade/audit.log')
audit_handler.setFormatter(logging.Formatter(
    '%(asctime)s - %(levelname)s - %(message)s'
))
audit_logger.addHandler(audit_handler)
audit_logger.setLevel(logging.INFO)


# ==============================================================================
# Rate Limiting
# ==============================================================================
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

limiter = Limiter(key_func=get_remote_address)


# ==============================================================================
# Prometheus Metrics
# ==============================================================================
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

# Metrics definitions
vm_launches_total = Counter(
    'arcade_vm_launches_total',
    'Total VM launches',
    ['os_type', 'status', 'user_id']
)

vm_launch_duration = Histogram(
    'arcade_vm_launch_duration_seconds',
    'VM launch duration',
    buckets=(0.5, 1.0, 2.0, 5.0, 10.0, 30.0)
)

vm_stops_total = Counter(
    'arcade_vm_stops_total',
    'Total VM stops',
    ['status']
)

active_containers_gauge = Gauge(
    'arcade_active_containers',
    'Active containers count'
)

api_requests_total = Counter(
    'arcade_api_requests_total',
    'Total API requests',
    ['endpoint', 'method', 'status_code']
)

api_request_duration = Histogram(
    'arcade_api_request_duration_seconds',
    'API request duration',
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
)


# ==============================================================================
# Lifespan Manager
# ==============================================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting arcAdE orchestrator...")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Max containers: {settings.max_containers}")
    logger.info(f"Storage path: {settings.storage_path}")
    logger.info(f"Debug mode: {settings.debug}")
    
    # Start cleanup task
    cleanup_task = asyncio.create_task(periodic_cleanup())
    
    # Update metrics
    active_containers_gauge.set(len(container_manager.active_containers))
    
    yield
    
    # Shutdown
    logger.info("Shutting down arcAdE orchestrator...")
    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass
    
    # Optionally stop all containers on shutdown
    if settings.environment == 'development':
        logger.info("Development mode: stopping all containers")
        for container_info in list(container_manager.active_containers.values()):
            try:
                container_manager.stop_vm(container_info.container_id)
                logger.info(f"Stopped container {container_info.container_id[:12]}")
            except Exception as e:
                logger.error(f"Failed to stop {container_info.container_id}: {e}")
    
    logger.info("Shutdown complete")


# ==============================================================================
# FastAPI Application
# ==============================================================================
app = FastAPI(
    title="arcAdE API",
    description="Containerized Retro Computing Emulator Farm Orchestrator",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan
)

# Add rate limiter middleware
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)


# ==============================================================================
# Middleware
# ==============================================================================
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Add request ID to all requests for tracing."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


@app.middleware("http")
async def log_request(request: Request, call_next):
    """Log all requests for audit and metrics."""
    start_time = datetime.now()
    
    response = await call_next(request)
    
    # Log metrics
    duration = (datetime.now() - start_time).total_seconds()
    api_request_duration.observe(duration)
    api_requests_total.labels(
        endpoint=request.url.path,
        method=request.method,
        status_code=response.status_code
    ).inc()
    
    # Log audit for state-changing operations
    if request.method in ["POST", "PUT", "DELETE"]:
        audit_logger.info(
            f"{request.method} {request.url.path} - "
            f"Status: {response.status_code} - "
            f"Duration: {duration:.3f}s - "
            f"IP: {request.client.host if request.client else 'unknown'}"
        )
    
    return response


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Add security headers to all responses."""
    response = await call_next(request)
    
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    
    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    
    return response


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
    max_age=600,
)


# ==============================================================================
# Exception Handlers
# ==============================================================================
@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    """Handle rate limit exceeded errors."""
    return JSONResponse(
        status_code=429,
        content={
            "error": "rate_limit_exceeded",
            "message": "Too many requests. Please try again later.",
            "retry_after": str(exc.headers.get('Retry-After', '60'))
        }
    )


@app.exception_handler(ContainerError)
async def container_error_handler(request: Request, exc: ContainerError):
    """Handle container errors."""
    status_code = 400
    error_type = "container_error"
    
    if isinstance(exc, ContainerNotFoundError):
        status_code = 404
        error_type = "container_not_found"
    elif isinstance(exc, ResourceExhaustedError):
        status_code = 507
        error_type = "resource_exhausted"
    elif isinstance(exc, ContainerLimitReachedError):
        status_code = 429
        error_type = "container_limit_reached"
    elif isinstance(exc, InvalidOSTypeError):
        status_code = 400
        error_type = "invalid_os_type"
    elif isinstance(exc, PortAssignmentError):
        status_code = 503
        error_type = "port_assignment_failed"
    
    return JSONResponse(
        status_code=status_code,
        content={
            "error": error_type,
            "message": str(exc),
            "request_id": request.headers.get("X-Request-ID", "unknown")
        }
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle uncaught exceptions."""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_error",
            "message": "An unexpected error occurred" if settings.environment == "production" else str(exc),
            "request_id": request.headers.get("X-Request-ID", "unknown")
        }
    )


# ==============================================================================
# Request/Response Models
# ==============================================================================
class LaunchVMRequest(BaseModel):
    """Request model for launching a VM."""
    os_type: str
    user_id: str = Field(..., min_length=3, max_length=50)
    ram: Optional[int] = Field(None, ge=16, le=4096)
    cpu_cores: Optional[int] = Field(None, ge=1, le=8)
    
    @field_validator('user_id')
    @classmethod
    def validate_user_id(cls, v):
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError('User ID must be alphanumeric (letters, numbers, underscore, hyphen)')
        return v


class LaunchVMResponse(BaseModel):
    """Response model for VM launch."""
    container_id: str
    container_name: str
    os_type: str
    vnc_url: str
    vnc_port: int
    vnc_password: str
    status: str
    ram_mb: int
    cpu_cores: int


class ContainerStatusResponse(BaseModel):
    """Response model for container status."""
    container_id: str
    container_name: str
    status: str
    os_type: Optional[str]
    vnc_port: Optional[int]
    uptime_seconds: float


class SnapshotRequest(BaseModel):
    """Request model for creating snapshot."""
    snapshot_name: str = Field(..., min_length=1, max_length=100)
    
    @field_validator('snapshot_name')
    @classmethod
    def validate_snapshot_name(cls, v):
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError('Snapshot name must be alphanumeric')
        return v


class ErrorResponse(BaseModel):
    """Standard error response model."""
    error: str
    message: str
    request_id: str
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


# ==============================================================================
# Authentication Dependency
# ==============================================================================
async def get_current_user(
    request: Request,
    authorization: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """Get current authenticated user from JWT token."""
    # For development, allow unauthenticated requests
    if settings.environment == "development" and not authorization:
        return {"username": "dev_user", "user_id": 1, "is_superuser": True}
    
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required"
        )
    
    # Parse authorization header
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format"
        )
    
    token = authorization.replace("Bearer ", "")
    payload = decode_access_token(token)
    
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
    
    username = payload.get("sub")
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    user = user_service.get_user_by_username(username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    if not user.get('is_active', False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )
    
    return user


# ==============================================================================
# Background Tasks
# ==============================================================================
async def periodic_cleanup():
    """Periodically clean up old containers with retry logic."""
    failure_count = 0
    max_failures = 5
    
    while True:
        try:
            await asyncio.sleep(settings.cleanup_interval)
            cleaned = container_manager.cleanup_old_containers()
            if cleaned > 0:
                logger.info(f"Cleaned up {cleaned} old containers")
                active_containers_gauge.set(len(container_manager.active_containers))
            failure_count = 0  # Reset on success
            
        except Exception as e:
            failure_count += 1
            logger.error(f"Cleanup task error (attempt {failure_count}): {str(e)}", exc_info=True)
            
            if failure_count >= max_failures:
                logger.error("Cleanup task failing repeatedly")
                failure_count = 0  # Reset to continue trying
            
            # Wait before retry
            await asyncio.sleep(60)


# ==============================================================================
# API Endpoints - Public
# ==============================================================================
@app.get("/")
@limiter.limit("30/minute")
async def root(request: Request):
    """Root endpoint with API information."""
    return {
        "name": "arcAdE API",
        "version": "1.0.0",
        "description": "Containerized Retro Computing Emulator Farm",
        "environment": settings.environment,
        "endpoints": {
            "docs": "/docs",
            "health": "/health",
            "metrics": "/metrics",
            "launch": "POST /launch",
            "stop": "POST /stop/{container_id}",
            "status": "GET /status/{container_id}",
            "list": "GET /list",
            "snapshot": "POST /snapshot/{container_id}",
            "cleanup": "POST /cleanup"
        }
    }


@app.get("/health")
@limiter.limit("10/second")
async def health_check(request: Request, deep: bool = False):
    """
    Health check endpoint.
    
    - **deep**: If true, performs deep health checks including Docker daemon
    """
    import psutil
    import docker
    
    health_status = "healthy"
    checks = {}
    status_code = 200
    
    # Check Docker daemon
    try:
        client = docker.from_env()
        client.ping()
        checks["docker"] = {
            "status": "ok",
            "message": "Docker daemon responsive"
        }
    except Exception as e:
        checks["docker"] = {
            "status": "error",
            "message": str(e)
        }
        health_status = "unhealthy"
        status_code = 503
    
    # Deep checks if requested
    if deep:
        # Check disk space
        disk = psutil.disk_usage(settings.storage_path)
        if disk.percent > 95:
            checks["disk"] = {
                "status": "critical",
                "percent": disk.percent,
                "message": "Disk space critical"
            }
            health_status = "unhealthy"
            status_code = 503
        elif disk.percent > 90:
            checks["disk"] = {
                "status": "warning",
                "percent": disk.percent,
                "message": "Disk space low"
            }
            if health_status == "healthy":
                health_status = "degraded"
        else:
            checks["disk"] = {
                "status": "ok",
                "percent": disk.percent
            }
        
        # Check memory
        mem = psutil.virtual_memory()
        if mem.percent > 95:
            checks["memory"] = {
                "status": "critical",
                "percent": mem.percent
            }
            health_status = "unhealthy"
            status_code = 503
        elif mem.percent > 90:
            checks["memory"] = {
                "status": "warning",
                "percent": mem.percent
            }
            if health_status == "healthy":
                health_status = "degraded"
        else:
            checks["memory"] = {
                "status": "ok",
                "percent": mem.percent
            }
    
    # Update metrics
    active_containers_gauge.set(len(container_manager.active_containers))
    
    return JSONResponse(
        status_code=status_code,
        content={
            "status": health_status,
            "timestamp": datetime.now().isoformat(),
            "environment": settings.environment,
            "checks": checks,
            "active_containers": len(container_manager.active_containers),
            "max_containers": settings.max_containers
        }
    )


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    if not settings.enable_metrics:
        raise HTTPException(status_code=404, detail="Metrics disabled")
    
    # Update dynamic metrics
    active_containers_gauge.set(len(container_manager.active_containers))
    
    return PlainTextResponse(
        generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )


# ==============================================================================
# API Endpoints - Authentication
# ==============================================================================
@app.post("/auth/register", response_model=UserResponse)
@limiter.limit("5/minute")
async def register(request: Request, user_data: UserCreate):
    """Register a new user."""
    try:
        user = user_service.create_user(user_data)
        
        audit_logger.info(f"User registered: {user.username}")
        
        return user
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/auth/login", response_model=Token)
@limiter.limit("10/minute")
async def login(request: Request, credentials: UserLogin):
    """Login and get access token."""
    user = user_service.authenticate_user(credentials.username, credentials.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )
    
    if not user.get('is_active', False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )
    
    # Create access token
    access_token = create_access_token(
        data={"sub": user['username'], "user_id": user['id']}
    )
    
    audit_logger.info(f"User logged in: {user['username']}")
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.jwt_token_expire_hours * 3600
    }


@app.get("/auth/me", response_model=UserResponse)
async def get_current_user_info(current_user: Dict = Depends(get_current_user)):
    """Get current user information."""
    return UserResponse(
        id=current_user['id'],
        username=current_user['username'],
        email=current_user['email'],
        is_active=current_user['is_active'],
        is_superuser=current_user.get('is_superuser', False),
        created_at=current_user['created_at']
    )


# ==============================================================================
# API Endpoints - VM Management
# ==============================================================================
@app.post("/launch", response_model=LaunchVMResponse)
@limiter.limit("10/minute")
async def launch_vm(
    request: Request,
    launch_request: LaunchVMRequest,
    current_user: Dict = Depends(get_current_user)
):
    """
    Launch a new VM container.
    
    **Supported OS types:**
    - dos (MS-DOS 6.22)
    - windows95 (Windows 95)
    - linux (Linux 1.x)
    
    **Resource Requirements:**
    - DOS: 32 MB RAM minimum, 1 CPU core
    - Windows 95: 128 MB RAM minimum, 2 CPU cores
    - Linux: 64 MB RAM minimum, 1 CPU core
    """
    start_time = datetime.now()
    
    try:
        logger.info(f"Launch request: {launch_request.os_type} for user {launch_request.user_id}")
        
        # Force user_id to match authenticated user (unless superuser)
        if not current_user.get('is_superuser', False):
            launch_request.user_id = f"user_{current_user['id']}"
        
        with vm_launch_duration.time():
            result = container_manager.launch_vm(
                os_type=launch_request.os_type,
                user_id=launch_request.user_id,
                ram=launch_request.ram,
                cpu_cores=launch_request.cpu_cores
            )
        
        # Update metrics
        vm_launches_total.labels(
            os_type=launch_request.os_type,
            status='success',
            user_id=current_user['username']
        ).inc()
        
        # Audit log
        audit_logger.info(
            f"VM launched: user={current_user['username']} "
            f"os={launch_request.os_type} "
            f"container={result['container_id'][:12]}"
        )
        
        return LaunchVMResponse(**result)
        
    except (ValueError, InvalidOSTypeError) as e:
        vm_launches_total.labels(
            os_type=launch_request.os_type,
            status='error_validation',
            user_id=current_user['username']
        ).inc()
        raise HTTPException(status_code=400, detail=str(e))
    except ContainerLimitReachedError as e:
        vm_launches_total.labels(
            os_type=launch_request.os_type,
            status='error_limit',
            user_id=current_user['username']
        ).inc()
        raise HTTPException(status_code=429, detail=str(e))
    except ResourceExhaustedError as e:
        vm_launches_total.labels(
            os_type=launch_request.os_type,
            status='error_resources',
            user_id=current_user['username']
        ).inc()
        raise HTTPException(status_code=507, detail=str(e))
    except Exception as e:
        vm_launches_total.labels(
            os_type=launch_request.os_type,
            status='error',
            user_id=current_user['username']
        ).inc()
        logger.error(f"Launch failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to launch VM: {str(e)}")


@app.post("/stop/{container_id}")
@limiter.limit("20/minute")
async def stop_vm(
    request: Request,
    container_id: str,
    current_user: Dict = Depends(get_current_user)
):
    """
    Stop and remove a VM container.
    
    The container's disk image is preserved for future use.
    """
    try:
        logger.info(f"Stop request for container: {container_id} by user {current_user['username']}")
        
        # Check ownership (unless superuser)
        if not current_user.get('is_superuser', False):
            container_info = container_manager.active_containers.get(container_id)
            if container_info and container_info.user_id != f"user_{current_user['id']}":
                raise HTTPException(
                    status_code=403,
                    detail="Not authorized to stop this container"
                )
        
        success = container_manager.stop_vm(container_id)
        
        if success:
            vm_stops_total.labels(status='success').inc()
            active_containers_gauge.set(len(container_manager.active_containers))
            
            audit_logger.info(
                f"VM stopped: user={current_user['username']} "
                f"container={container_id[:12]}"
            )
            
            return {"status": "stopped", "container_id": container_id}
        else:
            vm_stops_total.labels(status='not_found').inc()
            raise HTTPException(status_code=404, detail="Container not found")
            
    except HTTPException:
        raise
    except Exception as e:
        vm_stops_total.labels(status='error').inc()
        logger.error(f"Stop failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to stop VM: {str(e)}")


@app.get("/status/{container_id}", response_model=ContainerStatusResponse)
@limiter.limit("30/minute")
async def get_status(
    request: Request,
    container_id: str,
    current_user: Dict = Depends(get_current_user)
):
    """Get status of a specific VM container."""
    try:
        # Check ownership (unless superuser)
        if not current_user.get('is_superuser', False):
            container_info = container_manager.active_containers.get(container_id)
            if container_info and container_info.user_id != f"user_{current_user['id']}":
                raise HTTPException(
                    status_code=403,
                    detail="Not authorized to view this container"
                )
        
        status = container_manager.get_container_status(container_id)
        
        if not status:
            raise HTTPException(status_code=404, detail="Container not found")
        
        return ContainerStatusResponse(**status)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Status check failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")


@app.get("/list")
@limiter.limit("30/minute")
async def list_containers(
    request: Request,
    page: int = 1,
    page_size: int = Field(20, ge=1, le=100),
    user_id_filter: Optional[str] = None,
    os_type_filter: Optional[str] = None,
    status_filter: Optional[str] = None,
    current_user: Dict = Depends(get_current_user)
):
    """
    List all active VM containers with pagination and filtering.
    
    - **page**: Page number (1-indexed)
    - **page_size**: Items per page (1-100)
    - **user_id_filter**: Filter by user ID
    - **os_type_filter**: Filter by OS type
    - **status_filter**: Filter by status
    """
    try:
        # Non-superusers can only see their own containers
        if not current_user.get('is_superuser', False):
            user_id_filter = f"user_{current_user['id']}"
        
        containers = container_manager.list_active_containers(
            user_id=user_id_filter,
            os_type=os_type_filter,
            status=status_filter
        )
        
        # Paginate
        total = len(containers)
        total_pages = (total + page_size - 1) // page_size
        start = (page - 1) * page_size
        end = start + page_size
        paginated = containers[start:end]
        
        return {
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": total_pages
            },
            "containers": paginated
        }
        
    except Exception as e:
        logger.error(f"List failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to list containers: {str(e)}")


@app.post("/snapshot/{container_id}")
@limiter.limit("5/minute")
async def create_snapshot(
    request: Request,
    container_id: str,
    snapshot_request: SnapshotRequest,
    current_user: Dict = Depends(get_current_user)
):
    """
    Create a snapshot of the VM disk.
    
    The container will be briefly paused during snapshot creation.
    """
    try:
        logger.info(f"Snapshot request for container {container_id}: {snapshot_request.snapshot_name}")
        
        # Check ownership (unless superuser)
        if not current_user.get('is_superuser', False):
            container_info = container_manager.active_containers.get(container_id)
            if container_info and container_info.user_id != f"user_{current_user['id']}":
                raise HTTPException(
                    status_code=403,
                    detail="Not authorized to snapshot this container"
                )
        
        result = container_manager.create_snapshot(container_id, snapshot_request.snapshot_name)
        
        if result.get('success'):
            audit_logger.info(
                f"Snapshot created: user={current_user['username']} "
                f"container={container_id[:12]} "
                f"snapshot={snapshot_request.snapshot_name}"
            )
            
            return {
                "status": "success",
                "container_id": container_id,
                "snapshot_id": result.get('snapshot_id'),
                "snapshot_name": snapshot_request.snapshot_name
            }
        else:
            raise HTTPException(
                status_code=500,
                detail=result.get('error', 'Snapshot creation failed')
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Snapshot failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to create snapshot: {str(e)}")


@app.post("/cleanup")
@limiter.limit("5/minute")
async def manual_cleanup(
    request: Request,
    max_age_seconds: Optional[int] = None,
    current_user: Dict = Depends(get_current_user)
):
    """
    Manually trigger cleanup of old containers.
    
    Only superusers can trigger manual cleanup.
    """
    if not current_user.get('is_superuser', False):
        raise HTTPException(
            status_code=403,
            detail="Only superusers can trigger manual cleanup"
        )
    
    try:
        cleaned = container_manager.cleanup_old_containers(max_age_seconds)
        active_containers_gauge.set(len(container_manager.active_containers))
        
        audit_logger.info(f"Manual cleanup: {cleaned} containers removed by {current_user['username']}")
        
        return {
            "status": "success",
            "cleaned_containers": cleaned
        }
        
    except Exception as e:
        logger.error(f"Cleanup failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to cleanup: {str(e)}")


@app.get("/stats")
@limiter.limit("10/minute")
async def get_stats(request: Request, current_user: Dict = Depends(get_current_user)):
    """Get container manager statistics."""
    return container_manager.get_stats()


# ==============================================================================
# Run the application
# ==============================================================================
if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
        access_log=True
    )
