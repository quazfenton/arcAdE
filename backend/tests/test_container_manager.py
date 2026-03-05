"""
Tests for arcAdE container manager module.
"""
import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime

from container_manager import (
    ContainerManager,
    ContainerInfo,
    ContainerError,
    ContainerNotFoundError,
    ResourceExhaustedError,
    ContainerLimitReachedError,
    InvalidOSTypeError,
    PortAssignmentError,
    ContainerStatus
)


class TestContainerInfo:
    """Test ContainerInfo dataclass."""
    
    def test_container_info_creation(self):
        """Test creating ContainerInfo instance."""
        info = ContainerInfo(
            container_id="abc123",
            container_name="test-container",
            os_type="dos",
            user_id="user1",
            vnc_port=6080,
            status="running",
            created_at=datetime.now(),
            ram_mb=32,
            cpu_cores=1,
            volume_path="/test/path",
            vnc_password="secret"
        )
        
        assert info.container_id == "abc123"
        assert info.os_type == "dos"
    
    def test_container_info_to_dict(self):
        """Test converting ContainerInfo to dict."""
        info = ContainerInfo(
            container_id="abc123",
            container_name="test",
            os_type="dos",
            user_id="user1",
            vnc_port=6080,
            status="running",
            created_at=datetime.now(),
            ram_mb=32,
            cpu_cores=1,
            volume_path="/test",
            vnc_password="secret"
        )
        
        d = info.to_dict()
        assert d["container_id"] == "abc123"
        assert "vnc_password" in d
    
    def test_container_info_to_api_response(self):
        """Test converting ContainerInfo to API response."""
        info = ContainerInfo(
            container_id="abc123",
            container_name="test",
            os_type="dos",
            user_id="user1",
            vnc_port=6080,
            status="running",
            created_at=datetime.now(),
            ram_mb=32,
            cpu_cores=1,
            volume_path="/test",
            vnc_password="secret"
        )
        
        response = info.to_api_response()
        assert "container_id" in response
        assert "vnc_password" not in response  # Not included by default
        
        response_with_pwd = info.to_api_response(include_vnc_password=True)
        assert "vnc_password" in response_with_pwd


class TestValidation:
    """Test input validation."""
    
    def test_validate_user_id_valid(self):
        """Test valid user ID validation."""
        assert ContainerManager._validate_user_id("user123") == "user123"
        assert ContainerManager._validate_user_id("test_user") == "test_user"
        assert ContainerManager._validate_user_id("my-user") == "my-user"
    
    def test_validate_user_id_too_short(self):
        """Test user ID too short."""
        with pytest.raises(ValueError, match="between 3 and 50"):
            ContainerManager._validate_user_id("ab")
    
    def test_validate_user_id_too_long(self):
        """Test user ID too long."""
        with pytest.raises(ValueError, match="between 3 and 50"):
            ContainerManager._validate_user_id("a" * 51)
    
    def test_validate_user_id_invalid_characters(self):
        """Test user ID with invalid characters."""
        with pytest.raises(ValueError, match="alphanumeric"):
            ContainerManager._validate_user_id("user@name")
        with pytest.raises(ValueError, match="alphanumeric"):
            ContainerManager._validate_user_id("user name")
    
    def test_validate_os_type_valid(self):
        """Test valid OS type validation."""
        assert ContainerManager._validate_os_type("dos") == "dos"
        assert ContainerManager._validate_os_type("DOS") == "dos"
        assert ContainerManager._validate_os_type("windows95") == "windows95"
        assert ContainerManager._validate_os_type("linux") == "linux"
    
    def test_validate_os_type_invalid(self):
        """Test invalid OS type."""
        with pytest.raises(InvalidOSTypeError):
            ContainerManager._validate_os_type("macos")
        with pytest.raises(InvalidOSTypeError):
            ContainerManager._validate_os_type("")
    
    def test_validate_os_type_none(self):
        """Test OS type None."""
        with pytest.raises(InvalidOSTypeError):
            ContainerManager._validate_os_type(None)


