# Technical Implementation Details

## Deep Dive into arcAdE Architecture

### Container Stack

Each emulator container runs a sophisticated stack:

```
┌─────────────────────────────────────┐
│        Container Network            │
│   (bridge mode, isolated)           │
└────────────┬────────────────────────┘
             │
┌────────────▼────────────────────────┐
│     Supervisord (PID 1)             │
│  Multi-process management           │
└─────┬──────────────────┬────────────┘
      │                  │
      ▼                  ▼
┌─────────────┐    ┌──────────────┐
│    QEMU     │    │ Websockify   │
│  Emulator   │    │   Proxy      │
└──────┬──────┘    └──────┬───────┘
       │                  │
       │ VNC              │ WebSocket
       │ Protocol         │ (Port 6080)
       │ (Port 5900)      │
       └──────────────────┘
              │
              ▼
        ┌──────────────┐
        │ Virtual Disk │
        │   (QCOW2)    │
        └──────────────┘
```

### QEMU Configuration

#### DOS VM Specification

```bash
qemu-system-i386 \
    -hda /opt/vm/images/dos.img \      # Boot disk
    -m 32 \                             # 32 MB RAM
    -smp 1 \                            # 1 CPU core
    -vnc 0.0.0.0:0 \                   # VNC on display 0
    -k en-us \                          # US keyboard
    -boot order=c \                     # Boot from HDD
    -rtc base=localtime \               # Local time clock
    -no-reboot \                        # Don't auto-reboot
    -device cirrus-vga                  # Cirrus VGA card
```

**Why these settings?**
- `-m 32`: DOS needs minimal RAM (16-32 MB)
- `-device cirrus-vga`: DOS-compatible graphics
- `-vnc 0.0.0.0:0`: Accessible from host network
- `-k en-us`: Proper keyboard mapping

#### Windows 95 VM Specification

```bash
qemu-system-i386 \
    -hda /opt/vm/images/win95.img \
    -m 128 \                            # 128 MB RAM minimum
    -smp 2 \                            # 2 CPU cores
    -vnc 0.0.0.0:0 \
    -k en-us \
    -boot order=c \
    -rtc base=localtime \
    -no-reboot \
    -device cirrus-vga,vgamem_mb=16 \  # 16 MB VRAM
    -soundhw sb16 \                     # Sound Blaster 16
    -device ne2k_pci,netdev=net0 \     # NE2000 network
    -netdev user,id=net0                # NAT networking
```

**Why these settings?**
- `-m 128`: Windows 95 needs 128+ MB
- `-soundhw sb16`: SoundBlaster for audio
- `-device ne2k_pci`: Network card support
- `-netdev user`: User-mode NAT networking

#### Linux 1.x VM Specification

```bash
qemu-system-i386 \
    -hda /opt/vm/images/linux.img \
    -m 64 \                             # 64 MB RAM
    -smp 1 \
    -vnc 0.0.0.0:0 \
    -k en-us \
    -boot order=c \
    -rtc base=localtime \
    -no-reboot \
    -device cirrus-vga \
    -device ne2k_pci,netdev=net0 \
    -netdev user,id=net0
```

### Disk Image Format

#### QCOW2 Advantages

```bash
# Create QCOW2 disk
qemu-img create -f qcow2 dos.img 512M

# Features:
# - Copy-on-write (efficient storage)
# - Snapshot support
# - Compression
# - Encryption (optional)
```

**Benefits:**
1. **Space Efficient:** Only uses actual data size
2. **Snapshots:** Built-in snapshot support
3. **Portability:** Compatible across systems
4. **Performance:** Good I/O performance

### VNC to WebSocket Bridge

#### websockify Process

```
VNC Client (Browser)
        │
        │ WebSocket (ws://)
        ▼
   Websockify
        │
        │ VNC Protocol
        ▼
   QEMU VNC Server
        │
        │ Frame Buffer
        ▼
  Emulated Display
```

**Command:**
```bash
websockify --web=/usr/share/novnc/ 6080 localhost:5900
```

**Parameters:**
- `--web`: Serve NoVNC static files
- `6080`: WebSocket listen port
- `localhost:5900`: VNC server address

### FastAPI Backend Architecture

#### Request Flow

