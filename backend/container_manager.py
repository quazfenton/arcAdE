"""Docker container lifecycle management."""
import docker
import os
import logging
from typing import Dict, Optional, List
from datetime import datetime, timedelta
from config import settings

logger = logging.getLogger(__name__)


class ContainerManager:
    """Manages Docker container lifecycle for VM emulation."""
    
    def __init__(self):
        """Initialize Docker client."""
        self.client = docker.from_env()
        self.active_containers: Dict[str, dict] = {}
        
        # OS type to image mapping
        self.os_images = {
            "dos": "arcade-dos:latest",
            "windows95": "arcade-windows95:latest",
            "linux": "arcade-linux:latest"
        }
        
        # RAM requirements per OS
        self.ram_requirements = {
            "dos": 32,
            "windows95": 128,
            "linux": 64
        }
    
    def launch_vm(
        self,
        os_type: str,
        user_id: str,
        ram: Optional[int] = None,
        cpu_cores: Optional[int] = None
    ) -> Dict[str, any]:
        """
        Launch a new VM container.
        
        Args:
            os_type: Type of OS to launch (dos, windows95, linux)
            user_id: Unique user identifier
            ram: RAM allocation in MB (optional)
            cpu_cores: Number of CPU cores (optional)
            
        Returns:
            Dict with container info including VNC URL
        """
        # Check container limit
        if len(self.active_containers) >= settings.max_containers:
            raise Exception(f"Maximum container limit reached ({settings.max_containers})")
        
        # Validate OS type
        if os_type not in self.os_images:
            raise ValueError(f"Invalid OS type: {os_type}. Must be one of: {list(self.os_images.keys())}")
        
        # Set RAM and CPU defaults
        ram = ram or self.ram_requirements.get(os_type, settings.default_ram)
        cpu_cores = cpu_cores or settings.default_cpu_cores
        
        # Create user-specific volume path
        volume_path = os.path.abspath(os.path.join(
            settings.storage_path,
            f"{user_id}_{os_type}"
        ))
        os.makedirs(volume_path, exist_ok=True)
        
        # Container name
        container_name = f"arcade-{os_type}-{user_id}-{int(datetime.now().timestamp())}"
        
        try:
            # Run container
            container = self.client.containers.run(
                self.os_images[os_type],
                name=container_name,
                detach=True,
                ports={'6080/tcp': None},  # Dynamic port assignment
                volumes={
                    volume_path: {'bind': '/opt/vm/images', 'mode': 'rw'}
                },
                environment={
                    'RAM': str(ram),
                    'CPU_CORES': str(cpu_cores),
                    'DISK_IMAGE': f'/opt/vm/images/{os_type}.img'
                },
                remove=False,  # Don't auto-remove for debugging
                mem_limit=f'{ram * 2}m',  # Set memory limit (2x RAM for overhead)
                cpu_count=cpu_cores
            )
            
            # Reload to get port mapping
            container.reload()
            
            # Get assigned VNC port
            port_info = container.attrs['NetworkSettings']['Ports']['6080/tcp']
            vnc_port = int(port_info[0]['HostPort']) if port_info else None
            
            if not vnc_port:
                container.stop()
                container.remove()
                raise Exception("Failed to get VNC port assignment")
            
            # Store container info
            container_info = {
                'container_id': container.id,
                'container_name': container_name,
                'os_type': os_type,
                'user_id': user_id,
                'vnc_port': vnc_port,
                'status': container.status,
                'created_at': datetime.now(),
                'ram': ram,
                'cpu_cores': cpu_cores,
                'volume_path': volume_path
            }
            
            self.active_containers[container.id] = container_info
            
            logger.info(f"Launched container {container_name} on port {vnc_port}")
            
            return {
                'container_id': container.id,
                'container_name': container_name,
                'os_type': os_type,
                'vnc_url': f'ws://localhost:{vnc_port}',
                'vnc_port': vnc_port,
                'status': 'running',
                'ram_mb': ram,
                'cpu_cores': cpu_cores
            }
            
        except Exception as e:
            logger.error(f"Failed to launch container: {str(e)}")
            raise
    
    def stop_vm(self, container_id: str) -> bool:
        """Stop and remove a VM container."""
        try:
            container = self.client.containers.get(container_id)
            container.stop(timeout=10)
            container.remove()
            
            if container_id in self.active_containers:
                del self.active_containers[container_id]
            
            logger.info(f"Stopped container {container_id}")
            return True
            
        except docker.errors.NotFound:
            logger.warning(f"Container {container_id} not found")
            if container_id in self.active_containers:
                del self.active_containers[container_id]
            return False
        except Exception as e:
            logger.error(f"Failed to stop container {container_id}: {str(e)}")
            raise
    
    def get_container_status(self, container_id: str) -> Optional[Dict]:
        """Get status of a specific container."""
        try:
            container = self.client.containers.get(container_id)
            container.reload()
            
            info = self.active_containers.get(container_id, {})
            
            return {
                'container_id': container.id,
                'container_name': container.name,
                'status': container.status,
                'os_type': info.get('os_type'),
                'vnc_port': info.get('vnc_port'),
                'uptime_seconds': (datetime.now() - info['created_at']).total_seconds() if 'created_at' in info else 0
            }
        except docker.errors.NotFound:
            return None
        except Exception as e:
            logger.error(f"Failed to get container status: {str(e)}")
            return None
    
    def list_active_containers(self) -> List[Dict]:
        """List all active VM containers."""
        active = []
        
        for container_id, info in list(self.active_containers.items()):
            try:
                container = self.client.containers.get(container_id)
                container.reload()
                
                active.append({
                    'container_id': container.id,
                    'container_name': info['container_name'],
                    'os_type': info['os_type'],
                    'user_id': info['user_id'],
                    'status': container.status,
                    'vnc_port': info['vnc_port'],
                    'uptime_seconds': (datetime.now() - info['created_at']).total_seconds()
                })
            except docker.errors.NotFound:
                # Container no longer exists, remove from tracking
                del self.active_containers[container_id]
        
        return active
    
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
                    logger.info(f"Cleaned up old container {container_id}")
                except Exception as e:
                    logger.error(f"Failed to cleanup container {container_id}: {str(e)}")
        
        return cleaned
    
    def create_snapshot(self, container_id: str, snapshot_name: str) -> bool:
        """Create a snapshot of the VM disk."""
        try:
            info = self.active_containers.get(container_id)
            if not info:
                raise ValueError("Container not found in active list")
            
            container = self.client.containers.get(container_id)
            
            # Pause container during snapshot
            container.pause()
            
            # Execute qemu-img snapshot command inside container
            result = container.exec_run(
                f"qemu-img snapshot -c {snapshot_name} /opt/vm/images/{info['os_type']}.img"
            )
            
            # Resume container
            container.unpause()
            
            if result.exit_code == 0:
                logger.info(f"Created snapshot {snapshot_name} for container {container_id}")
                return True
            else:
                logger.error(f"Snapshot creation failed: {result.output}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to create snapshot: {str(e)}")
            # Try to unpause if paused
            try:
                container = self.client.containers.get(container_id)
                if container.status == 'paused':
                    container.unpause()
            except:
                pass
            return False


# Global instance
container_manager = ContainerManager()