class TestContainerManagerMocked:
    """Test ContainerManager with mocked Docker client."""
    
    @pytest.fixture
    def mock_docker_client(self):
        """Create mock Docker client."""
        with patch('container_manager.docker.from_env') as mock_from_env:
            mock_client = MagicMock()
            mock_from_env.return_value = mock_client
            yield mock_client
    
    @pytest.fixture
    def manager(self, mock_docker_client):
        """Create ContainerManager instance with mocked client."""
        with patch.object(ContainerManager, '_reconcile_state'):
            mgr = ContainerManager()
            mgr.client = mock_docker_client
            yield mgr
    
    def test_launch_vm_success(self, manager, mock_docker_client):
        """Test successful VM launch."""
        # Mock container
        mock_container = MagicMock()
        mock_container.id = "abc123def456"
        mock_container.name = "arcade-dos-user1-1234567890"
        mock_container.status = "running"
        mock_container.attrs = {
            'NetworkSettings': {
                'Ports': {
                    '6080/tcp': [{'HostPort': '32768'}]
                }
            }
        }
        mock_docker_client.containers.run.return_value = mock_container
        
        # Mock network check
        with patch.object(manager, '_network_exists', return_value=False):
            with patch.object(manager, '_verify_port_listening', return_value=True):
                result = manager.launch_vm(
                    os_type="dos",
                    user_id="testuser",
                    ram=64,
                    cpu_cores=1
                )
        
        assert result["container_id"] == "abc123def456"
        assert result["os_type"] == "dos"
        assert result["vnc_port"] == 32768
        assert "vnc_password" in result
    
    def test_launch_vm_container_limit(self, manager):
        """Test container limit enforcement."""
        # Fill up container limit
        manager.max_containers = 10
        for i in range(10):
            manager.active_containers[f"container{i}"] = MagicMock()
        
        with pytest.raises(ContainerLimitReachedError):
            manager.launch_vm(
                os_type="dos",
                user_id="testuser",
                ram=64,
                cpu_cores=1
            )
    
    def test_launch_vm_invalid_os(self, manager):
        """Test launch with invalid OS type."""
        with pytest.raises(InvalidOSTypeError):
            manager.launch_vm(
                os_type="invalid",
                user_id="testuser"
            )
    
    def test_launch_vm_invalid_user_id(self, manager):
        """Test launch with invalid user ID."""
        with pytest.raises(ValueError):
            manager.launch_vm(
                os_type="dos",
                user_id="ab"  # Too short
            )
    
    def test_stop_vm_success(self, manager, mock_docker_client):
        """Test successful VM stop."""
        mock_container = MagicMock()
        mock_container.status = "running"
        mock_docker_client.containers.get.return_value = mock_container
        
        # Add container to tracking
        info = ContainerInfo(
            container_id="abc123",
            container_name="test",
            os_type="dos",
            user_id="user1",
            vnc_port=6080,
            status="running",
            created_at=datetime.now(),
            ram_mb=32,
            cpu_cores=1,
            volume_path="/test",
            vnc_password="secret"
        )
        manager.active_containers["abc123"] = info
        
        result = manager.stop_vm("abc123")
        
        assert result is True
        assert "abc123" not in manager.active_containers
        mock_container.stop.assert_called_once()
        mock_container.remove.assert_called_once()
    
    def test_stop_vm_not_found(self, manager, mock_docker_client):
        """Test stopping non-existent container."""
        from docker.errors import NotFound
        mock_docker_client.containers.get.side_effect = NotFound("Not found")
        
        result = manager.stop_vm("nonexistent")
        
        assert result is False
    
    def test_get_container_status(self, manager, mock_docker_client):
        """Test getting container status."""
        mock_container = MagicMock()
        mock_container.status = "running"
        mock_docker_client.containers.get.return_value = mock_container
        
        # Add to tracking
        info = ContainerInfo(
            container_id="abc123",
            container_name="test",
            os_type="dos",
            user_id="user1",
            vnc_port=6080,
            status="running",
            created_at=datetime.now(),
            ram_mb=32,
            cpu_cores=1,
            volume_path="/test",
            vnc_password="secret"
        )
        manager.active_containers["abc123"] = info
        
        status = manager.get_container_status("abc123")
        
        assert status is not None
        assert status["status"] == "running"
    
    def test_list_active_containers(self, manager, mock_docker_client):
        """Test listing active containers."""
        mock_container = MagicMock()
        mock_container.status = "running"
        mock_docker_client.containers.get.return_value = mock_container
        
        # Add to tracking
        info = ContainerInfo(
            container_id="abc123",
            container_name="test",
            os_type="dos",
            user_id="user1",
            vnc_port=6080,
            status="running",
            created_at=datetime.now(),
            ram_mb=32,
            cpu_cores=1,
            volume_path="/test",
            vnc_password="secret"
        )
        manager.active_containers["abc123"] = info
        
        containers = manager.list_active_containers()
        
        assert len(containers) == 1
        assert containers[0]["os_type"] == "dos"
    
    def test_list_active_containers_filter(self, manager, mock_docker_client):
        """Test listing with filters."""
        mock_container = MagicMock()
        mock_container.status = "running"
        mock_docker_client.containers.get.return_value = mock_container
        
        # Add multiple containers
        for os_type in ["dos", "linux", "dos"]:
            info = ContainerInfo(
                container_id=f"container_{os_type}",
                container_name=f"test_{os_type}",
                os_type=os_type,
                user_id="user1",
                vnc_port=6080,
                status="running",
                created_at=datetime.now(),
                ram_mb=32,
                cpu_cores=1,
                volume_path="/test",
                vnc_password="secret"
            )
            manager.active_containers[f"container_{os_type}"] = info
        
        # Filter by OS
        containers = manager.list_active_containers(os_type="dos")
        assert len(containers) == 2
    
    def test_create_snapshot_success(self, manager, mock_docker_client):
        """Test successful snapshot creation."""
        mock_container = MagicMock()
        mock_container.status = "running"
        mock_docker_client.containers.get.return_value = mock_container
        
        # Mock exec_run
        mock_exec = MagicMock()
        mock_exec.exit_code = 0
        mock_exec.output = (b"", b"")
        mock_container.exec_run.return_value = mock_exec
        
        # Add to tracking
        info = ContainerInfo(
            container_id="abc123",
            container_name="test",
            os_type="dos",
            user_id="user1",
            vnc_port=6080,
            status="running",
            created_at=datetime.now(),
            ram_mb=32,
            cpu_cores=1,
            volume_path="/test",
            vnc_password="secret"
        )
        manager.active_containers["abc123"] = info
        
        result = manager.create_snapshot("abc123", "test_snapshot")
        
        assert result["success"] is True
    
    def test_create_snapshot_invalid_name(self, manager):
        """Test snapshot with invalid name."""
        result = manager.create_snapshot("abc123", "invalid name!")
        assert result["success"] is False
        assert "alphanumeric" in result["error"]
    
    def test_resource_check_success(self, manager):
        """Test resource check with sufficient resources."""
        with patch('container_manager.psutil') as mock_psutil:
            mock_mem = MagicMock()
            mock_mem.available = 10 * 1024 * 1024 * 1024  # 10 GB
            mock_psutil.virtual_memory.return_value = mock_mem
            
            mock_disk = MagicMock()
            mock_disk.percent = 50
            mock_psutil.disk_usage.return_value = mock_disk
            
            can_launch, issues = manager._check_resources(128)
            
            assert can_launch is True
            assert len(issues) == 0
    
    def test_resource_check_memory_exhausted(self, manager):
        """Test resource check with insufficient memory."""
        with patch('container_manager.psutil') as mock_psutil:
            mock_mem = MagicMock()
            mock_mem.available = 10 * 1024 * 1024  # 10 MB
            mock_psutil.virtual_memory.return_value = mock_mem
            
            mock_disk = MagicMock()
            mock_disk.percent = 50
            mock_psutil.disk_usage.return_value = mock_disk
            
            can_launch, issues = manager._check_resources(128)
            
            assert can_launch is False
            assert any("memory" in issue.lower() for issue in issues)