```
HTTP Request
    │
    ▼
FastAPI Router
    │
    ├─> Launch Endpoint
    │   ├─> Validate Input
    │   ├─> Check Limits
    │   ├─> Create Volume
    │   ├─> Spawn Container
    │   └─> Return VNC URL
    │
    ├─> Stop Endpoint
    │   ├─> Find Container
    │   ├─> Stop Container
    │   ├─> Remove Container
    │   └─> Update State
    │
    └─> List Endpoint
        ├─> Query Docker API
        ├─> Filter Containers
        └─> Return JSON
```

#### Container Manager Class

```python
class ContainerManager:
    def __init__(self):
        self.client = docker.from_env()
        self.active_containers = {}
        
    def launch_vm(self, os_type, user_id, ram, cpu):
        # 1. Validate inputs
        # 2. Check container limit
        # 3. Create user volume
        # 4. Spawn Docker container
        # 5. Get VNC port mapping
        # 6. Track container
        # 7. Return connection info
        
    def stop_vm(self, container_id):
        # 1. Find container
        # 2. Stop gracefully
        # 3. Remove container
        # 4. Update tracking
```

### Docker Volume Management

#### Storage Structure

```
vm_images/
├── user1_dos/
│   ├── dos.img              # Main disk (QCOW2)
│   └── .snapshots/          # Snapshot metadata
├── user1_windows95/
│   ├── win95.img
│   └── .snapshots/
└── user2_linux/
    ├── linux.img
    └── .snapshots/
```

#### Volume Mounting

```python
volumes = {
    '/host/vm_images/user1_dos': {
        'bind': '/opt/vm/images',
        'mode': 'rw'  # Read-write access
    }
}
```

**Security:**
- Each user gets isolated directory
- No cross-user access
- Host path outside container
- Persistent across container restarts

### Network Architecture

#### Docker Network

```
┌─────────────────────────────────────┐
│         Host Machine                │
│                                     │
│  ┌──────────────────────────────┐  │
│  │  Docker Bridge Network       │  │
│  │  (arcade-network)            │  │
│  │                              │  │
│  │  ┌─────────┐  ┌───────────┐ │  │
│  │  │Backend  │  │ Frontend  │ │  │
│  │  │:8000    │  │ :3000     │ │  │
│  │  └────┬────┘  └─────┬─────┘ │  │
│  │       │             │        │  │
│  │       └─────┬───────┘        │  │
│  │             │                │  │
│  │       ┌─────▼──────┐         │  │
│  │       │ Emulator   │         │  │
│  │       │ :6080+     │         │  │
│  │       └────────────┘         │  │
│  └──────────────────────────────┘  │
└─────────────────────────────────────┘
        │
        │ Port Mapping
        ▼
External Access
- :3000 → Frontend
- :8000 → Backend API
- :6080+ → VNC WebSocket
```

#### Port Allocation

```python
# Dynamic port assignment
ports = {
    '6080/tcp': None  # Docker assigns free port
}

# Result example:
# Container internal: 6080
# Host external: 32768 (dynamically assigned)
```

### Resource Limits

#### Container Resource Constraints

```python
container = client.containers.run(
    image='arcade-dos:latest',
    mem_limit='128m',      # Max 128 MB RAM
    memswap_limit='128m',  # No swap
    cpu_count=1,           # 1 CPU core
    cpu_quota=100000,      # 100% of 1 core
    pids_limit=100,        # Max 100 processes
    ulimits=[
        docker.types.Ulimit(
            name='nofile',
            soft=1024,
            hard=2048
        )
    ]
)
```

**Why these limits?**
- Prevent resource exhaustion
- Fair allocation across users
- Protect host system
- Predictable performance

### Snapshot Implementation

#### QEMU Snapshot Flow

```
1. Pause Container
   docker pause <container_id>
   
2. Create Internal Snapshot
   qemu-img snapshot -c <name> disk.img
   
3. Resume Container
   docker unpause <container_id>
```

#### Snapshot Metadata

```bash
# List snapshots
qemu-img snapshot -l dos.img

Output:
Snapshot list:
ID        TAG                 VM SIZE       DATE         VM CLOCK
1         initial_state       0 B           2024-01-15   00:00:00
2         level_complete      256 kB        2024-01-15   00:15:30
```

#### Restore Process (Manual)

```bash
# Stop container
docker stop <container_id>

# Restore snapshot
qemu-img snapshot -a <snapshot_name> disk.img

# Restart container
docker start <container_id>
```

### NoVNC Integration

#### Client-Side Connection

