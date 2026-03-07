"""
Docker container lifecycle management for arcAdE.
Production-ready implementation with state reconciliation, labels, and proper error handling.
"""
import docker
import docker.errors
import os
import re
import logging
import socket
import time
import secrets
from typing import Dict, Optional, List, Tuple
from datetime import datetime, timedelta
from pathlib import Path
from dataclasses import dataclass, asdict
from enum import Enum

from config import settings

logger = logging.getLogger(__name__)


# ==============================================================================
# Exceptions
# ==============================================================================
class ContainerError(Exception):
    """Base exception for container errors."""
    pass


class ContainerNotFoundError(ContainerError):
    """Container not found."""
    pass


class ResourceExhaustedError(ContainerError):
    """System resources exhausted."""
    pass


class InvalidOSTypeError(ContainerError):
    """Invalid OS type specified."""
    pass


class ContainerLimitReachedError(ContainerError):
    """Maximum container limit reached."""
    pass


class PortAssignmentError(ContainerError):
    """Failed to assign port."""
    pass


# ==============================================================================
# Data Classes
# ==============================================================================
class ContainerStatus(Enum):
    """Container status enumeration."""
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    CREATED = "created"
    EXITED = "exited"
    DEAD = "dead"


@dataclass
class ContainerInfo:
    """Container information data class."""
    container_id: str
    container_name: str
    os_type: str
    user_id: str
    vnc_port: int
    status: str
    created_at: datetime
    ram_mb: int
    cpu_cores: int
    volume_path: str
    vnc_password: str
    
    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return asdict(self)
    
    def to_api_response(self, include_vnc_password: bool = False) -> Dict:
        """Convert to API response format."""
        response = {
            'container_id': self.container_id,
            'container_name': self.container_name,
            'os_type': self.os_type,
            'user_id': self.user_id,
            'status': self.status,
            'vnc_port': self.vnc_port,
            'uptime_seconds': (datetime.now() - self.created_at).total_seconds() if self.created_at else 0
        }
        if include_vnc_password:
            response['vnc_password'] = self.vnc_password
        return response


