# 🕹️ arcAdE - Containerized Retro Computing Emulator Farm

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Docker](https://img.shields.io/badge/docker-ready-brightgreen.svg)
![Python](https://img.shields.io/badge/python-3.11+-blue.svg)

**arcAdE** is a browser-based retro computing platform that runs multiple vintage operating systems (DOS, Windows 95, early Linux) in isolated Docker containers. Users can launch, interact with, and save state for retro OS environments directly from their browser using VNC streaming.

## ✨ Features

- 🚀 **On-Demand VM Spawning** - Launch containers dynamically per user session
- 🖥️ **Browser-Based Interaction** - Full VNC/NoVNC integration (no local installation)
- 💾 **Persistent Storage** - Save/load disk images and snapshots
- 🎮 **Multiple OS Support** - DOS, Windows 95, Linux 1.x, and more
- 🐳 **Fully Containerized** - Each OS runs in isolated QEMU containers
- 📊 **Resource Management** - Container pooling and auto-scaling
- 🔒 **User Isolation** - Private volumes per user session

## 🏗️ Architecture

```
┌──────────────┐       ┌───────────────┐
│   Browser    │ <---> │ FastAPI       │
│ (NoVNC GUI)  │       │ Orchestrator  │
└──────────────┘       └──────┬────────┘
                               │
                    ┌──────────▼─────────┐
                    │ Docker Container   │
                    │ Farm (QEMU VMs)    │
                    └──────┬─────────────┘
                           │
                ┌──────────▼─────────┐
                │ Persistent Volumes │
                │ (Disk Images)      │
                └────────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+
- 4+ CPU cores, 8GB+ RAM recommended

### 1. Clone & Setup

```bash
git clone https://github.com/yourusername/arcAdE.git
cd arcAdE
```

### 2. Build Emulator Images

```bash
docker-compose build
```

### 3. Start the Platform

```bash
docker-compose up -d
```

### 4. Access the Interface

Open your browser to: `http://localhost:3000`

## 📦 Project Structure

```
arcAdE/
├── backend/               # FastAPI orchestrator
│   ├── main.py           # API endpoints
│   ├── container_manager.py  # Docker container lifecycle
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/             # Web UI
│   ├── index.html       # Main interface
│   ├── app.js           # NoVNC integration
│   └── styles.css
├── emulator-containers/  # OS-specific Dockerfiles
│   ├── dos/
│   ├── windows95/
│   └── linux/
├── vm_images/           # Persistent disk images
└── docker-compose.yml   # Multi-container orchestration
```

## 🎯 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/launch` | POST | Spawn a new VM container |
| `/stop/{container_id}` | POST | Stop a running VM |
| `/list` | GET | List all active VMs |
| `/status/{container_id}` | GET | Get VM status and VNC port |
| `/snapshot/{container_id}` | POST | Create VM snapshot |

## 🔧 Configuration

### Environment Variables

```env
# backend/.env
DOCKER_HOST=unix:///var/run/docker.sock
MAX_CONTAINERS=10
DEFAULT_RAM=512
STORAGE_PATH=/host/vm_images
```

### Supported Operating Systems

| OS | Image Size | RAM Required | Status |
|----|-----------|--------------|--------|
| MS-DOS 6.22 | ~10MB | 16MB | ✅ Ready |
| Windows 95 | ~500MB | 128MB | ✅ Ready |
| Linux 1.x | ~50MB | 64MB | ✅ Ready |
| Windows 3.11 | ~100MB | 32MB | 🚧 Coming Soon |
| Amiga OS | ~20MB | 32MB | 🚧 Coming Soon |

## 🐳 Docker Images

### Build Individual OS Image

```bash
cd emulator-containers/dos
docker build -t arcade-dos:latest .
```

### Custom VM Image

Place your disk image in `vm_images/`:

```bash
# Mount custom DOS disk
docker run -d \
  -v ./vm_images/custom_dos.img:/opt/vm/images/disk.img \
  -p 6080:6080 \
  arcade-dos:latest
```

## 🎮 Usage Examples

### Launch DOS VM via API

```bash
curl -X POST http://localhost:8000/launch \
  -H "Content-Type: application/json" \
  -d '{"os_type": "dos", "user_id": "user123"}'
```

Response:
```json
{
  "container_id": "abc123",
  "vnc_url": "ws://localhost:6080",
  "status": "running"
}
```

### Connect via Browser

```javascript
const rfb = new RFB(
  document.getElementById('vnc-container'),
  'ws://localhost:6080'
);
rfb.scaleViewport = true;
```

## 🛠️ Development

### Run Backend Locally

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Test Frontend

```bash
cd frontend
python -m http.server 3000
```

## 📊 Performance

| Metric | Single Container | 10 Containers |
|--------|------------------|---------------|
| CPU Usage | 5-15% | 50-80% |
| RAM Usage | 64-256MB | 1-3GB |
| Startup Time | 2-5 seconds | 3-8 seconds |
| VNC Latency | <100ms | <200ms |

## 🔒 Security Considerations

- Containers run in isolated networks
- No privileged mode required
- Volume mounts are read-only where possible
- Resource limits enforced per container

## 🚀 Deployment

### Deploy to DigitalOcean/Linode

```bash
# Create Droplet: 4 vCPUs, 8GB RAM
docker-compose -f docker-compose.prod.yml up -d
```

### Scale with Docker Swarm

```bash
docker swarm init
docker stack deploy -c docker-compose.yml arcade
```

## 🤝 Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

## 📝 License

MIT License - see [LICENSE](LICENSE) file

## 🙏 Acknowledgments

- QEMU for virtualization
- NoVNC for browser VNC client
- FastAPI for the orchestrator backend
- Docker for containerization

## 📚 Resources

- [QEMU Documentation](https://www.qemu.org/docs/master/)
- [NoVNC GitHub](https://github.com/novnc/noVNC)
- [Docker Best Practices](https://docs.docker.com/develop/dev-best-practices/)

---

**Built with ❤️ for retro computing enthusiasts**
