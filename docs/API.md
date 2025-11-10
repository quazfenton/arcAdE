# API Documentation

## Base URL

```
http://localhost:8000
```

## Authentication

Currently, no authentication is required. This will be added in future versions.

## Endpoints

### 1. Health Check

**GET** `/health`

Check API health status.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00",
  "active_containers": 3,
  "max_containers": 10
}
```

---

### 2. Launch VM

**POST** `/launch`

Launch a new virtual machine container.

**Request Body:**
```json
{
  "os_type": "dos",
  "user_id": "user123",
  "ram": 128,
  "cpu_cores": 2
}
```

**Parameters:**
- `os_type` (string, required): OS type - "dos", "windows95", or "linux"
- `user_id` (string, required): Unique user identifier
- `ram` (integer, optional): RAM in MB (default: OS-specific)
- `cpu_cores` (integer, optional): Number of CPU cores (default: 1)

**Response:**
```json
{
  "container_id": "abc123def456",
  "container_name": "arcade-dos-user123-1234567890",
  "os_type": "dos",
  "vnc_url": "ws://localhost:6080",
  "vnc_port": 6080,
  "status": "running",
  "ram_mb": 128,
  "cpu_cores": 2
}
```

**Error Responses:**
- `400 Bad Request`: Invalid OS type or parameters
- `500 Internal Server Error`: Launch failed

---

### 3. Stop VM

**POST** `/stop/{container_id}`

Stop and remove a running VM container.

**Path Parameters:**
- `container_id` (string, required): Container ID

**Response:**
```json
{
  "status": "stopped",
  "container_id": "abc123def456"
}
```

**Error Responses:**
- `404 Not Found`: Container not found
- `500 Internal Server Error`: Stop failed

---

### 4. Get Container Status

**GET** `/status/{container_id}`

Get status of a specific container.

**Path Parameters:**
- `container_id` (string, required): Container ID

**Response:**
```json
{
  "container_id": "abc123def456",
  "container_name": "arcade-dos-user123-1234567890",
  "status": "running",
  "os_type": "dos",
  "vnc_port": 6080,
  "uptime_seconds": 1234.56
}
```

**Error Responses:**
- `404 Not Found`: Container not found

---

### 5. List Active Containers

**GET** `/list`

List all active VM containers.

**Response:**
```json
{
  "active_containers": 3,
  "max_containers": 10,
  "containers": [
    {
      "container_id": "abc123",
      "container_name": "arcade-dos-user1-1234567890",
      "os_type": "dos",
      "user_id": "user1",
      "status": "running",
      "vnc_port": 6080,
      "uptime_seconds": 1234.56
    }
  ]
}
```

---

### 6. Create Snapshot

**POST** `/snapshot/{container_id}`

Create a snapshot of the VM disk.

**Path Parameters:**
- `container_id` (string, required): Container ID

**Request Body:**
```json
{
  "snapshot_name": "my_snapshot"
}
```

**Response:**
```json
{
  "status": "success",
  "container_id": "abc123def456",
  "snapshot_name": "my_snapshot"
}
```

**Error Responses:**
- `404 Not Found`: Container not found
- `500 Internal Server Error`: Snapshot creation failed

---

### 7. Manual Cleanup

**POST** `/cleanup`

Manually trigger cleanup of old containers.

**Query Parameters:**
- `max_age_seconds` (integer, optional): Max age in seconds

**Response:**
```json
{
  "status": "success",
  "cleaned_containers": 2
}
```

---

## Error Handling

All errors return JSON with detail message:

```json
{
  "detail": "Error message here"
}
```

## Rate Limiting

Not currently implemented. Will be added in future versions.

## Examples

### Python

```python
import requests

# Launch VM
response = requests.post('http://localhost:8000/launch', json={
    'os_type': 'dos',
    'user_id': 'user123',
    'ram': 128,
    'cpu_cores': 1
})

data = response.json()
container_id = data['container_id']
vnc_port = data['vnc_port']

# Stop VM
requests.post(f'http://localhost:8000/stop/{container_id}')
```

### cURL

```bash
# Launch VM
curl -X POST http://localhost:8000/launch \
  -H "Content-Type: application/json" \
  -d '{"os_type":"dos","user_id":"user123","ram":128}'

# List containers
curl http://localhost:8000/list

# Stop VM
curl -X POST http://localhost:8000/stop/abc123def456
```

### JavaScript

```javascript
// Launch VM
const response = await fetch('http://localhost:8000/launch', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    os_type: 'dos',
    user_id: 'user123',
    ram: 128,
    cpu_cores: 1
  })
});

const data = await response.json();
console.log('VNC URL:', data.vnc_url);
```

## WebSocket (VNC Connection)

After launching a VM, connect to the VNC WebSocket:

```javascript
import RFB from 'novnc-core';

const rfb = new RFB(
  document.getElementById('vnc-container'),
  `ws://localhost:${vnc_port}`
);

rfb.scaleViewport = true;
rfb.resizeSession = true;
```

## Status Codes

| Code | Description |
|------|-------------|
| 200 | Success |
| 400 | Bad Request |
| 404 | Not Found |
| 500 | Internal Server Error |

## OpenAPI Specification

Full OpenAPI spec available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- JSON: `http://localhost:8000/openapi.json`