```javascript
// Create RFB instance
const rfb = new RFB(
    target_element,      // DOM container
    vnc_url,             // ws://host:port
    {
        credentials: { password: '' },
        shared: true,
        repeaterID: '',
        wsProtocols: ['binary']
    }
);

// Configuration
rfb.scaleViewport = true;      // Scale to fit
rfb.resizeSession = true;      // Resize VM display
rfb.showDotCursor = false;     // Show local cursor
rfb.background = '#000000';     // Black background

// Event handlers
rfb.addEventListener('connect', handleConnect);
rfb.addEventListener('disconnect', handleDisconnect);
rfb.addEventListener('credentialsrequired', handleCreds);
```

#### Protocol Negotiation

```
1. WebSocket Handshake
   Client → Server: Upgrade: websocket
   Server → Client: 101 Switching Protocols

2. VNC Handshake
   Server → Client: RFB version (RFB 003.008)
   Client → Server: RFB version

3. Security Negotiation
   Server → Client: Security types
   Client → Server: Selected type

4. Initialization
   Client → Server: Shared flag
   Server → Client: Server init message

5. Frame Buffer Updates
   Server → Client: Continuous updates
```

### Performance Optimizations

#### Backend Optimizations

```python
# Async endpoints for better concurrency
@app.post("/launch")
async def launch_vm(request: LaunchVMRequest):
    # Non-blocking Docker operations
    container = await asyncio.to_thread(
        container_manager.launch_vm,
        request.os_type,
        request.user_id
    )
    return container

# Background cleanup task
@app.on_event("startup")
async def startup():
    asyncio.create_task(periodic_cleanup())
```

#### Docker Image Optimization

```dockerfile
# Multi-stage build for smaller images
FROM debian:bookworm-slim as builder
RUN apt-get update && apt-get install -y qemu-system-x86
RUN rm -rf /var/lib/apt/lists/*

FROM debian:bookworm-slim
COPY --from=builder /usr/bin/qemu-system-i386 /usr/bin/
# Result: Smaller final image
```

#### QEMU Performance

```bash
# Enable KVM (if available)
-enable-kvm

# CPU optimization
-cpu host

# Memory backend
-mem-path /dev/hugepages

# I/O threads
-object iothread,id=io1 -device virtio-blk-pci,drive=disk,iothread=io1
```

### Monitoring & Observability

#### Health Checks

```python
@app.get("/health")
async def health_check():
    # Check Docker daemon
    try:
        docker_client.ping()
        docker_healthy = True
    except:
        docker_healthy = False
    
    # Check container count
    active_count = len(container_manager.active_containers)
    
    # Check resource usage
    cpu_usage = psutil.cpu_percent()
    mem_usage = psutil.virtual_memory().percent
    
    return {
        "status": "healthy" if docker_healthy else "unhealthy",
        "docker": docker_healthy,
        "active_containers": active_count,
        "cpu_percent": cpu_usage,
        "memory_percent": mem_usage
    }
```

#### Logging Strategy

```python
import logging

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/arcade/api.log'),
        logging.StreamHandler()
    ]
)

# Log important events
logger.info(f"VM launched: {container_id}")
logger.error(f"Failed to stop container: {error}")
logger.warning(f"Approaching container limit: {count}/{max}")
```

### Security Hardening

#### Container Security

```python
# Run as non-root user
user='1000:1000',

# Read-only root filesystem
read_only=True,
tmpfs={'/tmp': 'rw,size=100m'},

# Drop capabilities
cap_drop=['ALL'],
cap_add=['CHOWN', 'SETUID', 'SETGID'],

# Security options
security_opt=['no-new-privileges']
```

#### API Security (Future)

```python
# JWT authentication
@app.post("/launch")
async def launch_vm(
    request: LaunchVMRequest,
    current_user: User = Depends(get_current_user)
):
    # Only authenticated users can launch VMs
    pass

# Rate limiting
@app.middleware("http")
async def rate_limit_middleware(request, call_next):
    # Limit requests per user per minute
    pass
```

---

## Conclusion

arcAdE demonstrates advanced containerization, virtualization, and real-time streaming technologies in a cohesive platform. The architecture is designed for scalability, performance, and ease of deployment.

**Key Takeaways:**
- Docker for container orchestration
- QEMU for OS emulation
- NoVNC for browser streaming
- FastAPI for modern async API
- Persistent volumes for storage
- Resource limits for stability
- Health checks for reliability

This technical foundation supports current features and enables future enhancements like Kubernetes deployment, WebRTC streaming, and GPU acceleration.
