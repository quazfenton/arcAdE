# 🚨 arcAdE Production Readiness Assessment

**Document Version:** 1.0.0  
**Assessment Date:** March 5, 2026  
**Reviewer:** Comprehensive Codebase Analysis  
**Status:** ⚠️ NOT PRODUCTION READY - Critical Issues Identified

---

## Executive Summary

This document provides a meticulous, section-by-section analysis of the arcAdE codebase identifying **critical issues**, **edge cases not handled**, **bad implementations**, and **areas for improvement** that must be addressed before production deployment.

### Critical Findings Summary

| Category | Critical | High | Medium | Low | Total |
|----------|----------|------|--------|-----|-------|
| Backend API | 3 | 5 | 4 | 3 | 15 |
| Container Management | 4 | 6 | 3 | 2 | 15 |
| Emulator Containers | 5 | 4 | 5 | 2 | 16 |
| Frontend | 2 | 4 | 5 | 3 | 14 |
| Infrastructure | 4 | 5 | 4 | 2 | 15 |
| Security | 5 | 4 | 3 | 1 | 13 |
| Documentation | 1 | 3 | 4 | 2 | 10 |
| **TOTAL** | **24** | **31** | **28** | **15** | **98** |

### Production Blockers (Must Fix Before Launch)

1. **Missing Dockerfiles** - All emulator container Dockerfiles are referenced but do not exist
2. **Missing docker-compose.yml** - Core orchestration file is missing
3. **No Authentication** - Zero user authentication/authorization implemented
4. **No Input Validation** - Critical security vulnerability in API endpoints
5. **No Error Recovery** - Container state desynchronization on failures
6. **Hardcoded Credentials** - VNC has no password protection
7. **No Rate Limiting** - API vulnerable to DoS attacks
8. **No Logging/Monitoring** - Production observability missing
9. **No Backup Strategy** - User data at risk
10. **No SSL/TLS** - All communications unencrypted

---

## Table of Contents

