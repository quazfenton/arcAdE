# Deployment Guide

## Prerequisites

### System Requirements

**Minimum:**
- CPU: 4 cores
- RAM: 8 GB
- Storage: 50 GB
- OS: Linux (Ubuntu 20.04+, Debian 11+, or similar)

**Recommended:**
- CPU: 8+ cores
- RAM: 16+ GB
- Storage: 100+ GB SSD
- OS: Ubuntu 22.04 LTS

### Software Requirements

- Docker 24.0+
- Docker Compose 2.20+
- Git

## Local Development Setup

### 1. Clone Repository

```bash
git clone https://github.com/yourusername/arcAdE.git
cd arcAdE
```

### 2. Build Images

```bash
./build.sh
```

This will build:
- DOS emulator container
- Windows 95 emulator container
- Linux emulator container
- FastAPI backend
- Nginx frontend

### 3. Start Services

```bash
./start.sh
```

### 4. Access Interface

- **Frontend**: http://localhost:3000
- **API Docs**: http://localhost:8000/docs
- **API Health**: http://localhost:8000/health

### 5. Stop Services

```bash
./stop.sh
```

## Production Deployment

### Option 1: Single Server (DigitalOcean/Linode)

#### 1. Create Droplet/Instance

```bash
# Recommended specs
- CPU: 4-8 vCPUs
- RAM: 8-16 GB
- Storage: 80 GB SSD
- OS: Ubuntu 22.04 LTS
```

#### 2. Install Docker

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo apt install docker-compose-plugin -y

# Add user to docker group
sudo usermod -aG docker $USER
newgrp docker
```

#### 3. Clone and Deploy

```bash
git clone https://github.com/yourusername/arcAdE.git
cd arcAdE

# Build images
./build.sh

# Start services
./start.sh
```

#### 4. Configure Firewall

```bash
# UFW (Ubuntu)
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS
sudo ufw allow 3000/tcp  # Frontend
sudo ufw allow 8000/tcp  # Backend API
sudo ufw enable
```

#### 5. Setup Reverse Proxy (Optional)

Use Nginx or Traefik for SSL and domain mapping:

```nginx
server {
    listen 80;
    server_name arcade.yourdomain.com;

    location / {
        proxy_pass http://localhost:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
    }

    location /api/ {
        proxy_pass http://localhost:8000/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
    }
}
```

#### 6. SSL with Let's Encrypt

```bash
sudo apt install certbot python3-certbot-nginx -y
sudo certbot --nginx -d arcade.yourdomain.com
```

### Option 2: Docker Swarm

#### 1. Initialize Swarm

```bash
docker swarm init
```

#### 2. Deploy Stack

```bash
docker stack deploy -c docker-compose.yml arcade
```

#### 3. Scale Services

```bash
docker service scale arcade_backend=3
```

### Option 3: Kubernetes

#### 1. Create Kubernetes Manifests

```yaml
# k8s/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: arcade-backend
spec:
  replicas: 3
  selector:
    matchLabels:
      app: arcade-backend
  template:
    metadata:
      labels:
        app: arcade-backend
    spec:
      containers:
      - name: backend
        image: arcade-backend:latest
        ports:
        - containerPort: 8000
        env:
        - name: MAX_CONTAINERS
          value: "10"
```

#### 2. Deploy

```bash
kubectl apply -f k8s/
```

## Environment Configuration

### Backend Environment Variables

Create `backend/.env`:

```env
# Docker
DOCKER_HOST=unix:///var/run/docker.sock

# Limits
MAX_CONTAINERS=10
DEFAULT_RAM=128
DEFAULT_CPU_CORES=1

# Storage
STORAGE_PATH=/app/vm_images

# API
API_HOST=0.0.0.0
API_PORT=8000
DEBUG=False

# Cleanup
CONTAINER_TIMEOUT=3600
CLEANUP_INTERVAL=300
```

## Monitoring

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f backend

# Container logs
docker logs <container_id>
```

### Health Checks

```bash
# API health
curl http://localhost:8000/health

# Container status
curl http://localhost:8000/list
```

## Backup Strategy

### 1. Backup VM Images

```bash
# Backup all user VM images
tar -czf vm_images_backup_$(date +%Y%m%d).tar.gz vm_images/
```

### 2. Backup Configuration

```bash
# Backup config files
tar -czf config_backup_$(date +%Y%m%d).tar.gz \
  backend/.env \
  docker-compose.yml \
  nginx.conf
```

### 3. Automated Backups

Add to crontab:

```bash
# Backup VM images daily at 2 AM
0 2 * * * /path/to/backup-script.sh
```

## Performance Tuning

### 1. Docker Daemon Configuration

Edit `/etc/docker/daemon.json`:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  },
  "default-ulimits": {
    "nofile": {
      "Name": "nofile",
      "Hard": 64000,
      "Soft": 64000
    }
  }
}
```

Restart Docker:
```bash
sudo systemctl restart docker
```

### 2. Increase File Descriptors

```bash
# Add to /etc/security/limits.conf
* soft nofile 64000
* hard nofile 64000
```

### 3. Optimize Storage

Use SSD storage for `vm_images/` directory:

```bash
# Mount SSD to vm_images
sudo mount /dev/sdb1 /path/to/arcAdE/vm_images
```

## Troubleshooting

### Container Won't Start

```bash
# Check Docker daemon
sudo systemctl status docker

# Check logs
docker-compose logs backend

# Rebuild images
docker-compose build --no-cache
```

### VNC Connection Failed

```bash
# Check container networking
docker network inspect arcade-network

# Verify port mapping
docker ps

# Test VNC port
telnet localhost 6080
```

### Out of Memory

```bash
# Check memory usage
docker stats

# Reduce MAX_CONTAINERS in backend/.env
MAX_CONTAINERS=5

# Restart backend
docker-compose restart backend
```

## Scaling Guidelines

### Single Server Capacity

| Server Specs | Max Concurrent VMs | Recommended VMs |
|--------------|-------------------|-----------------|
| 4 CPU, 8GB RAM | 10-15 | 8 |
| 8 CPU, 16GB RAM | 20-30 | 20 |
| 16 CPU, 32GB RAM | 40-60 | 40 |

### Multi-Server Setup

Use Docker Swarm or Kubernetes for horizontal scaling:

- **3 backend nodes**: 60+ concurrent VMs
- **Load balancer**: Distribute API requests
- **Shared storage**: NFS or GlusterFS for VM images

## Security Checklist

- [ ] Firewall configured
- [ ] SSL certificate installed
- [ ] Docker socket protected
- [ ] Regular backups enabled
- [ ] Monitoring setup
- [ ] Log rotation configured
- [ ] Resource limits enforced
- [ ] Container isolation verified

## Support

For issues and questions:
- GitHub Issues: https://github.com/yourusername/arcAdE/issues
- Documentation: https://github.com/yourusername/arcAdE/wiki