# ==============================================================================
# Container Manager
# ==============================================================================
class ContainerManager:
    """Manages Docker container lifecycle for VM emulation."""

    # OS type to image mapping
    OS_IMAGES = {
        "dos": "arcade-dos:latest",
        "windows95": "arcade-windows95:latest",
        "linux": "arcade-linux:latest"
    }

    # RAM requirements per OS (minimum)
    RAM_REQUIREMENTS = {
        "dos": 32,
        "windows95": 128,
        "linux": 64
    }

    # CPU requirements per OS (minimum)
    CPU_REQUIREMENTS = {
        "dos": 1,
        "windows95": 2,
        "linux": 1
    }

    def __init__(self):
        """Initialize Docker client and reconcile state."""
        self.client = docker.from_env()
        self.active_containers: Dict[str, ContainerInfo] = {}
        
        # Reconcile state on startup
        self._reconcile_state()
        
        logger.info(f"ContainerManager initialized with {len(self.active_containers)} active containers")

    # ==============================================================================
    # State Management
    # ==============================================================================
    def _reconcile_state(self):
        """
        Reconcile in-memory state with actual Docker containers.
        Called on startup to recover from restarts.
        """
        try:
            # Find all arcade containers
            existing = self.client.containers.list(
                filters={"label": "arcade.managed=true"},
                all=True
            )
            
            for container in existing:
                if container.status == 'running' and container.id:
                    try:
                        # Reconstruct state from container labels
                        labels = container.labels
                        created_str = labels.get('arcade.created_at')
                        if created_str:
                            try:
                                created_at = datetime.fromisoformat(created_str.replace('Z', '+00:00'))
                            except ValueError:
                                created_at = datetime.now()
                        else:
                            created_at = datetime.now()

                        cid = str(container.id) if container.id else "unknown"
                        cname = str(container.name) if container.name else "unknown"
                        
                        container_info = ContainerInfo(
                            container_id=cid,
                            container_name=cname,
                            os_type=labels.get('arcade.os_type', 'unknown'),
                            user_id=labels.get('arcade.user_id', 'unknown'),
                            vnc_port=self._get_vnc_port(container),
                            status=container.status,
                            created_at=created_at,
                            ram_mb=int(labels.get('arcade.ram', 128)),
                            cpu_cores=int(labels.get('arcade.cpu_cores', 1)),
                            volume_path=labels.get('arcade.volume_path', ''),
                            vnc_password=labels.get('arcade.vnc_password', '')
                        )
                        self.active_containers[cid] = container_info
                        logger.info(f"Reconciled container {cid[:12]} ({cname})")
                    except Exception as e:
                        logger.warning(f"Failed to reconcile container {container.id}: {e}")
                        
        except docker.errors.APIError as e:
            logger.error(f"Docker API error during state reconciliation: {e}")
        except Exception as e:
            logger.error(f"State reconciliation failed: {e}")

    def _get_vnc_port(self, container) -> int:
        """Extract VNC port from container port mapping."""
        try:
            container.reload()
            port_info = container.attrs['NetworkSettings']['Ports'].get('6080/tcp', [])
            if port_info and len(port_info) > 0:
                return int(port_info[0]['HostPort'])
        except Exception as e:
            logger.warning(f"Failed to get VNC port for {container.id}: {e}")
        return 0

    # ==============================================================================
    # Validation
    # ==============================================================================
    @staticmethod
    def _validate_user_id(user_id: str) -> str:
        """Validate and sanitize user ID."""
        if not user_id or not isinstance(user_id, str):
            raise ValueError("User ID is required")
        
        user_id = user_id.strip()
        
        if len(user_id) < 3 or len(user_id) > 50:
            raise ValueError("User ID must be between 3 and 50 characters")
        
        if not re.match(r'^[a-zA-Z0-9_-]+$', user_id):
            raise ValueError("User ID must be alphanumeric (letters, numbers, underscore, hyphen)")
        
        return user_id

    @staticmethod
    def _validate_os_type(os_type: str) -> str:
        """Validate OS type."""
        if not os_type or not isinstance(os_type, str):
            raise InvalidOSTypeError("OS type is required")
        
        os_type = os_type.lower().strip()
        
        if os_type not in ContainerManager.OS_IMAGES:
            raise InvalidOSTypeError(
                f"Invalid OS type: {os_type}. Must be one of: {list(ContainerManager.OS_IMAGES.keys())}"
            )
        
        return os_type

    def _get_volume_path(self, user_id: str, os_type: str) -> str:
        """Get safe volume path with path traversal protection."""
        # Validate inputs
        safe_user_id = self._validate_user_id(user_id)
        safe_os_type = self._validate_os_type(os_type)
        
        # Resolve to absolute path
        base_path = Path(settings.storage_path).resolve()
        volume_path = (base_path / f"{safe_user_id}_{safe_os_type}").resolve()
        
        # Verify path is under base_path (prevent traversal)
        try:
            volume_path.relative_to(base_path)
        except ValueError:
            raise ValueError("Invalid volume path detected")
        
        return str(volume_path)

    def _check_resources(self, ram_mb: int) -> Tuple[bool, List[str]]:
        """Check if system has resources for new container."""
        import psutil
        
        issues = []
        
        # Check container limit
        if len(self.active_containers) >= settings.max_containers:
            issues.append(f"Maximum container limit reached ({settings.max_containers})")
        
        # Check memory
        mem = psutil.virtual_memory()
        available_mb = mem.available / (1024 * 1024)
        required_mb = ram_mb * 1.5  # With overhead
        if available_mb < required_mb:
            issues.append(f"Insufficient memory: {available_mb:.0f}MB available, {required_mb:.0f}MB needed")
        
        # Check disk space
        disk = psutil.disk_usage(settings.storage_path)
        if disk.percent > 90:
            issues.append(f"Disk space critical: {disk.percent}% used")
        elif disk.percent > 80:
            issues.append(f"Disk space warning: {disk.percent}% used")
        
        return len(issues) == 0, issues

    def _verify_port_listening(self, port: int, timeout: int = 5) -> bool:
        """Verify port is actually listening."""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex(('localhost', port))
            sock.close()
            return result == 0
        except Exception as e:
            logger.warning(f"Port verification failed for {port}: {e}")
            return False

    # ==============================================================================
    # Container Lifecycle
    # ==============================================================================
    def launch_vm(
        self,
        os_type: str,
        user_id: str,
        ram: Optional[int] = None,
        cpu_cores: Optional[int] = None
    ) -> Dict:
        """
        Launch a new VM container.

        Args:
            os_type: Type of OS to launch (dos, windows95, linux)
            user_id: Unique user identifier
            ram: RAM allocation in MB (optional)
            cpu_cores: Number of CPU cores (optional)

        Returns:
            Dict with container info including VNC URL and password
        """
        # Validate inputs
        safe_os_type = self._validate_os_type(os_type)
        safe_user_id = self._validate_user_id(user_id)
        
        # Set RAM and CPU defaults with validation
        min_ram = self.RAM_REQUIREMENTS.get(safe_os_type, settings.default_ram)
        ram = max(ram or min_ram, min_ram)
        
        min_cpu = self.CPU_REQUIREMENTS.get(safe_os_type, settings.default_cpu_cores)
        cpu_cores = max(cpu_cores or min_cpu, min_cpu)
        
        # Check resources
        can_launch, issues = self._check_resources(ram)
        if not can_launch:
            if "Maximum container limit" in str(issues):
                raise ContainerLimitReachedError("; ".join(issues))
            raise ResourceExhaustedError("; ".join(issues))
        
        # Get volume path
        volume_path = self._get_volume_path(safe_user_id, safe_os_type)
        os.makedirs(volume_path, exist_ok=True)
        
        # Generate VNC password
        vnc_password = secrets.token_urlsafe(12)
        
        # Container name with unique suffix
        import uuid
        timestamp = int(datetime.now().timestamp())
        unique_id = uuid.uuid4().hex[:8]
        container_name = f"arcade-{safe_os_type}-{safe_user_id}-{timestamp}-{unique_id}"
        
        try:
            # Calculate memory limit
            mem_limit = settings.get_memory_limit_for_vm(ram)
            
            # Run container with labels
            container = self.client.containers.run(
                self.OS_IMAGES[safe_os_type],
                name=container_name,
                detach=True,
                ports={'6080/tcp': None},  # Dynamic port assignment
                volumes={
                    volume_path: {'bind': '/opt/vm/images', 'mode': 'rw'}
                },
                environment={
                    'RAM': str(ram),
                    'CPU_CORES': str(cpu_cores),
                    'DISK_IMAGE': f'/opt/vm/images/{safe_os_type}.img',
                    'VNC_PASSWORD': vnc_password
                },
                labels={
                    'arcade.managed': 'true',
                    'arcade.os_type': safe_os_type,
                    'arcade.user_id': safe_user_id,
                    'arcade.created_at': datetime.now().isoformat(),
                    'arcade.ram': str(ram),
                    'arcade.cpu_cores': str(cpu_cores),
                    'arcade.volume_path': volume_path,
                    'arcade.vnc_password': vnc_password,
                    'arcade.version': '1.0.0'
                },
                remove=False,
                mem_limit=mem_limit,
                memswap_limit=mem_limit,  # No swap
                cpu_count=cpu_cores,
                network='arcade-network' if self._network_exists('arcade-network') else 'bridge'
            )
            
            # Reload to get port mapping
            container.reload()
            
            # Get assigned VNC port
            port_info = container.attrs['NetworkSettings']['Ports'].get('6080/tcp', [])
            vnc_port = int(port_info[0]['HostPort']) if port_info else None
            
            if not vnc_port:
                container.stop(timeout=5)
                container.remove()
                raise PortAssignmentError("Failed to get VNC port assignment")
            
            # Wait for port to be ready
            for attempt in range(10):
                if self._verify_port_listening(vnc_port):
                    break
                time.sleep(0.5)
            else:
                logger.warning(f"Port {vnc_port} not listening after 5 seconds")
            
            # Create container info
            cid = str(container.id) if container.id else "unknown"
            container_info = ContainerInfo(
                container_id=cid,
                container_name=container_name,
                os_type=safe_os_type,
                user_id=safe_user_id,
                vnc_port=vnc_port,
                status=container.status,
                created_at=datetime.now(),
                ram_mb=ram,
                cpu_cores=cpu_cores,
                volume_path=volume_path,
                vnc_password=vnc_password
            )
            
            self.active_containers[cid] = container_info
            
            logger.info(f"Launched container {container_name} on port {vnc_port}")
            
            return {
                'container_id': container.id,
                'container_name': container_name,
                'os_type': safe_os_type,
                'vnc_url': f'ws://localhost:{vnc_port}',
                'vnc_port': vnc_port,
                'vnc_password': vnc_password,
                'status': 'running',
                'ram_mb': ram,
                'cpu_cores': cpu_cores
            }
            
        except docker.errors.ImageNotFound as e:
            raise InvalidOSTypeError(f"OS image not found: {safe_os_type}. Please build the image first.")
        except docker.errors.APIError as e:
            logger.error(f"Docker API error: {e}")
            raise ContainerError(f"Docker error: {str(e)}")
        except Exception as e:
            logger.error(f"Failed to launch container: {str(e)}", exc_info=True)
            raise

    def _network_exists(self, network_name: str) -> bool:
        """Check if Docker network exists."""
        try:
            self.client.networks.get(network_name)
            return True
        except docker.errors.NotFound:
            return False
        except Exception:
            return False

    def stop_vm(self, container_id: str) -> bool:
        """Stop and remove a VM container."""
        try:
            container = self.client.containers.get(container_id)
            
            # Check current status
            container.reload()
            if container.status != 'running':
                logger.info(f"Container {container_id} already stopped (status: {container.status})")
            else:
                container.stop(timeout=10)
                
                # Verify stopped
                container.reload()
                if container.status == 'running':
                    logger.warning(f"Container {container_id} failed to stop gracefully, forcing")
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

    def get_container_status(self, container_id: str) -> Optional[Dict]:
        """Get status of a specific container."""
        try:
            container = self.client.containers.get(container_id)
            container.reload()
            
            info = self.active_containers.get(container_id)
            
            if not info:
                # Container exists but not in our tracking
                return {
                    'container_id': container.id,
                    'container_name': container.name,
                    'status': container.status,
                    'os_type': container.labels.get('arcade.os_type', 'unknown'),
                    'vnc_port': self._get_vnc_port(container),
                    'uptime_seconds': 0
                }
            
            return {
                'container_id': container.id,
                'container_name': info.container_name,
                'status': container.status,
                'os_type': info.os_type,
                'vnc_port': info.vnc_port,
                'uptime_seconds': (datetime.now() - info.created_at).total_seconds()
            }
            
        except docker.errors.NotFound:
            if container_id in self.active_containers:
                del self.active_containers[container_id]
            return None
        except Exception as e:
            logger.error(f"Failed to get container status: {str(e)}")
            return None

    def list_active_containers(
        self,
        user_id: Optional[str] = None,
        os_type: Optional[str] = None,
        status: Optional[str] = None
    ) -> List[Dict]:
        """List all active VM containers with optional filtering."""
        active = []
        
        for container_id, info in list(self.active_containers.items()):
            try:
                container = self.client.containers.get(container_id)
                container.reload()
                
                # Apply filters
                if user_id and info.user_id != user_id:
                    continue
                if os_type and info.os_type != os_type:
                    continue
                if status and container.status != status:
                    continue
                
                active.append({
                    'container_id': container.id,
                    'container_name': info.container_name,
                    'os_type': info.os_type,
                    'user_id': info.user_id,
                    'status': container.status,
                    'vnc_port': info.vnc_port,
                    'uptime_seconds': (datetime.now() - info.created_at).total_seconds()
                })
                
            except docker.errors.NotFound:
                # Container no longer exists, remove from tracking
                del self.active_containers[container_id]
            except Exception as e:
                logger.warning(f"Error getting container {container_id}: {e}")
        
        return active

    def cleanup_old_containers(self, max_age_seconds: Optional[int] = None) -> int:
        """Clean up containers older than specified age."""
        max_age_seconds = max_age_seconds or settings.container_timeout
        cutoff_time = datetime.now() - timedelta(seconds=max_age_seconds)
        cleaned = 0
        
        # Get actual containers from Docker (not just in-memory)
        try:
            all_containers = self.client.containers.list(
                filters={"label": "arcade.managed=true"},
                all=False  # Only running containers
            )
        except Exception as e:
            logger.error(f"Failed to list containers for cleanup: {e}")
            return 0
        
        for container in all_containers:
            try:
                # Get container creation time from Docker
                container.reload()
                created_str = container.attrs.get('Created', '')
                if created_str:
                    # Parse ISO format timestamp
                    created_str = created_str.rstrip('Z').split('.')[0]
                    created_at = datetime.fromisoformat(created_str)
                else:
                    # Fall back to labels
                    labels = container.labels
                    created_str = labels.get('arcade.created_at', datetime.now().isoformat())
                    created_at = datetime.fromisoformat(created_str.split('+')[0])
                
                # Check if container is too old
                if created_at < cutoff_time:
                    # Check for user-specific timeout override
                    user_id = container.labels.get('arcade.user_id', '')
                    # Could implement per-user timeout here
                    
                    self._stop_vm_internal(container)
                    cleaned += 1
                    logger.info(f"Cleaned up old container {container.id[:12]} (age: {(datetime.now() - created_at).total_seconds() / 60:.1f} min)")
                    
            except Exception as e:
                logger.error(f"Failed to cleanup container {container.id}: {e}")
        
        return cleaned

    def _stop_vm_internal(self, container):
        """Internal method to stop a container."""
        try:
            container.stop(timeout=10)
            container.remove(force=True)
            
            # Remove from tracking
            if container.id in self.active_containers:
                del self.active_containers[container.id]
                
        except Exception as e:
            logger.error(f"Failed to stop container {container.id}: {e}")

    def create_snapshot(self, container_id: str, snapshot_name: str) -> Dict:
        """Create a snapshot of the VM disk."""
        # Validate snapshot name
        if not snapshot_name or not isinstance(snapshot_name, str):
            return {"success": False, "error": "Snapshot name is required"}
        
        snapshot_name = snapshot_name.strip()
        
        if len(snapshot_name) < 1 or len(snapshot_name) > 100:
            return {"success": False, "error": "Snapshot name must be between 1 and 100 characters"}
        
        if not re.match(r'^[a-zA-Z0-9_-]+$', snapshot_name):
            return {"success": False, "error": "Snapshot name must be alphanumeric"}
        
        try:
            info = self.active_containers.get(container_id)
            if not info:
                # Check if container exists in Docker
                try:
                    container = self.client.containers.get(container_id)
                    # Container exists but not tracked - could be orphaned
                    return {"success": False, "error": "Container not found in active sessions"}
                except docker.errors.NotFound:
                    return {"success": False, "error": "Container not found"}
            
            container = self.client.containers.get(container_id)
            
            # Check if container is running
            container.reload()
            if container.status != 'running':
                return {"success": False, "error": f"Container not running (status: {container.status})"}
            
            # Pause container during snapshot
            paused = False
            try:
                container.pause()
                paused = True
            except docker.errors.APIError as e:
                if "not supported" in str(e).lower():
                    logger.warning(f"Pause not supported for {container_id}, creating live snapshot")
                else:
                    raise
            
            try:
                # Execute qemu-img snapshot command
                exec_result = container.exec_run(
                    f"qemu-img snapshot -c {snapshot_name} /opt/vm/images/{info.os_type}.img",
                    demux=True
                )
                
                if exec_result.exit_code != 0:
                    stderr = exec_result.output[1].decode() if exec_result.output and exec_result.output[1] else "Unknown error"
                    return {"success": False, "error": stderr}
                
                # Verify snapshot was created
                verify_result = container.exec_run(
                    f"qemu-img snapshot -l /opt/vm/images/{info.os_type}.img"
                )
                
                if snapshot_name not in verify_result.output.decode():
                    return {"success": False, "error": "Snapshot verification failed"}
                
                logger.info(f"Created snapshot '{snapshot_name}' for container {container_id[:12]}")
                
                return {
                    "success": True,
                    "snapshot_id": f"{container_id}_{snapshot_name}",
                    "snapshot_name": snapshot_name
                }
                
            finally:
                # Always try to unpause
                if paused:
                    try:
                        container.unpause()
                    except Exception as e:
                        logger.error(f"Failed to unpause container {container_id}: {e}")
                        
        except Exception as e:
            logger.error(f"Failed to create snapshot: {str(e)}", exc_info=True)
            return {"success": False, "error": str(e)}

    def get_container_logs(self, container_id: str, tail: int = 100) -> str:
        """Get container logs."""
        try:
            container = self.client.containers.get(container_id)
            return container.logs(tail=tail).decode('utf-8')
        except docker.errors.NotFound:
            return ""
        except Exception as e:
            logger.error(f"Failed to get logs for {container_id}: {e}")
            return ""

    def get_stats(self) -> Dict:
        """Get container manager statistics."""
        return {
            'active_containers': len(self.active_containers),
            'max_containers': settings.max_containers,
            'containers_by_os': {
                os_type: sum(1 for c in self.active_containers.values() if c.os_type == os_type)
                for os_type in self.OS_IMAGES.keys()
            }
        }


# ==============================================================================
# Global Instance
# ==============================================================================
container_manager = ContainerManager()
