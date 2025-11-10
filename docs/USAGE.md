# Usage Guide

## Getting Started

### 1. First Time Setup

```bash
# Clone repository
git clone https://github.com/yourusername/arcAdE.git
cd arcAdE

# Build all containers
./build.sh

# Start the platform
./start.sh
```

### 2. Access the Platform

Open your browser and navigate to:
- **Web Interface**: http://localhost:3000
- **API Documentation**: http://localhost:8000/docs

## Web Interface

### Launching a VM

1. **Select Operating System**
   - Choose from: MS-DOS 6.22, Windows 95, or Linux 1.x

2. **Enter User ID**
   - Provide a unique identifier (e.g., "user123")
   - This creates isolated storage for your VM

3. **Configure Resources**
   - **RAM**: 32-512 MB (default varies by OS)
   - **CPU Cores**: 1-4 cores

4. **Click "Launch VM"**
   - Wait 2-5 seconds for container to start
   - VNC display will automatically connect

### Interacting with the VM

Once connected:
- **Mouse**: Click and drag in the VNC window
- **Keyboard**: Type normally (keyboard input is captured)
- **Fullscreen**: Click "⛶ Fullscreen" button
- **Snapshot**: Click "📸 Snapshot" to save current state

### Stopping a VM

1. Click "⏹️ Stop VM" button
2. Container will be stopped and removed
3. Disk image is preserved in `vm_images/`

### Managing Multiple VMs

- View **Active Containers** section
- Each container shows:
  - OS type
  - User ID
  - Container ID
  - VNC port
  - Uptime
- Click "Stop" to terminate specific containers

## API Usage

### Using cURL

```bash
# Launch DOS VM
curl -X POST http://localhost:8000/launch \
  -H "Content-Type: application/json" \
  -d '{
    "os_type": "dos",
    "user_id": "user123",
    "ram": 64,
    "cpu_cores": 1
  }'

# Get container status
curl http://localhost:8000/status/abc123def456

# List all containers
curl http://localhost:8000/list

# Create snapshot
curl -X POST http://localhost:8000/snapshot/abc123def456 \
  -H "Content-Type: application/json" \
  -d '{"snapshot_name": "my_save_state"}'

# Stop container
curl -X POST http://localhost:8000/stop/abc123def456
```

### Using Python

```python
import requests
import time

# API base URL
API_URL = "http://localhost:8000"

# Launch a DOS VM
response = requests.post(f"{API_URL}/launch", json={
    "os_type": "dos",
    "user_id": "python_user",
    "ram": 128,
    "cpu_cores": 1
})

vm = response.json()
print(f"VM launched: {vm['container_id']}")
print(f"VNC URL: {vm['vnc_url']}")

# Wait for VM to fully boot
time.sleep(10)

# Create a snapshot
snapshot_response = requests.post(
    f"{API_URL}/snapshot/{vm['container_id']}",
    json={"snapshot_name": "initial_state"}
)
print(f"Snapshot created: {snapshot_response.json()}")

# Get status
status = requests.get(f"{API_URL}/status/{vm['container_id']}").json()
print(f"VM status: {status['status']}")
print(f"Uptime: {status['uptime_seconds']} seconds")

# Stop VM
stop_response = requests.post(f"{API_URL}/stop/{vm['container_id']}")
print(f"VM stopped: {stop_response.json()}")
```

### Using JavaScript/Node.js

```javascript
const axios = require('axios');

const API_URL = 'http://localhost:8000';

async function launchAndInteract() {
  try {
    // Launch VM
    const launchResponse = await axios.post(`${API_URL}/launch`, {
      os_type: 'windows95',
      user_id: 'js_user',
      ram: 256,
      cpu_cores: 2
    });
    
    const vm = launchResponse.data;
    console.log(`VM launched: ${vm.container_id}`);
    console.log(`VNC port: ${vm.vnc_port}`);
    
    // List all containers
    const listResponse = await axios.get(`${API_URL}/list`);
    console.log(`Active containers: ${listResponse.data.active_containers}`);
    
    // Create snapshot
    await axios.post(`${API_URL}/snapshot/${vm.container_id}`, {
      snapshot_name: 'checkpoint1'
    });
    console.log('Snapshot created');
    
    // Stop VM after 5 minutes
    setTimeout(async () => {
      await axios.post(`${API_URL}/stop/${vm.container_id}`);
      console.log('VM stopped');
    }, 300000);
    
  } catch (error) {
    console.error('Error:', error.response?.data || error.message);
  }
}

launchAndInteract();
```

## Advanced Features

### Persistent Storage

Each user-OS combination gets dedicated storage:

```
vm_images/
├── user1_dos/
│   └── dos.img          # DOS disk image
├── user1_windows95/
│   └── win95.img        # Windows 95 disk
└── user2_linux/
    └── linux.img        # Linux disk
```