1. [Backend API Issues](#1-backend-api-issues)
2. [Container Manager Issues](#2-container-manager-issues)
3. [Configuration Issues](#3-configuration-issues)
4. [Emulator Container Issues](#4-emulator-container-issues)
5. [Frontend Issues](#5-frontend-issues)
6. [Infrastructure & Orchestration](#6-infrastructure--orchestration)
7. [Security Vulnerabilities](#7-security-vulnerabilities)
8. [Missing Files & Components](#8-missing-files--components)
9. [Documentation Gaps](#9-documentation-gaps)
10. [Production Roadmap](#10-production-roadmap)

---

## 1. Backend API Issues

### 1.1 Critical Issues

#### 1.1.1 No Input Validation on User ID (CRITICAL)
**File:** `backend/main.py`  
**Line:** LaunchVMRequest model

```python
class LaunchVMRequest(BaseModel):
    os_type: str
    user_id: str  # ❌ No validation
    ram: Optional[int] = None
    cpu_cores: Optional[int] = None
```

**Problem:**
- No length limits on user_id (path traversal possible)
- No character restrictions (SQL injection, command injection possible)
- No sanitization (../etc/passwd could become a directory name)

**Exploit Scenario:**
```json
{
  "os_type": "dos",
  "user_id": "../../../etc/passwd",
  "ram": 32
}
```

**Fix Required:**
```python
from pydantic import Field, validator
import re

class LaunchVMRequest(BaseModel):
    os_type: str
    user_id: str = Field(..., min_length=3, max_length=50)
    ram: Optional[int] = Field(None, ge=16, le=4096)
    cpu_cores: Optional[int] = Field(None, ge=1, le=8)
    
    @validator('user_id')
    def validate_user_id(cls, v):
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError('User ID must be alphanumeric')
        return v
```

---

#### 1.1.2 No Exception Handling for Docker Daemon Unavailable (CRITICAL)
**File:** `backend/main.py`  
**Lines:** 141-156

```python
@app.post("/launch", response_model=LaunchVMResponse)
async def launch_vm(request: LaunchVMRequest):
    try:
        logger.info(f"Launch request: {request.os_type} for user {request.user_id}")
        result = container_manager.launch_vm(...)
        return LaunchVMResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Launch failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to launch VM: {str(e)}")
```

**Problem:**
- Generic exception handler hides specific failures
- No distinction between Docker daemon down, image missing, resource exhaustion
- No retry logic for transient failures
- No circuit breaker pattern

**Fix Required:**
```python
import docker.errors
from tenacity import retry, stop_after_attempt, wait_exponential

class DockerUnavailableError(Exception):
    pass

class ResourceExhaustedError(Exception):
    pass

@app.post("/launch", response_model=LaunchVMResponse)
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
async def launch_vm(request: LaunchVMRequest):
    try:
        result = container_manager.launch_vm(...)
        return LaunchVMResponse(**result)
    except docker.errors.APIError as e:
        if "daemon" in str(e).lower():
            raise HTTPException(status_code=503, detail="Docker daemon unavailable")
        raise HTTPException(status_code=500, detail=f"Docker error: {str(e)}")
    except docker.errors.ImageNotFound as e:
        raise HTTPException(status_code=404, detail=f"OS image not found: {request.os_type}")
    except MemoryError as e:
        raise HTTPException(status_code=507, detail="Insufficient memory")
    except Exception as e:
        logger.error(f"Launch failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to launch VM: {str(e)}")
```

---

#### 1.1.3 CORS Allows All Origins (CRITICAL)
**File:** `backend/main.py`  
**Lines:** 33-38

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # ❌ In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

**Problem:**
- Any website can make requests to this API
- Combined with no authentication, allows complete API abuse
- Comment acknowledges issue but no fix implemented

**Fix Required:**
```python
# In config.py
allowed_origins: str = "http://localhost:3000,https://arcade.example.com"

# In main.py
from starlette.middleware.cors import CORSMiddleware

allowed_origins_list = [
    origin.strip() for origin in settings.allowed_origins.split(",")
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Request-ID"],
    max_age=600,
)
```

---

### 1.2 High Severity Issues

#### 1.2.1 No Request ID Tracking
**File:** `backend/main.py`

**Problem:**
- No correlation IDs for request tracing
- Impossible to trace a request through logs
- No X-Request-ID header generation or propagation

**Fix Required:**
```python
import uuid
from fastapi import Request

@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response
```

---

#### 1.2.2 Shutdown Event Does Nothing
**File:** `backend/main.py`  
**Lines:** 107-112

```python
@app.on_event("shutdown")
async def shutdown_event():
    """Clean up on shutdown."""
    logger.info("Shutting down arcAdE orchestrator...")
    # Optionally stop all containers
    # for container_info in container_manager.list_active_containers():
    #     container_manager.stop_vm(container_info['container_id'])
```

**Problem:**
- Commented out cleanup code
- Containers left running after backend shutdown
- Resource leak on deployment restarts
- State desynchronization on next startup

**Fix Required:**
```python
@app.on_event("shutdown")
async def shutdown_event():
    """Clean up on shutdown."""
    logger.info("Shutting down arcAdE orchestrator...")
    
    # Option 1: Stop all containers (aggressive)
    for container_info in container_manager.list_active_containers():
        try:
            logger.info(f"Stopping container {container_info['container_id']}")
            container_manager.stop_vm(container_info['container_id'])
        except Exception as e:
            logger.error(f"Failed to stop {container_info['container_id']}: {e}")
    
    # Option 2: Mark containers as orphaned for cleanup on next startup
    container_manager.mark_all_as_orphaned()
    
    logger.info("Shutdown complete")
```

---

#### 1.2.3 Background Cleanup Task Has No Error Recovery
**File:** `backend/main.py`  
**Lines:** 73-82

```python
async def periodic_cleanup():
    """Periodically clean up old containers."""
    while True:
        try:
            await asyncio.sleep(settings.cleanup_interval)
            cleaned = container_manager.cleanup_old_containers()
            if cleaned > 0:
                logger.info(f"Cleaned up {cleaned} old containers")
        except Exception as e:
            logger.error(f"Cleanup task error: {str(e)}")
            # ❌ No retry, no backoff, task silently fails
```

**Problem:**
- Single error stops all future cleanup
- No exponential backoff
- No alerting on repeated failures
- Task can die silently

**Fix Required:**
```python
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
            failure_count = 0  # Reset on success
        except Exception as e:
            failure_count += 1
            logger.error(f"Cleanup task error (attempt {failure_count}): {str(e)}", exc_info=True)
            
            if failure_count >= max_failures:
                logger.error("Cleanup task failing repeatedly, sending alert")
                # Send alert via webhook/email
                await send_alert("Cleanup task failing", str(e))
                failure_count = 0  # Reset to continue trying
            
            # Wait before retry
            await asyncio.sleep(60)
```

---

#### 1.2.4 Snapshot Endpoint Returns Success on Failure
**File:** `backend/main.py`  
**Lines:** 213-228

```python
@app.post("/snapshot/{container_id}")
async def create_snapshot(container_id: str, request: SnapshotRequest):
    try:
        success = container_manager.create_snapshot(container_id, request.snapshot_name)
        if success:
            return {"status": "success", ...}
        else:
            raise HTTPException(status_code=500, detail="Snapshot creation failed")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Snapshot failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create snapshot: {str(e)}")
```

**Problem:**
- `create_snapshot` returns `False` on failure but also logs error
- No distinction between "container not found" vs "snapshot failed"
- No validation of snapshot name (could be path traversal)

**Fix Required:**
```python
class SnapshotRequest(BaseModel):
    snapshot_name: str = Field(..., min_length=1, max_length=100)
    
    @validator('snapshot_name')
    def validate_snapshot_name(cls, v):
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError('Snapshot name must be alphanumeric')
        return v

@app.post("/snapshot/{container_id}")
async def create_snapshot(container_id: str, request: SnapshotRequest):
    try:
        result = container_manager.create_snapshot(container_id, request.snapshot_name)
        if result.get('success'):
            return {"status": "success", "snapshot_id": result['snapshot_id']}
        else:
            raise HTTPException(status_code=500, detail=result.get('error', 'Unknown error'))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ContainerNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
```

---

#### 1.2.5 No Health Check Depth
**File:** `backend/main.py`  
**Lines:** 123-133

```python
@app.get("/health")
async def health_check():
    active_containers = len(container_manager.active_containers)
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "active_containers": active_containers,
        "max_containers": settings.max_containers
    }
```

**Problem:**
- Always returns "healthy" regardless of actual state
- Doesn't check Docker daemon connectivity
- Doesn't check disk space
- Doesn't check memory availability
- Kubernetes liveness probe would never detect issues

**Fix Required:**
```python
import psutil
import docker

@app.get("/health")
async def health_check(deep: bool = False):
    health_status = "healthy"
    checks = {}
    
    # Check Docker daemon
    try:
        client = docker.from_env()
        client.ping()
        checks["docker"] = {"status": "ok", "message": "Docker daemon responsive"}
    except Exception as e:
        checks["docker"] = {"status": "error", "message": str(e)}
        health_status = "unhealthy"
    
    # Check disk space
    disk = psutil.disk_usage(settings.storage_path)
    if disk.percent > 90:
        checks["disk"] = {"status": "warning", "percent": disk.percent, "message": "Disk space low"}
        if health_status != "unhealthy":
            health_status = "degraded"
    else:
        checks["disk"] = {"status": "ok", "percent": disk.percent}
    
    # Check memory
    mem = psutil.virtual_memory()
    if mem.percent > 90:
        checks["memory"] = {"status": "warning", "percent": mem.percent}
        if health_status != "unhealthy":
            health_status = "degraded"
    else:
        checks["memory"] = {"status": "ok", "percent": mem.percent}
    
    status_code = 200 if health_status == "healthy" else (503 if health_status == "unhealthy" else 200)
    
    return {
        "status": health_status,
        "timestamp": datetime.now().isoformat(),
        "checks": checks,
        "active_containers": active_containers,
        "max_containers": settings.max_containers
    }, status_code
```

---

### 1.3 Medium Severity Issues

#### 1.3.1 No Pagination on List Endpoint
**File:** `backend/main.py`  
**Lines:** 193-203

```python
@app.get("/list")
async def list_containers():
    try:
        containers = container_manager.list_active_containers()
        return {
            "active_containers": len(containers),
            "max_containers": settings.max_containers,
            "containers": containers
        }
```

**Problem:**
- Returns ALL containers in single response
- No pagination parameters
- Could be abused to cause large response sizes
- Frontend would be overwhelmed with 100+ containers

**Fix Required:**
```python
@app.get("/list")
async def list_containers(
    page: int = 1,
    page_size: int = 20,
    user_id: Optional[str] = None,
    os_type: Optional[str] = None,
    status: Optional[str] = None
):
    containers = container_manager.list_active_containers(
        user_id=user_id,
        os_type=os_type,
        status=status
    )
    
    # Paginate
    total = len(containers)
    start = (page - 1) * page_size
    end = start + page_size
    paginated = containers[start:end]
    
    return {
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size
        },
        "containers": paginated
    }
```

---

#### 1.3.2 No Rate Limiting
**File:** `backend/main.py`

**Problem:**
- No rate limiting on any endpoint
- `/launch` can be called infinitely
- DoS attack vector
- Resource exhaustion possible

**Fix Required:**
```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.post("/launch")
@limiter.limit("5/minute")  # Max 5 launches per minute per IP
async def launch_vm(request: Request, launch_request: LaunchVMRequest):
    ...

app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
```

---

#### 1.3.3 No Request Logging/Audit Trail
**File:** `backend/main.py`

**Problem:**
- No audit logging of who launched what
- No compliance trail
- No forensic capability
- Only basic info logging

**Fix Required:**
```python
import logging
import json

audit_logger = logging.getLogger('audit')
audit_logger.setLevel(logging.INFO)
audit_handler = logging.FileHandler('/var/log/arcade/audit.log')
audit_logger.addHandler(audit_handler)

def log_audit_event(event_type: str, user_id: str, details: dict):
    audit_logger.info(json.dumps({
        "timestamp": datetime.now().isoformat(),
        "event_type": event_type,
        "user_id": user_id,
        "details": details
    }))

# Usage in launch_vm
log_audit_event("vm_launch", request.user_id, {
    "os_type": request.os_type,
    "ram": request.ram,
    "container_id": result['container_id']
})
```

---

### 1.4 Low Severity Issues

#### 1.4.1 Inconsistent Error Response Format
**File:** `backend/main.py`

**Problem:**
- Some errors return `{"detail": "..."}`
- Some return `{"error": "..."}`
- No standardized error schema

**Fix Required:**
```python
class ErrorResponse(BaseModel):
    error: str
    message: str
    code: str
    request_id: str
    timestamp: str

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="internal_error",
            message=str(exc),
            code="INTERNAL_ERROR",
            request_id=request.headers.get("X-Request-ID", "unknown"),
            timestamp=datetime.now().isoformat()
        ).dict()
    )
```

---

#### 1.4.2 No API Versioning
**File:** `backend/main.py`

**Problem:**
- No API version in paths
- Breaking changes will break all clients
- No deprecation strategy

**Fix Required:**
```python
# Use URL versioning
app = FastAPI(title="arcAdE API", version="1.0.0")

@app.get("/api/v1/health")
async def health_check_v1():
    ...

# Or header versioning
@app.get("/health")
async def health_check(
    x_api_version: str = Header("1.0")
):
    ...
```

---

#### 1.4.3 No OpenAPI Tags Organization
**File:** `backend/main.py`

**Problem:**
- All endpoints in single group in Swagger UI
- Hard to navigate with many endpoints

**Fix Required:**
```python
app = FastAPI(
    title="arcAdE API",
    openapi_tags=[
        {"name": "Health", "description": "Health check endpoints"},
        {"name": "VM Management", "description": "VM lifecycle operations"},
        {"name": "Snapshots", "description": "Snapshot management"},
    ]
)

@app.get("/health", tags=["Health"])
async def health_check():
    ...
```

---

#### 1.4.4 Missing Response Models
**File:** `backend/main.py`

**Problem:**
- `/stop` endpoint has no response model
- `/list` endpoint has no response model
- `/cleanup` endpoint has no response model
- Inconsistent API documentation

**Fix Required:**
```python
class StopVMResponse(BaseModel):
    status: str
    container_id: str
    message: Optional[str]

class ListContainersResponse(BaseModel):
    pagination: dict
    containers: List[ContainerStatusResponse]

class CleanupResponse(BaseModel):
    status: str
    cleaned_containers: int
    freed_memory_mb: Optional[int]

@app.post("/stop/{container_id}", response_model=StopVMResponse)
async def stop_vm(container_id: str):
    ...
```

---

## 2. Container Manager Issues

### 2.1 Critical Issues

#### 2.1.1 Container State Desynchronization (CRITICAL)
**File:** `backend/container_manager.py`  
**Lines:** 14-17

```python
def __init__(self):
    self.client = docker.from_env()
    self.active_containers: Dict[str, dict] = {}  # ❌ In-memory only
```

**Problem:**
- State lost on backend restart
- Containers continue running but backend doesn't know about them
- No reconciliation on startup
- Resource leak (orphaned containers)
- Users charged for containers they can't see

**Exploit Scenario:**
1. User launches VM
2. Backend restarts
3. User's container still running (billed)
4. User can't see/stop it (not in active_containers)
5. Container runs until timeout (1 hour)

**Fix Required:**
```python
def __init__(self):
    self.client = docker.from_env()
    self.active_containers: Dict[str, dict] = {}
    self._reconcile_state()  # Reconcile on startup

def _reconcile_state(self):
    """Reconcile in-memory state with actual Docker containers."""
    try:
        # Find all arcade containers
        existing = self.client.containers.list(
            filters={"label": "arcade.managed=true"},
            all=True
        )
        
        for container in existing:
            if container.status == 'running':
                # Reconstruct state from container labels
                self.active_containers[container.id] = {
                    'container_id': container.id,
                    'container_name': container.name,
                    'os_type': container.labels.get('arcade.os_type', 'unknown'),
                    'user_id': container.labels.get('arcade.user_id', 'unknown'),
                    'vnc_port': self._get_vnc_port(container),
                    'status': container.status,
                    'created_at': datetime.fromisoformat(
                        container.labels.get('arcade.created_at', datetime.now().isoformat())
                    ),
                    'ram': int(container.labels.get('arcade.ram', 128)),
                    'cpu_cores': int(container.labels.get('arcade.cpu_cores', 1)),
                    'volume_path': container.labels.get('arcade.volume_path', '')
                }
                logger.info(f"Reconciled container {container.id[:12]}")
    except Exception as e:
        logger.error(f"State reconciliation failed: {e}")

def _get_vnc_port(self, container) -> int:
    """Extract VNC port from container port mapping."""
    try:
        container.reload()
        port_info = container.attrs['NetworkSettings']['Ports'].get('6080/tcp', [])
        if port_info:
            return int(port_info[0]['HostPort'])
    except:
        pass
    return 0
```

---

#### 2.1.2 No Container Labels for Tracking (CRITICAL)
**File:** `backend/container_manager.py`  
**Lines:** 71-88

```python
container = self.client.containers.run(
    self.os_images[os_type],
    name=container_name,
    detach=True,
    ports={'6080/tcp': None},
    volumes={volume_path: {'bind': '/opt/vm/images', 'mode': 'rw'}},
    environment={...},
    remove=False,
    mem_limit=f'{ram * 2}m',
    cpu_count=cpu_cores
)
```

**Problem:**
- No labels on containers
- Can't identify arcade containers via Docker CLI
- Can't reconcile state after restart
- Can't filter/list arcade containers easily

**Fix Required:**
```python
container = self.client.containers.run(
    self.os_images[os_type],
    name=container_name,
    detach=True,
    ports={'6080/tcp': None},
    volumes={volume_path: {'bind': '/opt/vm/images', 'mode': 'rw'}},
    environment={
        'RAM': str(ram),
        'CPU_CORES': str(cpu_cores),
        'DISK_IMAGE': f'/opt/vm/images/{os_type}.img'
    },
    labels={
        'arcade.managed': 'true',
        'arcade.os_type': os_type,
        'arcade.user_id': user_id,
        'arcade.created_at': datetime.now().isoformat(),
        'arcade.ram': str(ram),
        'arcade.cpu_cores': str(cpu_cores),
        'arcade.volume_path': volume_path,
        'arcade.version': '1.0.0'
    },
    remove=False,
    mem_limit=f'{ram * 2}m',
    cpu_count=cpu_cores
)
```

---

#### 2.1.3 Memory Limit Calculation Wrong (CRITICAL)
**File:** `backend/container_manager.py`  
**Line:** 86

```python
mem_limit=f'{ram * 2}m',  # Set memory limit (2x RAM for overhead)
```

**Problem:**
- QEMU needs RAM for guest OS
- Additional 2x for host overhead is excessive
- But also: QEMU + websockify + supervisord need memory too
- Current formula: 32MB guest = 64MB limit (might OOM)
- Should be: guest RAM + fixed overhead

**Fix Required:**
```python
# Calculate proper memory limit
# Guest RAM + QEMU overhead (50%) + websockify (50MB) + supervisord (20MB) + safety margin (50MB)
qemu_overhead = int(ram * 0.5)
websockify_memory = 50
supervisord_memory = 20
safety_margin = 50

total_overhead = qemu_overhead + websockify_memory + supervisord_memory + safety_margin
mem_limit = f'{ram + total_overhead}m'

# Also set swap limit to prevent swap usage
memswap_limit=f'{ram + total_overhead}m'  # No swap
```

---

#### 2.1.4 Volume Path Injection Vulnerability (CRITICAL)
**File:** `backend/container_manager.py`  
**Lines:** 59-64

```python
volume_path = os.path.abspath(os.path.join(
    settings.storage_path,
    f"{user_id}_{os_type}"
))
os.makedirs(volume_path, exist_ok=True)
```

**Problem:**
- user_id not validated (see 1.1.1)
- Path traversal possible: `../../../etc`
- Could mount host directories
- Could read/write arbitrary files

**Fix Required:**
```python
import re
from pathlib import Path

def _sanitize_user_id(self, user_id: str) -> str:
    """Sanitize user ID to prevent path traversal."""
    if not re.match(r'^[a-zA-Z0-9_-]+$', user_id):
        raise ValueError("Invalid user ID format")
    return user_id

def _get_volume_path(self, user_id: str, os_type: str) -> str:
    """Get safe volume path."""
    safe_user_id = self._sanitize_user_id(user_id)
    
    # Resolve to absolute path
    base_path = Path(settings.storage_path).resolve()
    volume_path = (base_path / f"{safe_user_id}_{os_type}").resolve()
    
    # Verify path is under base_path (prevent traversal)
    try:
        volume_path.relative_to(base_path)
    except ValueError:
        raise ValueError("Invalid volume path")
    
    return str(volume_path)
```

---

### 2.2 High Severity Issues

#### 2.2.1 No Container Health Check
**File:** `backend/container_manager.py`

**Problem:**
- No health check defined for containers
- Container could be zombie (process running but QEMU crashed)
- No automatic restart on failure
- User sees frozen VM

**Fix Required:**
```python
# In Dockerfile for emulator containers
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD pgrep -x qemu-system-i386 || exit 1

# Or in container_manager.py
container = self.client.containers.run(
    ...
    healthcheck={
        "test": ["CMD", "pgrep", "-x", "qemu-system-i386"],
        "interval": 30000000000,  # 30s in nanoseconds
        "timeout": 10000000000,   # 10s in nanoseconds
        "retries": 3,
        "start_period": 5000000000  # 5s in nanoseconds
    }
)
```

---

#### 2.2.2 Port Assignment Not Verified
**File:** `backend/container_manager.py`  
**Lines:** 91-99

```python
# Reload to get port mapping
container.reload()

# Get assigned VNC port
port_info = container.attrs['NetworkSettings']['Ports']['6080/tcp']
vnc_port = int(port_info[0]['HostPort']) if port_info else None

if not vnc_port:
    container.stop()
    container.remove()
    raise Exception("Failed to get VNC port assignment")
```

**Problem:**
- No verification port is actually listening
- Container could fail after port assignment
- No connectivity test before returning to user
- User gets port that doesn't work

**Fix Required:**
```python
import socket
import time

def _verify_port_listening(self, port: int, timeout: int = 5) -> bool:
    """Verify port is actually listening."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex(('localhost', port))
        sock.close()
        return result == 0
    except:
        return False

# After getting port
if not vnc_port:
    container.stop()
    container.remove()
    raise Exception("Failed to get VNC port assignment")

# Wait for port to be ready
for attempt in range(10):
    if self._verify_port_listening(vnc_port):
        break
    time.sleep(0.5)
else:
    logger.warning(f"Port {vnc_port} not listening after 5 seconds")
    # Don't fail, but log warning
```

---

#### 2.2.3 Stop VM Doesn't Verify Stopped
**File:** `backend/container_manager.py`  
**Lines:** 107-120

```python
def stop_vm(self, container_id: str) -> bool:
    try:
        container = self.client.containers.get(container_id)
        container.stop(timeout=10)
        container.remove()
        
        if container_id in self.active_containers:
            del self.active_containers[container_id]
        
        logger.info(f"Stopped container {container_id}")
        return True
```

**Problem:**
- No verification container actually stopped
- `container.stop()` can fail silently
- `container.remove()` on running container fails
- Returns True even if stop failed

**Fix Required:**
```python
def stop_vm(self, container_id: str) -> bool:
    try:
        container = self.client.containers.get(container_id)
        
        # Check current status
        container.reload()
        if container.status != 'running':
            logger.info(f"Container {container_id} already stopped")
        else:
            container.stop(timeout=10)
            
            # Verify stopped
            container.reload()
            if container.status == 'running':
                logger.error(f"Container {container_id} failed to stop, forcing")
                container.kill()
        
        # Remove container
        container.remove(force=True)
        
        if container_id in self.active_containers:
            del self.active_containers[container_id]
        
        logger.info(f"Stopped and removed container {container_id}")
        return True
        
    except docker.errors.NotFound:
        logger.warning(f"Container {container_id} not found")
        if container_id in self.active_containers:
            del self.active_containers[container_id]
        return False
    except Exception as e:
        logger.error(f"Failed to stop container {container_id}: {str(e)}", exc_info=True)
        return False
```

---

#### 2.2.4 No Resource Validation Before Launch
**File:** `backend/container_manager.py`

**Problem:**
- No check for available memory before launch
- No check for available disk space
- No check for available ports
- Launch can fail mid-way due to resource exhaustion

**Fix Required:**
```python
import psutil

def _check_resources(self, ram: int) -> dict:
    """Check if system has resources for new container."""
    issues = []
    
    # Check memory
    mem = psutil.virtual_memory()
    available_mb = mem.available / (1024 * 1024)
    required_mb = ram * 2  # With overhead
    if available_mb < required_mb:
        issues.append(f"Insufficient memory: {available_mb:.0f}MB available, {required_mb}MB needed")
    
    # Check disk space
    disk = psutil.disk_usage(settings.storage_path)
    if disk.percent > 95:
        issues.append(f"Disk space critical: {disk.percent}% used")
    
    # Check port exhaustion
    # (Could check /proc/net/tcp but simplified here)
    
    return {
        "can_launch": len(issues) == 0,
        "issues": issues
    }

def launch_vm(self, ...):
    # Check resources before proceeding
    resource_check = self._check_resources(ram)
    if not resource_check["can_launch"]:
        raise ResourceExhaustedError(
            f"Cannot launch VM: {', '.join(resource_check['issues'])}"
        )
```

---

#### 2.2.5 Snapshot Creation Is Unsafe
**File:** `backend/container_manager.py`  
**Lines:** 203-235

```python
def create_snapshot(self, container_id: str, snapshot_name: str) -> bool:
    try:
        info = self.active_containers.get(container_id)
        if not info:
            raise ValueError("Container not found in active list")

        container = self.client.containers.get(container_id)
        container.pause()

        result = container.exec_run(
            f"qemu-img snapshot -c {snapshot_name} /opt/vm/images/{info['os_type']}.img"
        )

        container.unpause()
        ...
```

**Problem:**
- `container.pause()` can fail (container might not support pause)
- No timeout on exec_run (could hang forever)
- No verification snapshot was created
- If unpause fails, container stays paused
- No snapshot name validation

**Fix Required:**
```python
def create_snapshot(self, container_id: str, snapshot_name: str) -> dict:
    """Create snapshot with proper error handling."""
    import re
    
    # Validate snapshot name
    if not re.match(r'^[a-zA-Z0-9_-]+$', snapshot_name):
        return {"success": False, "error": "Invalid snapshot name"}
    
    try:
        info = self.active_containers.get(container_id)
        if not info:
            return {"success": False, "error": "Container not found"}

        container = self.client.containers.get(container_id)
        
        # Check if container can be paused
        container.reload()
        if container.status != 'running':
            return {"success": False, "error": f"Container not running: {container.status}"}
        
        # Pause with timeout
        try:
            container.pause()
        except docker.errors.APIError as e:
            if "not supported" in str(e).lower():
                # Fallback: don't pause, risk inconsistent snapshot
                logger.warning(f"Pause not supported, creating live snapshot")
            else:
                raise
        
        try:
            # Exec with timeout
            exec_result = container.exec_run(
                f"qemu-img snapshot -c {snapshot_name} /opt/vm/images/{info['os_type']}.img",
                demux=True
            )
            
            if exec_result.exit_code != 0:
                stderr = exec_result.output[1].decode() if exec_result.output[1] else "Unknown error"
                return {"success": False, "error": stderr}
            
            # Verify snapshot created
            verify_result = container.exec_run(
                f"qemu-img snapshot -l /opt/vm/images/{info['os_type']}.img"
            )
            
            if snapshot_name not in verify_result.output.decode():
                return {"success": False, "error": "Snapshot verification failed"}
            
            return {
                "success": True,
                "snapshot_id": f"{container_id}_{snapshot_name}",
                "snapshot_name": snapshot_name
            }
            
        finally:
            # Always try to unpause
            try:
                if container.status == 'paused':
                    container.unpause()
            except Exception as e:
                logger.error(f"Failed to unpause container: {e}")
                # This is bad - container is stuck paused
                # Could send alert for manual intervention
                
    except Exception as e:
        logger.error(f"Snapshot creation failed: {str(e)}", exc_info=True)
        return {"success": False, "error": str(e)}
```

---

### 2.3 Medium Severity Issues

#### 2.3.1 No Container Name Collision Handling
**File:** `backend/container_manager.py`  
**Line:** 67

```python
container_name = f"arcade-{os_type}-{user_id}-{int(datetime.now().timestamp())}"
```

**Problem:**
- Timestamp only has second precision
- Two launches in same second = same name
- Docker will reject duplicate names
- No retry logic

**Fix Required:**
```python
import uuid

container_name = f"arcade-{os_type}-{user_id}-{int(datetime.now().timestamp())}-{uuid.uuid4().hex[:8]}"
```

---

#### 2.3.2 No Graceful Degradation
**File:** `backend/container_manager.py`

**Problem:**
- All-or-nothing approach
- If Docker fails, entire request fails
- No fallback mode
- No queue system for high load

**Fix Required:**
```python
from collections import deque
import asyncio

class ContainerManager:
    def __init__(self):
        self.launch_queue = deque()
        self.max_queue_size = 100
    
    async def launch_vm_async(self, ...):
        """Async launch with queue support."""
        if len(self.launch_queue) >= self.max_queue_size:
            raise Exception("Launch queue full, try again later")
        
        queue_position = len(self.launch_queue)
        self.launch_queue.append({
            'os_type': os_type,
            'user_id': user_id,
            'ram': ram,
            'cpu_cores': cpu_cores,
            'future': asyncio.Future()
        })
        
        # Process queue
        if queue_position == 0:
            asyncio.create_task(self._process_launch_queue())
        
        # Wait for result
        return await self.launch_queue[-1]['future']
    
    async def _process_launch_queue(self):
        """Process launch queue sequentially."""
        while self.launch_queue:
            item = self.launch_queue.popleft()
            try:
                result = self.launch_vm(
                    item['os_type'],
                    item['user_id'],
                    item['ram'],
                    item['cpu_cores']
                )
                item['future'].set_result(result)
            except Exception as e:
                item['future'].set_exception(e)
            await asyncio.sleep(1)  # Rate limit launches
```

---

#### 2.3.3 Cleanup Uses Config Timeout Only
**File:** `backend/container_manager.py`  
**Lines:** 169-183

```python
def cleanup_old_containers(self, max_age_seconds: int = None) -> int:
    """Clean up containers older than specified age."""
    max_age_seconds = max_age_seconds or settings.container_timeout
    cutoff_time = datetime.now() - timedelta(seconds=max_age_seconds)
    cleaned = 0

    for container_id, info in list(self.active_containers.items()):
        if info['created_at'] < cutoff_time:
            try:
                self.stop_vm(container_id)
                cleaned += 1
```

**Problem:**
- Uses in-memory `created_at` (lost on restart)
- Should use container creation time from Docker
- No per-user timeout override
- No grace period before cleanup

**Fix Required:**
```python
def cleanup_old_containers(self, max_age_seconds: int = None) -> int:
    """Clean up containers older than specified age."""
    max_age_seconds = max_age_seconds or settings.container_timeout
    cutoff_time = datetime.now() - timedelta(seconds=max_age_seconds)
    cleaned = 0

    # Get actual containers from Docker (not just in-memory)
    try:
        all_containers = self.client.containers.list(
            filters={"label": "arcade.managed=true"},
            all=True
        )
    except:
        return 0
    
    for container in all_containers:
        try:
            # Get container creation time
            container.reload()
            created_at = datetime.fromisoformat(
                container.attrs['Created'].rstrip('Z')
            )
            
            if created_at < cutoff_time:
                # Check if user has extended timeout
                user_id = container.labels.get('arcade.user_id', '')
                user_timeout = self._get_user_timeout(user_id)
                
                actual_cutoff = datetime.now() - timedelta(seconds=user_timeout)
                if created_at < actual_cutoff:
                    self._stop_vm_internal(container)
                    cleaned += 1
        except Exception as e:
            logger.error(f"Failed to cleanup container {container.id}: {e}")
    
    return cleaned
```

---

### 2.4 Low Severity Issues

#### 2.4.1 No Metrics Collection
**File:** `backend/container_manager.py`

**Problem:**
- No Prometheus metrics
- No statsd integration
- No performance tracking
- Can't monitor launch times, failure rates

**Fix Required:**
```python
from prometheus_client import Counter, Histogram, Gauge

# Metrics
vm_launches_total = Counter('arcade_vm_launches_total', 'Total VM launches', ['os_type', 'status'])
vm_launch_duration = Histogram('arcade_vm_launch_duration_seconds', 'VM launch duration')
active_containers_gauge = Gauge('arcade_active_containers', 'Active containers count')
vm_memory_usage = Gauge('arcade_vm_memory_bytes', 'VM memory usage', ['container_id'])

@vm_launch_duration.time()
def launch_vm(self, ...):
    try:
        result = self._launch_vm_internal(...)
        vm_launches_total.labels(os_type=os_type, status='success').inc()
        active_containers_gauge.inc()
        return result
    except Exception as e:
        vm_launches_total.labels(os_type=os_type, status='error').inc()
        raise
```

---

#### 2.4.2 No Container Events
**File:** `backend/container_manager.py`

**Problem:**
- No event emission
- Can't hook into container lifecycle
- No webhooks for external systems

**Fix Required:**
```python
from enum import Enum

class ContainerEvent(Enum):
    LAUNCHED = "launched"
    STOPPED = "stopped"
    SNAPSHOT_CREATED = "snapshot_created"
    ERROR = "error"

def _emit_event(self, event: ContainerEvent, data: dict):
    """Emit container event."""
    # Could integrate with:
    # - Redis pub/sub
    # - Kafka
    # - Webhook
    # - CloudWatch Events
    logger.info(f"Container event: {event.value} - {data}")
```

---

## 3. Configuration Issues

### 3.1 Critical Issues

#### 3.1.1 No Environment-Specific Configs (CRITICAL)
**File:** `backend/config.py`

```python
class Settings(BaseSettings):
    debug: bool = True  # ❌ Default is True!
```

**Problem:**
- Debug mode enabled by default
- Exposes stack traces in production
- Performance overhead
- Security risk

**Fix Required:**
```python
class Settings(BaseSettings):
    environment: str = Field("development", env="ENVIRONMENT")
    debug: bool = Field(default_factory=lambda: os.getenv("DEBUG", "false").lower() == "true")
    
    @validator('debug')
    def validate_debug(cls, v, values):
        # Force debug off in production
        if values.get('environment') == 'production':
            return False
        return v
```

---

#### 3.1.2 Storage Path Relative (CRITICAL)
**File:** `backend/config.py`

```python
storage_path: str = "../vm_images"  # ❌ Relative path!
```

**Problem:**
- Relative to working directory
- Different behavior depending on how app is started
- Breaks in Docker
- Breaks with different entry points

**Fix Required:**
```python
from pathlib import Path

storage_path: str = Field(
    default_factory=lambda: str(Path("/var/lib/arcade/vm_images").resolve())
)

# Or from environment
storage_path: str = Field(
    default="/var/lib/arcade/vm_images",
    env="STORAGE_PATH"
)
```

---

### 3.2 High Severity Issues

#### 3.2.1 No Config Validation
**File:** `backend/config.py`

**Problem:**
- No validation on max_containers (could be 0 or negative)
- No validation on timeouts (could be negative)
- No validation on RAM defaults (could be 0)

**Fix Required:**
```python
class Settings(BaseSettings):
    max_containers: int = Field(10, ge=1, le=100)
    default_ram: int = Field(128, ge=16, le=4096)
    default_cpu_cores: int = Field(1, ge=1, le=16)
    container_timeout: int = Field(3600, ge=60, le=86400)  # 1 min to 24 hours
    cleanup_interval: int = Field(300, ge=60, le=3600)
    
    @validator('cleanup_interval')
    def validate_cleanup_interval(cls, v, values):
        if v >= values.get('container_timeout', 3600):
            raise ValueError('Cleanup interval must be less than container timeout')
        return v
```

---

#### 3.2.2 No Secret Management
**File:** `backend/config.py`

**Problem:**
- No secrets defined (will need for auth)
- No encryption key management
- No database credentials (will need for persistence)

**Fix Required:**
```python
class Settings(BaseSettings):
    # Secrets (from environment or secret manager)
    jwt_secret_key: str = Field(..., env="JWT_SECRET_KEY")
    database_url: str = Field(..., env="DATABASE_URL")
    encryption_key: str = Field(..., env="ENCRYPTION_KEY")
    
    class Config:
        secrets_dir = "/run/secrets"  # Docker secrets
```

---

### 3.3 Medium Severity Issues

#### 3.3.1 No Config Hot-Reload
**File:** `backend/config.py`

**Problem:**
- Config loaded once at startup
- Changes require restart
- No dynamic configuration

**Fix Required:**
```python
# Use a config file watcher
from watchfiles import awatch
import asyncio

class ConfigManager:
    def __init__(self):
        self.settings = Settings()
        asyncio.create_task(self._watch_config())
    
    async def _watch_config(self):
        async for changes in awatch('/etc/arcade/config.yaml'):
            self.settings = Settings.load_from_file('/etc/arcade/config.yaml')
            logger.info("Configuration reloaded")
```

---

## 4. Emulator Container Issues

### 4.1 Critical Issues

#### 4.1.1 Dockerfiles Missing (CRITICAL)
**Files Referenced But Not Found:**
- `emulator-containers/dos/Dockerfile`
- `emulator-containers/windows95/Dockerfile`
- `emulator-containers/linux/Dockerfile`
- `backend/Dockerfile`

**Problem:**
- Project cannot be built
- build.sh will fail immediately
- Documentation claims "complete" but core files missing

**Fix Required:**
Create all Dockerfiles (see Production Roadmap for examples)

---

#### 4.1.2 No VNC Password (CRITICAL)
**File:** `emulator-containers/*/supervisord.conf`

```ini
[program:websockify]
command=/usr/bin/websockify --web=/usr/share/novnc/ --heartbeat=30 6080 localhost:5900
```

**Problem:**
- No password on VNC
- Anyone who knows port can connect
- No authentication between user and VM
- User could connect to another user's VM

**Fix Required:**
```ini
# Generate password per container
[program:websockify]
command=/usr/bin/websockify --web=/usr/share/novnc/ --heartbeat=30 --password=$(VNC_PASSWORD) 6080 localhost:5900
```

```python
# In container_manager.py, pass password as env var
environment={
    ...
    'VNC_PASSWORD': secrets.token_urlsafe(16)
}
```

---

#### 4.1.3 QEMU Running as Root (CRITICAL)
**File:** `emulator-containers/*/supervisord.conf`

**Problem:**
- supervisord runs as root (PID 1)
- QEMU runs as root
- If QEMU exploited, attacker has root in container
- Container escape could give host root

**Fix Required:**
```dockerfile
# In Dockerfile
RUN useradd -m -u 1000 qemu
USER qemu
```

```ini
# In supervisord.conf
[program:qemu]
user=qemu
```

---

#### 4.1.4 No Resource Limits in Containers (CRITICAL)
**File:** `emulator-containers/*/Dockerfile` (missing)

**Problem:**
- No Docker resource limits
- QEMU could consume all CPU
- No memory limits at container level
- No PID limits (fork bomb possible)

**Fix Required:**
```dockerfile
# In Dockerfile
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD pgrep -x qemu-system-i386 || exit 1

# In docker-compose.yml or container run
ulimits:
  nofile:
    soft: 1024
    hard: 2048
  nproc:
    soft: 100
    hard: 200
```

---

#### 4.1.5 No Disk Image Verification (CRITICAL)
**File:** `emulator-containers/*/start-vm.sh`

```bash
if [ ! -f "$DISK_IMAGE" ]; then
    echo "Creating blank disk image at $DISK_IMAGE"
    qemu-img create -f qcow2 "$DISK_IMAGE" 512M
fi
```

**Problem:**
- Creates blank disk silently
- User expects pre-installed OS
- No validation of existing image
- Corrupt image would fail silently

**Fix Required:**
```bash
#!/bin/bash
set -e

DISK_IMAGE="${DISK_IMAGE:-/opt/vm/images/dos.img}"
REQUIRED_SIZE_MB=512

if [ ! -f "$DISK_IMAGE" ]; then
    echo "Creating blank disk image at $DISK_IMAGE"
    qemu-img create -f qcow2 "$DISK_IMAGE" "${REQUIRED_SIZE_MB}M"
    echo "WARNING: Blank disk created - OS installation required"
else
    # Verify image is valid
    if ! qemu-img check "$DISK_IMAGE" > /dev/null 2>&1; then
        echo "ERROR: Disk image is corrupt"
        exit 1
    fi
    
    # Verify size
    ACTUAL_SIZE=$(qemu-img info "$DISK_IMAGE" | grep "virtual size" | awk '{print $3}')
    if [ "$ACTUAL_SIZE" != "${REQUIRED_SIZE_MB}M" ]; then
        echo "WARNING: Disk size mismatch (expected ${REQUIRED_SIZE_MB}M, got $ACTUAL_SIZE)"
    fi
fi

# Verify QEMU can read the image
if ! qemu-system-i386 -hda "$DISK_IMAGE" -nographic -m 32 -timeout 5 2>&1 | head -1 | grep -q "Could not"; then
    echo "ERROR: QEMU cannot read disk image"
    exit 1
fi
```

---

### 4.2 High Severity Issues

#### 4.2.1 No QEMU Security Options
**File:** `emulator-containers/*/start-vm.sh`

**Problem:**
- No seccomp filtering
- No AppArmor profile
- No capability dropping
- QEMU has full system access

**Fix Required:**
```bash
# Add security options to QEMU command
exec qemu-system-i386 \
    ...
    -sandbox on,obsolete=deny,elevateprivileges=deny,spawn=deny \
    -overcommit mem-lock=on \
    -rtc driftfix=slew
```

---

#### 4.2.2 No Logging Configuration
**File:** `emulator-containers/*/supervisord.conf`

**Problem:**
- Logs go to files but no rotation
- No structured logging
- No log aggregation
- Logs could fill disk

**Fix Required:**
```ini
[program:qemu]
command=/opt/vm/start-vm.sh
stdout_logfile=/var/log/supervisor/qemu.log
stderr_logfile=/var/log/supervisor/qemu_error.log
stdout_logfile_maxbytes=10MB
stderr_logfile_maxbytes=10MB
stdout_logfile_backups=5
stderr_logfile_backups=5
```

---

#### 4.2.3 No Network Isolation
**File:** `emulator-containers/*/start-vm.sh`

```bash
-device ne2k_pci,netdev=net0 \
-netdev user,id=net0
```

**Problem:**
- User-mode networking allows outbound access
- VMs could reach host network
- Could be used for lateral movement
- No network policies

**Fix Required:**
```bash
# Option 1: Disable networking entirely
# (Remove -netdev and -device options)

# Option 2: Restrict to host-only
-netdev tap,id=net0,ifname=tap0,script=no,downscript=no

# Option 3: Use isolated bridge network
-netdev bridge,id=net0,br=arcade-br0
```

---

#### 4.2.4 No Startup Timeout
**File:** `emulator-containers/*/start-vm.sh`

**Problem:**
- QEMU runs forever
- No timeout for boot failures
- Stuck VM consumes resources indefinitely

**Fix Required:**
```bash
# Add watchdog
exec timeout 3600 qemu-system-i386 \
    ... \
    -watchdog i6300esb,action=poweroff
```

---

### 4.3 Medium Severity Issues

#### 4.3.1 No VGA Memory Limit
**File:** `emulator-containers/dos/start-vm.sh`

```bash
-device cirrus-vga
```

**Problem:**
- No vgamem_mb specified
- Default could be large
- Memory waste

**Fix Required:**
```bash
-device cirrus-vga,vgamem_mb=4
```

---

#### 4.3.2 No Keyboard Layout Config
**File:** `emulator-containers/*/start-vm.sh`

```bash
-k en-us
```

**Problem:**
- Hardcoded to US layout
- No user preference
- International users affected

**Fix Required:**
```bash
-k ${KEYBOARD_LAYOUT:-en-us}
```

---

#### 4.3.3 No Boot Timeout
**File:** `emulator-containers/*/start-vm.sh`

**Problem:**
- No timeout on boot
- Stuck boot blocks forever

**Fix Required:**
```bash
-timeout 300  # 5 minute boot timeout
```

---

### 4.4 Low Severity Issues

#### 4.4.1 No Display Optimization
**File:** `emulator-containers/*/start-vm.sh`

**Problem:**
- No display optimization settings
- No frame skipping
- No adaptive refresh

**Fix Required:**
```bash
-vnc $VNC_DISPLAY,share=forcing,lossy
```

---

## 5. Frontend Issues

### 5.1 Critical Issues

#### 5.1.1 API URL Hardcoded (CRITICAL)
**File:** `frontend/app.js`  
**Line:** 7

```javascript
const API_BASE_URL = 'http://localhost:8000';
```

**Problem:**
- Won't work in production
- Won't work from remote clients
- No environment configuration
- CORS issues when deployed

**Fix Required:**
```javascript
// Use relative URL or environment variable
const API_BASE_URL = window.location.origin + '/api';
// Or
const API_BASE_URL = process.env.API_URL || 'http://localhost:8000';
```

---

#### 5.1.2 No Input Sanitization (CRITICAL)
**File:** `frontend/app.js`  
**Lines:** 45-50

```javascript
async function launchVM() {
    const osType = osSelect.value;
    const userId = userIdInput.value.trim();
    const ram = parseInt(ramSelect.value);
    const cpuCores = parseInt(cpuSelect.value);
```

**Problem:**
- No client-side validation
- No length check on user ID
- No XSS prevention
- Relies entirely on backend validation

**Fix Required:**
```javascript
function validateUserId(userId) {
    if (!userId || userId.length < 3 || userId.length > 50) {
        return false;
    }
    return /^[a-zA-Z0-9_-]+$/.test(userId);
}

async function launchVM() {
    const userId = userIdInput.value.trim();
    
    if (!validateUserId(userId)) {
        showStatus('User ID must be 3-50 alphanumeric characters', 'error');
        return;
    }
    ...
}
```

---

### 5.2 High Severity Issues

#### 5.2.1 No CSRF Protection
**File:** `frontend/app.js`

**Problem:**
- No CSRF tokens
- Any site could trigger API calls
- State-changing operations unprotected

**Fix Required:**
```javascript
// Get CSRF token from cookie or meta tag
const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;

async function launchVM() {
    const response = await fetch(`${API_BASE_URL}/launch`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRF-Token': csrfToken
        },
        ...
    });
}
```

---

#### 5.2.2 No Connection Retry Logic
**File:** `frontend/app.js`  
**Lines:** 253-280

```javascript
function connectToVNC(port) {
    try {
        if (rfbConnection) {
            rfbConnection.disconnect();
        }
        
        const vncUrl = `ws://${window.location.hostname}:${port}`;
        rfbConnection = new RFB(vncContainer, vncUrl, {...});
        ...
    } catch (error) {
        console.error('VNC connection error:', error);
        showStatus(`❌ VNC connection failed: ${error.message}`, 'error');
    }
}
```

**Problem:**
- Single attempt only
- No retry on transient failure
- No exponential backoff
- User must manually retry

**Fix Required:**
```javascript
async function connectToVNC(port, maxRetries = 3) {
    for (let attempt = 1; attempt <= maxRetries; attempt++) {
        try {
            if (rfbConnection) {
                rfbConnection.disconnect();
            }
            
            const vncUrl = `ws://${window.location.hostname}:${port}`;
            
            rfbConnection = new RFB(vncContainer, vncUrl, {
                credentials: { password: '' },
                shared: true
            });
            
            // Wait for connection with timeout
            await new Promise((resolve, reject) => {
                const timeout = setTimeout(() => {
                    reject(new Error('Connection timeout'));
                }, 10000);
                
                rfbConnection.addEventListener('connect', () => {
                    clearTimeout(timeout);
                    resolve();
                });
                
                rfbConnection.addEventListener('disconnect', (e) => {
                    clearTimeout(timeout);
                    if (attempt < maxRetries) {
                        reject(new Error('Disconnected, will retry'));
                    } else {
                        reject(new Error('Connection failed'));
                    }
                });
            });
            
            return; // Success
            
        } catch (error) {
            console.error(`VNC connection attempt ${attempt} failed:`, error);
            if (attempt === maxRetries) {
                showStatus(`❌ VNC connection failed after ${maxRetries} attempts: ${error.message}`, 'error');
                throw error;
            }
            // Wait before retry (exponential backoff)
            await new Promise(resolve => setTimeout(resolve, Math.pow(2, attempt) * 1000));
        }
    }
}
```

---

#### 5.2.3 No Error Boundaries
**File:** `frontend/app.js`

**Problem:**
- Single error can break entire UI
- No global error handler
- No graceful degradation

**Fix Required:**
```javascript
window.addEventListener('error', (event) => {
    console.error('Global error:', event.error);
    showStatus('An unexpected error occurred. Please refresh the page.', 'error');
    event.preventDefault();
});

window.addEventListener('unhandledrejection', (event) => {
    console.error('Unhandled promise rejection:', event.reason);
    event.preventDefault();
});
```

---

#### 5.2.4 VNC Password Prompt Insecure
**File:** `frontend/app.js`  
**Lines:** 271-275

```javascript
rfbConnection.addEventListener('credentialsrequired', () => {
    console.log('VNC credentials required');
    const password = prompt('VNC Password:');
    rfbConnection.sendCredentials({ password: password });
});
```

**Problem:**
- Uses browser prompt (no styling)
- Password visible in prompt
- No password strength check
- No rate limiting on attempts

**Fix Required:**
```javascript
rfbConnection.addEventListener('credentialsrequired', () => {
    // Show custom modal instead of prompt
    showPasswordModal((password) => {
        if (password) {
            rfbConnection.sendCredentials({ password: password });
        } else {
            showStatus('Password required for VNC connection', 'error');
        }
    });
});

function showPasswordModal(callback) {
    const modal = document.createElement('div');
    modal.className = 'modal';
    modal.innerHTML = `
        <div class="modal-content">
            <h3>VNC Password Required</h3>
            <input type="password" id="vnc-password" placeholder="Enter password">
            <button id="vnc-password-submit">Connect</button>
            <button id="vnc-password-cancel">Cancel</button>
        </div>
    `;
    document.body.appendChild(modal);
    
    document.getElementById('vnc-password-submit').onclick = () => {
        const password = document.getElementById('vnc-password').value;
        document.body.removeChild(modal);
        callback(password);
    };
    
    document.getElementById('vnc-password-cancel').onclick = () => {
        document.body.removeChild(modal);
        callback(null);
    };
}
```

---

### 5.3 Medium Severity Issues

#### 5.3.1 No Loading States
**File:** `frontend/app.js`

**Problem:**
- Buttons don't show loading state consistently
- User can click multiple times
- No progress indication

**Fix Required:**
```javascript
function setButtonLoading(button, loading, text = '') {
    button.disabled = loading;
    if (loading) {
        button.dataset.originalText = button.textContent;
        button.textContent = text || 'Loading...';
        button.classList.add('loading');
    } else {
        button.textContent = button.dataset.originalText || text;
        button.classList.remove('loading');
    }
}

async function launchVM() {
    setButtonLoading(launchBtn, true, '🚀 Launching...');
    try {
        // ... launch logic
    } finally {
        setButtonLoading(launchBtn, false);
    }
}
```

---

#### 5.3.2 No Session Persistence
**File:** `frontend/app.js`

**Problem:**
- Refresh loses all state
- User must relaunch VMs
- No localStorage persistence

**Fix Required:**
```javascript
// Save state to localStorage
function saveSession(data) {
    localStorage.setItem('arcade_session', JSON.stringify(data));
}

// Restore on load
function restoreSession() {
    const session = localStorage.getItem('arcade_session');
    if (session) {
        const data = JSON.parse(session);
        // Restore container info
        currentContainer = data.currentContainer;
        // Reconnect to VNC
        if (data.vncPort) {
            connectToVNC(data.vncPort);
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    restoreSession();
    refreshContainers();
});
```

---

#### 5.3.3 No Keyboard Shortcuts
**File:** `frontend/app.js`

**Problem:**
- No keyboard shortcuts
- Power users slowed down
- Accessibility affected

**Fix Required:**
```javascript
document.addEventListener('keydown', (e) => {
    // Ctrl+L = Launch VM
    if (e.ctrlKey && e.key === 'l') {
        e.preventDefault();
        launchVM();
    }
    // Ctrl+S = Stop VM
    if (e.ctrlKey && e.key === 's') {
        e.preventDefault();
        if (currentContainer) stopVM();
    }
    // Ctrl+R = Refresh
    if (e.ctrlKey && e.key === 'r') {
        e.preventDefault();
        refreshContainers();
    }
    // F11 = Fullscreen
    if (e.key === 'F11') {
        e.preventDefault();
        toggleFullscreen();
    }
});
```

---

### 5.4 Low Severity Issues

#### 5.4.1 No Dark Mode Toggle
**File:** `frontend/styles.css`

**Problem:**
- Only dark theme
- No user preference
- Accessibility issue for some users

---

#### 5.4.2 No Mobile Optimization
**File:** `frontend/styles.css`

**Problem:**
- Minimal responsive design
- VNC display not optimized for mobile
- Touch events not handled

---

#### 5.4.3 No Accessibility Features
**File:** `frontend/index.html`

**Problem:**
- No ARIA labels
- No screen reader support
- No keyboard navigation hints

---

#### 5.4.4 No Favicon
**File:** `frontend/index.html`

**Problem:**
- No favicon defined
- Browser shows default icon

---

## 6. Infrastructure & Orchestration

### 6.1 Critical Issues

#### 6.1.1 docker-compose.yml Missing (CRITICAL)
**File Referenced But Not Found:**
- `docker-compose.yml`
- `docker-compose.prod.yml`

**Problem:**
- Cannot orchestrate services
- build.sh references it but doesn't exist
- Project cannot be deployed

**Fix Required:**
Create comprehensive docker-compose.yml (see Production Roadmap)

---

#### 6.1.2 No Health Checks in Compose (CRITICAL)
**File:** Missing

**Problem:**
- Services start in wrong order
- Backend starts before Docker socket available
- Frontend starts before backend ready

**Fix Required:**
```yaml
services:
  backend:
    build: ./backend
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
  
  frontend:
    build: ./frontend
    depends_on:
      backend:
        condition: service_healthy
```

---

#### 6.1.3 No Network Definition (CRITICAL)
**File:** Missing

**Problem:**
- Services on default network
- No isolation
- No network policies

**Fix Required:**
```yaml
networks:
  arcade-network:
    driver: bridge
    ipam:
      config:
        - subnet: 172.28.0.0/16
  
  arcade-internal:
    driver: bridge
    internal: true  # No external access
```

---

#### 6.1.4 No Volume Persistence Strategy (CRITICAL)
**File:** Missing

**Problem:**
- vm_images not persisted properly
- Named volumes not defined
- Data loss on container removal

**Fix Required:**
```yaml
volumes:
  vm_images:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /var/lib/arcade/vm_images
  
  backend_logs:
    driver: local
```

---

### 6.2 High Severity Issues

#### 6.2.1 No Restart Policies
**File:** Missing (docker-compose.yml)

**Problem:**
- Services don't auto-restart
- No failure recovery
- Manual intervention required

**Fix Required:**
```yaml
services:
  backend:
    restart: unless-stopped
  
  frontend:
    restart: unless-stopped
```

---

#### 6.2.2 No Resource Limits in Compose
**File:** Missing

**Problem:**
- Backend can consume all resources
- No CPU limits
- No memory limits

**Fix Required:**
```yaml
services:
  backend:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 512M
        reservations:
          cpus: '0.5'
          memory: 128M
```

---

#### 6.2.3 No Logging Configuration
**File:** Missing

**Problem:**
- Default logging (json-file)
- No log rotation
- Logs can fill disk

**Fix Required:**
```yaml
services:
  backend:
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
        compress: "true"
```

---

#### 6.2.4 No Backup Strategy
**File:** Referenced in docs but not implemented

**Problem:**
- No automated backups
- User data at risk
- No disaster recovery

**Fix Required:**
```yaml
services:
  backup:
    image: alpine
    volumes:
      - vm_images:/data
      - ./backups:/backups
    command: >
      sh -c "while true; do
        tar -czf /backups/vm_images_\$$(date +%Y%m%d_%H%M%S).tar.gz /data;
        find /backups -mtime +7 -delete;
        sleep 86400;
      done"
```

---

### 6.3 Medium Severity Issues

#### 6.3.1 No Monitoring Stack
**File:** monitor.sh exists but basic

**Problem:**
- No Prometheus
- No Grafana
- No alerting
- Manual monitoring only

**Fix Required:**
Add Prometheus, Grafana, Alertmanager to compose

---

#### 6.3.2 No Log Aggregation
**File:** Missing

**Problem:**
- Logs scattered across containers
- No centralized logging
- No log search

**Fix Required:**
Add ELK stack or Loki to compose

---

#### 6.3.3 No Load Balancer
**File:** nginx.conf exists but basic

**Problem:**
- Single backend only
- No high availability
- No load distribution

---

### 6.4 Low Severity Issues

#### 6.4.1 No Docker Build Context Optimization
**File:** Missing .dockerignore

**Problem:**
- Large build contexts
- Slow builds
- Unnecessary files in images

---

#### 6.4.2 No Multi-Stage Builds
**File:** Missing Dockerfiles

**Problem:**
- Large image sizes
- Build dependencies in production

---

## 7. Security Vulnerabilities

### 7.1 Critical Issues

#### 7.1.1 No Authentication System (CRITICAL)
**Entire Codebase**

**Problem:**
- Zero authentication
- Anyone can launch VMs
- Anyone can stop anyone's VMs
- No user isolation
- No authorization checks

**Fix Required:**
```python
# Add JWT authentication
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt

security = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret_key,
            algorithms=["HS256"]
        )
        return payload
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials"
        )

@app.post("/launch")
async def launch_vm(
    request: LaunchVMRequest,
    current_user: dict = Depends(get_current_user)
):
    # Verify user can launch
    request.user_id = current_user['sub']  # Force user's own ID
    ...
```

---

#### 7.1.2 No Authorization (CRITICAL)
**Entire Codebase**

**Problem:**
- User A can stop User B's VM
- User A can snapshot User B's VM
- No ownership verification

**Fix Required:**
```python
def verify_ownership(container_id: str, user_id: str) -> bool:
    """Verify user owns the container."""
    container_info = container_manager.active_containers.get(container_id)
    if not container_info:
        return False
    return container_info['user_id'] == user_id

@app.post("/stop/{container_id}")
async def stop_vm(
    container_id: str,
    current_user: dict = Depends(get_current_user)
):
    if not verify_ownership(container_id, current_user['sub']):
        raise HTTPException(
            status_code=403,
            detail="Not authorized to stop this container"
        )
    ...
```

---

#### 7.1.3 No HTTPS/TLS (CRITICAL)
**Entire Infrastructure**

**Problem:**
- All traffic unencrypted
- VNC streams unencrypted
- Credentials sent in plaintext
- Man-in-the-middle possible

**Fix Required:**
```yaml
# Add reverse proxy with TLS
services:
  traefik:
    image: traefik:v2.10
    command:
      - "--providers.docker"
      - "--entrypoints.web.address=:80"
      - "--entrypoints.websecure.address=:443"
      - "--certificatesresolvers.letsencrypt.acme.tlschallenge=true"
      - "--certificatesresolvers.letsencrypt.acme.email=admin@example.com"
      - "--certificatesresolvers.letsencrypt.acme.storage=/letsencrypt/acme.json"
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - ./letsencrypt:/letsencrypt
```

---

#### 7.1.4 No Input Sanitization Anywhere (CRITICAL)
**Multiple Files**

**Problem:**
- User input used directly in commands
- Command injection possible
- Path traversal possible
- SQL injection possible (when DB added)

**Fix Required:**
See sections 1.1.1, 2.1.4, 5.1.2

---

#### 7.1.5 No Security Headers (CRITICAL)
**File:** `frontend/index.html`, `nginx.conf`

**Problem:**
- No CSP (Content Security Policy)
- No X-Frame-Options
- No X-Content-Type-Options
- No HSTS

**Fix Required:**
```nginx
# In nginx.conf
add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self' ws:;";
add_header X-Frame-Options "SAMEORIGIN";
add_header X-Content-Type-Options "nosniff";
add_header X-XSS-Protection "1; mode=block";
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains";
```

---

### 7.2 High Severity Issues

#### 7.2.1 No Rate Limiting
**File:** `backend/main.py`

**Problem:**
- API can be flooded
- Resource exhaustion
- DoS vector

**Fix Required:**
See section 1.3.2

---

#### 7.2.2 No Audit Logging
**File:** Missing

**Problem:**
- No security event logging
- No forensic capability
- No compliance

**Fix Required:**
See section 1.3.3

---

#### 7.2.3 Container Escape Risk
**File:** `emulator-containers/*/start-vm.sh`

**Problem:**
- QEMU with full privileges
- Host volumes mounted RW
- Could access host filesystem

**Fix Required:**
```yaml
# In docker-compose.yml
services:
  dos-vm:
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
    read_only: true
    tmpfs:
      - /tmp
```

---

#### 7.2.4 No Secret Rotation
**File:** Missing

**Problem:**
- Secrets (when added) won't rotate
- No key management
- Long-lived credentials

---

### 7.3 Medium Severity Issues

#### 7.3.1 No Security Scanning
**File:** Missing

**Problem:**
- No Trivy scanning
- No Clair scanning
- Vulnerable base images

**Fix Required:**
```yaml
# In CI/CD pipeline
- name: Scan for vulnerabilities
  run: |
    docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy image arcade-dos:latest
```

---

#### 7.3.2 No Dependency Updates
**File:** `backend/requirements.txt`

**Problem:**
- Pinned versions may have vulnerabilities
- No Dependabot
- No automated updates

---

#### 7.3.3 No Penetration Testing
**File:** N/A

**Problem:**
- No security testing
- Unknown vulnerabilities

---

### 7.4 Low Severity Issues

#### 7.4.1 No Security Documentation
**File:** Missing

**Problem:**
- No security policy
- No vulnerability disclosure process

---

## 8. Missing Files & Components

### 8.1 Critical Missing Files

| File | Purpose | Impact |
|------|---------|--------|
| `docker-compose.yml` | Service orchestration | Cannot deploy |
| `backend/Dockerfile` | Backend container | Cannot build |
| `emulator-containers/dos/Dockerfile` | DOS emulator | Cannot build |
| `emulator-containers/windows95/Dockerfile` | Win95 emulator | Cannot build |
| `emulator-containers/linux/Dockerfile` | Linux emulator | Cannot build |
| `.env.example` | Environment template | Cannot configure |

### 8.2 High Priority Missing Files

| File | Purpose |
|------|---------|
| `docker-compose.prod.yml` | Production configuration |
| `backend/.env` | Backend environment |
| `.dockerignore` | Build optimization |
| `requirements-dev.txt` | Development dependencies |
| `pytest.ini` | Test configuration |
| `Makefile` | Build automation |

### 8.3 Medium Priority Missing Files

| File | Purpose |
|------|---------|
| `k8s/deployment.yaml` | Kubernetes manifests |
| `helm/` | Helm charts |
| `terraform/` | Infrastructure as code |
| `scripts/deploy.sh` | Deployment script |
| `scripts/backup.sh` | Backup script |

---

## 9. Documentation Gaps

### 9.1 High Severity

#### 9.1.1 No Security Documentation
**Problem:**
- No security policy
- No hardening guide
- No compliance information

---

#### 9.1.2 No Disaster Recovery Plan
**Problem:**
- No backup/restore procedures
- No failover documentation
- No RTO/RPO defined

---

#### 9.1.3 No Runbooks
**Problem:**
- No operational procedures
- No troubleshooting guides
- No escalation paths

---

### 9.2 Medium Severity

#### 9.2.1 No API Changelog
**Problem:**
- No versioning documentation
- No deprecation policy

---

#### 9.2.2 No Performance Benchmarks
**Problem:**
- No baseline metrics
- No scaling guidance

---

#### 9.2.3 No Architecture Decision Records
**Problem:**
- No documentation of why choices made
- No alternatives considered

---

## 10. Production Roadmap

### Phase 1: Critical Fixes (Week 1-2)

#### 10.1.1 Create Missing Files
```bash
# Priority 1: Core infrastructure
- docker-compose.yml
- backend/Dockerfile
- emulator-containers/dos/Dockerfile
- emulator-containers/windows95/Dockerfile
- emulator-containers/linux/Dockerfile
- .env.example
```

#### 10.1.2 Add Authentication
- Implement JWT authentication
- Add user registration/login endpoints
- Add authorization middleware
- Update all endpoints to require auth

#### 10.1.3 Fix Security Vulnerabilities
- Add input validation everywhere
- Add CORS restrictions
- Add security headers
- Add VNC passwords

#### 10.1.4 Fix State Management
- Add container labels
- Add state reconciliation
- Add persistent state storage

---

### Phase 2: High Priority (Week 3-4)

#### 10.2.1 Add Monitoring
- Prometheus integration
- Grafana dashboards
- Alert rules
- Health check improvements

#### 10.2.2 Add Logging
- Structured logging
- Log aggregation
- Log rotation
- Audit logging

#### 10.2.3 Add Rate Limiting
- Per-endpoint limits
- Per-user limits
- Global limits

#### 10.2.4 Add Error Handling
- Retry logic
- Circuit breakers
- Graceful degradation

---

### Phase 3: Medium Priority (Week 5-6)

#### 10.3.1 Add Backup System
- Automated backups
- Backup verification
- Restore procedures

#### 10.3.2 Add CI/CD
- GitHub Actions
- Automated testing
- Automated deployment
- Security scanning

#### 10.3.3 Add Documentation
- Security policy
- Runbooks
- Disaster recovery plan
- API changelog

---

### Phase 4: Production Hardening (Week 7-8)

#### 10.4.1 Performance Optimization
- Query optimization
- Caching layer
- Connection pooling
- Resource tuning

#### 10.4.2 Security Hardening
- Penetration testing
- Security audit
- Vulnerability scanning
- Compliance review

#### 10.4.3 Load Testing
- Stress testing
- Soak testing
- Spike testing
- Performance baseline

---

## Appendix A: Example Dockerfiles

### A.1 Backend Dockerfile

```dockerfile
# backend/Dockerfile
FROM python:3.11-slim-bookworm

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    docker.io \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Create non-root user
RUN useradd -m -u 1000 arcade && chown -R arcade:arcade /app
USER arcade

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### A.2 DOS Emulator Dockerfile

```dockerfile
# emulator-containers/dos/Dockerfile
FROM debian:bookworm-slim

WORKDIR /opt/vm

# Install dependencies
RUN apt-get update && apt-get install -y \
    qemu-system-x86 \
    websockify \
    novnc \
    supervisor \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 1000 qemu

# Copy configuration
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY start-vm.sh /opt/vm/start-vm.sh
RUN chmod +x /opt/vm/start-vm.sh

# Create directories
RUN mkdir -p /opt/vm/images /var/log/supervisor \
    && chown -R qemu:qemu /opt/vm /var/log/supervisor

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD pgrep -x qemu-system-i386 || exit 1

EXPOSE 6080

USER qemu

CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]
```

---

## Appendix B: Example docker-compose.yml

```yaml
version: '3.8'

services:
  backend:
    build: ./backend
    container_name: arcade-backend
    restart: unless-stopped
    ports:
      - "8000:8000"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - vm_images:/var/lib/arcade/vm_images
      - backend_logs:/var/log/arcade
    environment:
      - ENVIRONMENT=production
      - MAX_CONTAINERS=10
      - STORAGE_PATH=/var/lib/arcade/vm_images
      - JWT_SECRET_KEY=${JWT_SECRET_KEY:?JWT secret key required}
    env_file:
      - ./backend/.env
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
    networks:
      - arcade-network
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 512M

  frontend:
    build: ./frontend
    container_name: arcade-frontend
    restart: unless-stopped
    ports:
      - "3000:80"
    depends_on:
      backend:
        condition: service_healthy
    networks:
      - arcade-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost/"]
      interval: 10s
      timeout: 5s
      retries: 3

  prometheus:
    image: prom/prometheus:latest
    container_name: arcade-prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
      - prometheus_data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
    ports:
      - "9090:9090"
    networks:
      - arcade-network

  grafana:
    image: grafana/grafana:latest
    container_name: arcade-grafana
    volumes:
      - grafana_data:/var/lib/grafana
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_PASSWORD:-admin}
    ports:
      - "3001:3000"
    depends_on:
      - prometheus
    networks:
      - arcade-network

volumes:
  vm_images:
    driver: local
  backend_logs:
    driver: local
  prometheus_data:
    driver: local
  grafana_data:
    driver: local

networks:
  arcade-network:
    driver: bridge
```

---

## Conclusion

This assessment identified **98 issues** across the arcAdE codebase, including **24 critical issues** that must be resolved before production deployment. The project, while demonstrating a solid architectural foundation, is **NOT production ready** in its current state.

### Immediate Actions Required:

1. **Create all missing Dockerfiles and docker-compose.yml**
2. **Implement authentication and authorization**
3. **Add input validation and sanitization**
4. **Fix container state management**
5. **Add VNC password protection**
6. **Implement proper error handling**
7. **Add security headers and HTTPS**
8. **Create comprehensive monitoring**

### Estimated Effort:

- **Critical fixes:** 2 weeks
- **High priority:** 2 weeks
- **Medium priority:** 2 weeks
- **Production hardening:** 2 weeks
- **Total:** 8 weeks minimum

---

**Document Status:** Complete  
**Next Review:** After Phase 1 completion  
**Approved By:** [Pending]
