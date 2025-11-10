"""
arcAdE - Containerized Retro Computing Emulator Farm
FastAPI Orchestrator Backend
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import logging
import asyncio
from datetime import datetime

from container_manager import container_manager
from config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="arcAdE API",
    description="Containerized Retro Computing Emulator Farm Orchestrator",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic models
class LaunchVMRequest(BaseModel):
    """Request model for launching a VM."""
    os_type: str
    user_id: str
    ram: Optional[int] = None
    cpu_cores: Optional[int] = None


class LaunchVMResponse(BaseModel):
    """Response model for VM launch."""
    container_id: str
    container_name: str
    os_type: str
    vnc_url: str
    vnc_port: int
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
    snapshot_name: str


# Background task for cleanup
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


@app.on_event("startup")
async def startup_event():
    """Start background tasks on application startup."""
    logger.info("Starting arcAdE orchestrator...")
    logger.info(f"Max containers: {settings.max_containers}")
    logger.info(f"Storage path: {settings.storage_path}")
    
    # Start cleanup task
    asyncio.create_task(periodic_cleanup())
    
    logger.info("arcAdE orchestrator started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Clean up on shutdown."""
    logger.info("Shutting down arcAdE orchestrator...")
    # Optionally stop all containers
    # for container_info in container_manager.list_active_containers():
    #     container_manager.stop_vm(container_info['container_id'])


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "arcAdE API",
        "version": "1.0.0",
        "description": "Containerized Retro Computing Emulator Farm",
        "endpoints": {
            "launch": "POST /launch - Launch a new VM",
            "stop": "POST /stop/{container_id} - Stop a VM",
            "status": "GET /status/{container_id} - Get VM status",
            "list": "GET /list - List all active VMs",
            "snapshot": "POST /snapshot/{container_id} - Create snapshot",
            "health": "GET /health - Health check"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    active_containers = len(container_manager.active_containers)
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "active_containers": active_containers,
        "max_containers": settings.max_containers
    }


@app.post("/launch", response_model=LaunchVMResponse)
async def launch_vm(request: LaunchVMRequest):
    """
    Launch a new VM container.
    
    **Supported OS types:**
    - dos
    - windows95
    - linux
    """
    try:
        logger.info(f"Launch request: {request.os_type} for user {request.user_id}")
        
        result = container_manager.launch_vm(
            os_type=request.os_type,
            user_id=request.user_id,
            ram=request.ram,
            cpu_cores=request.cpu_cores
        )
        
        return LaunchVMResponse(**result)
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Launch failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to launch VM: {str(e)}")


@app.post("/stop/{container_id}")
async def stop_vm(container_id: str):
    """Stop and remove a VM container."""
    try:
        logger.info(f"Stop request for container: {container_id}")
        
        success = container_manager.stop_vm(container_id)
        
        if success:
            return {"status": "stopped", "container_id": container_id}
        else:
            raise HTTPException(status_code=404, detail="Container not found")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Stop failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to stop VM: {str(e)}")


@app.get("/status/{container_id}", response_model=ContainerStatusResponse)
async def get_status(container_id: str):
    """Get status of a specific VM container."""
    try:
        status = container_manager.get_container_status(container_id)
        
        if not status:
            raise HTTPException(status_code=404, detail="Container not found")
        
        return ContainerStatusResponse(**status)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Status check failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")


@app.get("/list")
async def list_containers():
    """List all active VM containers."""
    try:
        containers = container_manager.list_active_containers()
        
        return {
            "active_containers": len(containers),
            "max_containers": settings.max_containers,
            "containers": containers
        }
        
    except Exception as e:
        logger.error(f"List failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to list containers: {str(e)}")


@app.post("/snapshot/{container_id}")
async def create_snapshot(container_id: str, request: SnapshotRequest):
    """Create a snapshot of the VM disk."""
    try:
        logger.info(f"Snapshot request for container {container_id}: {request.snapshot_name}")
        
        success = container_manager.create_snapshot(container_id, request.snapshot_name)
        
        if success:
            return {
                "status": "success",
                "container_id": container_id,
                "snapshot_name": request.snapshot_name
            }
        else:
            raise HTTPException(status_code=500, detail="Snapshot creation failed")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Snapshot failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create snapshot: {str(e)}")


@app.post("/cleanup")
async def manual_cleanup(max_age_seconds: Optional[int] = None):
    """Manually trigger cleanup of old containers."""
    try:
        cleaned = container_manager.cleanup_old_containers(max_age_seconds)
        
        return {
            "status": "success",
            "cleaned_containers": cleaned
        }
        
    except Exception as e:
        logger.error(f"Cleanup failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to cleanup: {str(e)}")


# Run the application
if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level="info"
    )
