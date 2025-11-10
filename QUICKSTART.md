# 🚀 Quick Start Guide

Get arcAdE running in 5 minutes!

## Prerequisites

- Docker 24.0+
- Docker Compose 2.20+
- 4+ CPU cores, 8GB+ RAM
- Linux, macOS, or Windows with WSL2

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/arcAdE.git
cd arcAdE
```

### 2. Build Everything

```bash
./build.sh
```

This builds:
- ✅ DOS emulator container
- ✅ Windows 95 emulator container  
- ✅ Linux emulator container
- ✅ FastAPI backend
- ✅ Nginx frontend

**Build time:** ~5-10 minutes (depends on internet speed)

### 3. Start arcAdE

```bash
./start.sh
```

**Startup time:** ~10 seconds

### 4. Open Your Browser

```
http://localhost:3000
```

## First VM Launch

1. **Select OS:** Choose "MS-DOS 6.22"
2. **User ID:** Enter "demo"
3. **Click:** "🚀 Launch VM"
4. **Wait:** 3-5 seconds
5. **Interact:** You're now in DOS!

## Test the API

```bash
# Health check
curl http://localhost:8000/health

# Launch a DOS VM
curl -X POST http://localhost:8000/launch \
  -H "Content-Type: application/json" \
  -d '{"os_type":"dos","user_id":"test","ram":64}'

# List active containers
curl http://localhost:8000/list
```

## Run API Tests

```bash
./test_api.sh
```

Expected output:
```
✅ PASS - API is healthy
✅ PASS - DOS VM launched successfully
✅ PASS - Container status retrieved
✅ PASS - Container list retrieved
✅ PASS - Snapshot created
✅ PASS - Container stopped successfully
✅ PASS - Multiple containers running
🎉 All tests completed!
```

## Monitor in Real-time

```bash
./monitor.sh
```

Shows:
- API health status
- Active containers
- Docker resource usage
- System resources

## Stop Everything

```bash
./stop.sh
```

## What's Next?

- **Read the docs:** `docs/USAGE.md`
- **Explore the API:** http://localhost:8000/docs
- **Deploy to cloud:** `docs/DEPLOYMENT.md`
- **Customize:** Edit `backend/.env`

## Troubleshooting

### Port Already in Use

```bash
# Check what's using port 3000 or 8000
sudo lsof -i :3000
sudo lsof -i :8000

# Kill the process or change ports in docker-compose.yml
```

### Docker Permission Denied

```bash
# Add user to docker group
sudo usermod -aG docker $USER
newgrp docker
```

### Build Fails

```bash
# Clean everything and rebuild
docker system prune -a
./build.sh
```

### Container Won't Start

```bash
# Check logs
docker-compose logs backend
docker logs <container_id>

# Restart services
docker-compose restart
```

## Resource Requirements

| Concurrent VMs | CPU | RAM | Disk |
|---------------|-----|-----|------|
| 1-3 VMs | 4 cores | 8 GB | 50 GB |
| 4-10 VMs | 8 cores | 16 GB | 100 GB |
| 10-20 VMs | 16 cores | 32 GB | 200 GB |

## Quick Commands

```bash
# Start
./start.sh

# Stop
./stop.sh

# Rebuild
./build.sh

# Test
./test_api.sh

# Monitor
./monitor.sh

# View logs
docker-compose logs -f

# Clean up old containers
curl -X POST http://localhost:8000/cleanup
```

## Getting Help

- **📚 Full Documentation:** `docs/`
- **🐛 Issues:** GitHub Issues
- **💬 Discord:** [Coming Soon]
- **📧 Email:** support@arcade.example

## Example Usage

### Python Script

```python
import requests

# Launch a VM
response = requests.post('http://localhost:8000/launch', json={
    'os_type': 'dos',
    'user_id': 'alice',
    'ram': 64
})

vm = response.json()
print(f"VNC URL: {vm['vnc_url']}")

# Connect via NoVNC in your app
# vnc_url = vm['vnc_url']
```

### JavaScript

```javascript
const response = await fetch('http://localhost:8000/launch', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    os_type: 'windows95',
    user_id: 'bob',
    ram: 256
  })
});

const vm = await response.json();
console.log('VNC Port:', vm.vnc_port);
```

---

**🎮 Happy Retro Computing!**