**Benefits:**
- Changes persist across sessions
- Multiple users don't interfere
- Easy to backup individual user data

### Snapshots

QEMU snapshots allow instant save/restore:

```bash
# Create snapshot via API
curl -X POST http://localhost:8000/snapshot/{container_id} \
  -d '{"snapshot_name": "level_complete"}'

# List snapshots (inside container)
docker exec {container_id} qemu-img snapshot -l /opt/vm/images/dos.img

# Restore snapshot (requires container restart with -loadvm flag)
```

### Resource Limits

Prevent resource exhaustion:

**Per-Container Limits:**
- Memory: 2x RAM allocation (e.g., 128 MB RAM = 256 MB limit)
- CPU: Specified core count

**Global Limits:**
- Max containers: 10 (configurable in `backend/.env`)
- Auto-cleanup: Containers older than 1 hour

### Custom Disk Images

Use your own disk images:

```bash
# 1. Place disk image in vm_images/
cp /path/to/mydos.img vm_images/user123_dos/dos.img

# 2. Launch VM normally
# It will use your custom disk image
```

## Operating System Guides

### MS-DOS 6.22

**Default Config:**
- RAM: 32 MB
- Disk: 512 MB
- Boot: Blank disk (install DOS yourself) or pre-installed

**Installation:**
1. Mount DOS boot floppy
2. Run FDISK to partition disk
3. Format with FORMAT C: /S
4. Install DOS files

### Windows 95

**Default Config:**
- RAM: 128 MB
- Disk: 2 GB
- Sound: SoundBlaster 16
- Network: NE2000

**Installation:**
1. Mount Windows 95 CD-ROM
2. Boot from floppy or CD
3. Follow Windows setup wizard
4. Install drivers as needed

### Linux 1.x

**Default Config:**
- RAM: 64 MB
- Disk: 1 GB
- Network: NE2000

**Installation:**
1. Boot from Linux install floppy
2. Partition disk with fdisk
3. Create ext2 filesystem
4. Install base system

## Troubleshooting

### VM Won't Launch

**Check logs:**
```bash
docker-compose logs backend
docker logs {container_id}
```

**Common issues:**
- Max containers reached
- Insufficient resources
- Port conflict

### VNC Won't Connect

**Solutions:**
1. Wait 5-10 seconds after launch
2. Check container is running: `docker ps`
3. Verify port is accessible: `telnet localhost {port}`
4. Check browser console for errors

### Slow Performance

**Optimizations:**
1. Allocate more RAM
2. Use SSD for vm_images
3. Increase CPU cores
4. Reduce concurrent containers

### Disk Image Corruption

**Recovery:**
1. Stop container
2. Check image: `qemu-img check vm_images/user_os/disk.img`
3. Repair if needed: `qemu-img check -r all disk.img`
4. Restore from snapshot if available

## Best Practices

### Resource Allocation

| OS | Recommended RAM | Recommended CPU |
|----|----------------|----------------|
| DOS | 32 MB | 1 core |
| Windows 95 | 128-256 MB | 2 cores |
| Linux 1.x | 64-128 MB | 1-2 cores |

### Container Management

- **Regular cleanup**: Run `/cleanup` endpoint daily
- **Monitor usage**: Check `/list` periodically
- **Set timeouts**: Configure CONTAINER_TIMEOUT appropriately

### Backup Strategy

```bash
# Backup all VM images
tar -czf backup_$(date +%Y%m%d).tar.gz vm_images/

# Backup specific user
tar -czf user123_backup.tar.gz vm_images/user123_*/
```

## Tips & Tricks

### 1. Pre-warm Containers

For faster user experience:
```bash
# Pre-create DOS containers
for i in {1..5}; do
  curl -X POST http://localhost:8000/launch \
    -d '{"os_type":"dos","user_id":"warmpool_'$i'"}'
done
```

### 2. Batch Operations

Launch multiple VMs:
```bash
#!/bin/bash
for user in alice bob charlie; do
  curl -X POST http://localhost:8000/launch \
    -H "Content-Type: application/json" \
    -d "{\"os_type\":\"dos\",\"user_id\":\"$user\"}"
done
```

### 3. Monitoring Script

```bash
#!/bin/bash
while true; do
  clear
  echo "=== arcAdE Status ==="
  curl -s http://localhost:8000/list | jq .
  sleep 10
done
```

### 4. Automated Snapshots

```bash
# Create hourly snapshots
*/60 * * * * curl -X POST http://localhost:8000/snapshot/{id} \
  -d '{"snapshot_name":"auto_'$(date +%H%M)'"}'
```

## Getting Help

- **Documentation**: Check `docs/` directory
- **API Reference**: http://localhost:8000/docs
- **Logs**: `docker-compose logs`
- **Issues**: GitHub Issues
