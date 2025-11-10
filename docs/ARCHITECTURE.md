# arcAdE Architecture

## System Overview

arcAdE is a containerized retro computing platform that enables browser-based interaction with vintage operating systems through VNC streaming.

## Components

### 1. Frontend (Web UI)
- **Technology**: HTML5, CSS3, Vanilla JavaScript
- **VNC Client**: NoVNC library
- **Features**:
  - VM launch interface
  - Real-time VNC display
  - Container management
  - Status monitoring

### 2. Backend (Orchestrator)
- **Technology**: FastAPI (Python)
- **Responsibilities**:
  - Container lifecycle management
  - Docker API integration
  - Resource allocation
  - Cleanup automation
  - Snapshot management

### 3. Emulator Containers
- **Base**: Debian Bookworm Slim
- **Emulator**: QEMU
- **VNC Server**: Built-in QEMU VNC
- **WebSocket Proxy**: websockify + NoVNC
- **Process Manager**: Supervisord

## Data Flow

```
User Browser
    ↓ (HTTP Request)
FastAPI Backend
    ↓ (Docker API)
Docker Engine
    ↓ (Container Creation)
QEMU Container
    ↓ (VNC Stream)
Websockify
    ↓ (WebSocket)
NoVNC Client
    ↓ (Display)
User Browser
```

## Container Lifecycle

1. **Launch Request**: User selects OS and parameters
2. **Validation**: Backend validates request and checks limits
3. **Volume Creation**: User-specific volume created/mounted
4. **Container Spawn**: Docker creates container with QEMU
5. **VNC Initialization**: QEMU starts with VNC server
6. **WebSocket Proxy**: Websockify bridges VNC to WebSocket
7. **Client Connection**: NoVNC connects to WebSocket
8. **User Interaction**: Real-time input/output streaming
9. **Cleanup**: Automatic timeout or manual stop

## Storage Architecture

```
vm_images/
├── user1_dos/
│   └── dos.img
├── user1_windows95/
│   └── win95.img
└── user2_linux/
    └── linux.img
```

Each user-OS combination gets isolated storage.

## Network Architecture

- **Frontend**: Port 3000 (HTTP)
- **Backend**: Port 8000 (HTTP/WebSocket)
- **VNC Containers**: Dynamic ports (6080+)
- **Internal Network**: Docker bridge network

## Resource Management

### Per-Container Limits
- **CPU**: Configurable cores (1-4)
- **RAM**: Configurable MB (32-512)
- **Disk**: User-specific volumes
- **Network**: Isolated bridge network

### Global Limits
- **Max Containers**: Configurable (default: 10)
- **Timeout**: Automatic cleanup after 1 hour
- **Cleanup Interval**: Every 5 minutes

## Security Considerations

1. **Container Isolation**: Each VM runs in isolated container
2. **Resource Limits**: Memory and CPU caps prevent resource exhaustion
3. **Volume Isolation**: User data separated by volume
4. **No Privileged Mode**: Containers run without elevated privileges
5. **Network Isolation**: Internal Docker network

## Scalability

### Horizontal Scaling
- Deploy multiple backend instances
- Load balancer for API requests
- Shared volume storage (NFS/GlusterFS)

### Vertical Scaling
- Increase MAX_CONTAINERS limit
- Add more CPU/RAM to host
- Use faster storage (SSD/NVMe)

## Performance Metrics

### Single Container
- Startup time: 2-5 seconds
- Memory overhead: 64-256 MB
- CPU usage: 5-15%
- VNC latency: <100ms

### 10 Concurrent Containers
- Total memory: 1-3 GB
- Total CPU: 50-80%
- Startup time: 3-8 seconds
- VNC latency: <200ms

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5, CSS3, JavaScript |
| VNC Client | NoVNC |
| Backend | FastAPI, Python 3.11+ |
| Container Runtime | Docker |
| Emulator | QEMU |
| VNC Server | QEMU Built-in |
| WebSocket Proxy | websockify |
| Process Manager | Supervisord |
| Web Server | Nginx |
| Operating Systems | Debian Bookworm |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/launch` | POST | Launch new VM |
| `/stop/{id}` | POST | Stop VM |
| `/status/{id}` | GET | Get VM status |
| `/list` | GET | List active VMs |
| `/snapshot/{id}` | POST | Create snapshot |
| `/cleanup` | POST | Manual cleanup |
| `/health` | GET | Health check |

## Future Enhancements

1. **User Authentication**: JWT-based auth system
2. **Persistent Sessions**: Resume VMs across connections
3. **GPU Acceleration**: KVM with GPU passthrough
4. **Load Balancing**: Multi-node deployment
5. **WebRTC Streaming**: Lower latency alternative to VNC
6. **Container Pooling**: Pre-warmed containers
7. **Advanced Snapshots**: Multiple save states
8. **File Transfer**: Upload/download files to VMs
9. **Kubernetes**: Cloud-native orchestration
10. **Monitoring**: Prometheus + Grafana integration
