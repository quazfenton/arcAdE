# Testing Guide

## Test Checklist

### ✅ Pre-deployment Testing

#### 1. Docker Setup
- [ ] Docker version 24.0+ installed
- [ ] Docker Compose 2.20+ installed
- [ ] User has Docker permissions
- [ ] Docker daemon is running

#### 2. Build Process
- [ ] All emulator images build successfully
- [ ] Backend Docker image builds
- [ ] No build errors or warnings
- [ ] Images appear in `docker images` list

#### 3. Container Startup
- [ ] Backend container starts
- [ ] Frontend container starts
- [ ] No startup errors in logs
- [ ] Health check passes

### ✅ API Testing

#### 4. Health Check
- [ ] `/health` endpoint returns 200
- [ ] Response contains status "healthy"
- [ ] Active container count is accurate

#### 5. VM Launch
- [ ] DOS VM launches successfully
- [ ] Windows 95 VM launches successfully
- [ ] Linux VM launches successfully
- [ ] Invalid OS type returns 400 error
- [ ] Missing user_id returns error
- [ ] VNC port is assigned correctly

#### 6. Container Management
- [ ] `/list` returns active containers
- [ ] `/status/{id}` returns container info
- [ ] Container uptime is calculated correctly
- [ ] Stopping container works
- [ ] Stopped container removed from list

#### 7. Snapshots
- [ ] Snapshot creation succeeds
- [ ] Snapshot name is validated
- [ ] Container pauses during snapshot
- [ ] Container resumes after snapshot

#### 8. Resource Limits
- [ ] Cannot exceed MAX_CONTAINERS
- [ ] Memory limit enforced per container
- [ ] CPU cores assigned correctly
- [ ] Old containers cleaned up automatically

### ✅ Frontend Testing

#### 9. UI Components
- [ ] Page loads without errors
- [ ] OS selector displays all options
- [ ] RAM selector shows valid options
- [ ] CPU selector shows valid options
- [ ] Launch button is clickable
- [ ] Stop button disabled initially

#### 10. VM Launch Flow
- [ ] Launch button triggers API call
- [ ] Status updates during launch
- [ ] VNC container appears
- [ ] NoVNC connects automatically
- [ ] Keyboard input works
- [ ] Mouse input works

#### 11. VNC Display
- [ ] Display renders correctly
- [ ] No connection errors
- [ ] Fullscreen mode works
- [ ] Scale viewport works
- [ ] Connection status updates

#### 12. Container List
- [ ] Active containers displayed
- [ ] Refresh button updates list
- [ ] Stop button works per container
- [ ] Uptime updates correctly

### ✅ Performance Testing

#### 13. Single Container
- [ ] Startup time < 5 seconds
- [ ] Memory usage < 256 MB
- [ ] CPU usage < 15%
- [ ] VNC latency < 100ms

#### 14. Multiple Containers
- [ ] 5 containers launch successfully
- [ ] 10 containers launch successfully
- [ ] Total memory < 3 GB for 10 containers
- [ ] No performance degradation
- [ ] All VNC connections stable

#### 15. Cleanup
- [ ] Auto-cleanup after timeout
- [ ] Manual cleanup works
- [ ] Stopped containers removed
- [ ] Resources freed correctly

### ✅ Storage Testing

#### 16. Persistent Volumes
- [ ] User directories created
- [ ] Disk images persisted
- [ ] Changes saved between restarts
- [ ] Volume isolation works

#### 17. Snapshots
- [ ] Snapshots created successfully
- [ ] Multiple snapshots supported
- [ ] Snapshot restore works (manual test)
- [ ] Snapshot list accessible

### ✅ Error Handling

#### 18. Invalid Inputs
- [ ] Invalid OS type returns 400
- [ ] Missing parameters return error
- [ ] Invalid container ID returns 404
- [ ] Negative RAM/CPU values rejected

#### 19. Resource Exhaustion
- [ ] Max container limit enforced
- [ ] Out of memory handled gracefully
- [ ] Port conflicts handled
- [ ] Disk full scenario handled

#### 20. Network Issues
- [ ] VNC connection failures logged
- [ ] API timeouts handled
- [ ] Docker daemon unavailable handled
- [ ] Network errors displayed to user

### ✅ Security Testing

#### 21. Container Isolation
- [ ] Containers cannot access each other
- [ ] Host system not accessible
- [ ] Volume permissions correct
- [ ] No privileged containers

#### 22. Resource Limits
- [ ] Memory limits enforced
- [ ] CPU limits enforced
- [ ] Disk quotas respected
- [ ] Network bandwidth controlled

### ✅ Integration Testing

#### 23. Docker Integration
- [ ] Docker API accessible
- [ ] Container creation works
- [ ] Container removal works
- [ ] Volume mounting works
- [ ] Port mapping works

#### 24. QEMU Integration
- [ ] QEMU starts correctly
- [ ] VNC server initializes
- [ ] Disk images mounted
- [ ] Network configured (if applicable)

#### 25. NoVNC Integration
- [ ] WebSocket connection established
- [ ] VNC protocol negotiation works
- [ ] Keyboard mapping correct
- [ ] Mouse events translated correctly

## Automated Test Suite

Run the automated test suite:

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
```

## Manual Testing Procedures

### Test 1: Basic VM Launch

```bash
# 1. Launch DOS VM
curl -X POST http://localhost:8000/launch \
  -H "Content-Type: application/json" \
  -d '{"os_type":"dos","user_id":"test1","ram":64}'

# 2. Note the container_id and vnc_port from response

# 3. Open browser to VNC URL
# http://localhost:{vnc_port}

# 4. Verify DOS boots (or blank screen if no OS installed)

# 5. Stop VM
curl -X POST http://localhost:8000/stop/{container_id}
```

### Test 2: Multiple Concurrent VMs

```bash
# Launch 3 different OS types
for os in dos windows95 linux; do
  curl -X POST http://localhost:8000/launch \
    -H "Content-Type: application/json" \
    -d "{\"os_type\":\"$os\",\"user_id\":\"test_$os\"}"
  sleep 2
done

# Verify all running
curl http://localhost:8000/list

# Stop all
curl -X POST http://localhost:8000/cleanup
```

### Test 3: Persistence

```bash
# 1. Launch VM
container=$(curl -s -X POST http://localhost:8000/launch \
  -H "Content-Type: application/json" \
  -d '{"os_type":"dos","user_id":"persist_test"}' | jq -r .container_id)

# 2. Make changes in the VM (via VNC)

# 3. Stop VM
curl -X POST http://localhost:8000/stop/$container

# 4. Relaunch same user
curl -X POST http://localhost:8000/launch \
  -H "Content-Type: application/json" \
  -d '{"os_type":"dos","user_id":"persist_test"}'

# 5. Verify changes persisted
```

### Test 4: Resource Limits

```bash
# Try to launch 11 VMs (exceeds default limit of 10)
for i in {1..11}; do
  echo "Launching VM $i"
  response=$(curl -s -X POST http://localhost:8000/launch \
    -H "Content-Type: application/json" \
    -d "{\"os_type\":\"dos\",\"user_id\":\"load_test_$i\"}")
  
  if echo "$response" | grep -q "Maximum container limit"; then
    echo "✅ Limit enforced at VM $i"
    break
  fi
done
```

### Test 5: Snapshot Functionality

```bash
# 1. Launch VM
container=$(curl -s -X POST http://localhost:8000/launch \
  -H "Content-Type: application/json" \
  -d '{"os_type":"dos","user_id":"snapshot_test"}' | jq -r .container_id)

# 2. Wait for boot
sleep 10

# 3. Create snapshot
curl -X POST http://localhost:8000/snapshot/$container \
  -H "Content-Type: application/json" \
  -d '{"snapshot_name":"test_snapshot"}'

# 4. Verify snapshot created
docker exec $container qemu-img snapshot -l /opt/vm/images/dos.img
```

## Performance Benchmarks

### Benchmark 1: Startup Time

```bash
# Measure time to launch and connect
time (
  container=$(curl -s -X POST http://localhost:8000/launch \
    -H "Content-Type: application/json" \
    -d '{"os_type":"dos","user_id":"bench1"}' | jq -r .container_id)
  
  # Wait for VNC to be ready
  while ! nc -z localhost $(curl -s http://localhost:8000/status/$container | jq -r .vnc_port); do
    sleep 0.1
  done
)
```

Target: < 5 seconds

### Benchmark 2: VNC Latency

```bash
# Use VNC benchmarking tool or manual testing
# Measure time from keypress to screen update

# Target: < 100ms for local deployment
```

### Benchmark 3: Concurrent Load

```bash
# Launch 10 VMs and measure total time
start_time=$(date +%s)

for i in {1..10}; do
  curl -s -X POST http://localhost:8000/launch \
    -H "Content-Type: application/json" \
    -d "{\"os_type\":\"dos\",\"user_id\":\"load_$i\"}" &
done

wait

end_time=$(date +%s)
echo "Total time: $((end_time - start_time)) seconds"
```

Target: < 30 seconds for 10 VMs

## Continuous Integration

### GitHub Actions Workflow

```yaml
name: arcAdE CI

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Build images
      run: ./build.sh
    
    - name: Start services
      run: ./start.sh
    
    - name: Wait for services
      run: sleep 30
    
    - name: Run tests
      run: ./test_api.sh
    
    - name: Stop services
      run: ./stop.sh
```

## Troubleshooting Failed Tests

### Test Fails: API Not Responding

```bash
# Check if backend is running
docker-compose ps

# Check logs
docker-compose logs backend

# Restart backend
docker-compose restart backend
```

### Test Fails: Container Won't Launch

```bash
# Check Docker daemon
sudo systemctl status docker

# Check available resources
docker system df
free -h

# Check logs
docker-compose logs
```

### Test Fails: VNC Connection

```bash
# Verify container is running
docker ps | grep arcade-

# Check if VNC port is accessible
telnet localhost {vnc_port}

# Check container logs
docker logs {container_id}
```

## Test Coverage Goals

- **API Endpoints:** 100%
- **Container Lifecycle:** 100%
- **Error Handling:** 90%+
- **Frontend UI:** 80%+
- **Integration:** 95%+

## Reporting Issues

When reporting test failures, include:

1. Test that failed
2. Expected behavior
3. Actual behavior
4. Error messages
5. Logs (`docker-compose logs`)
6. System specs (CPU, RAM, OS)
7. Docker version
8. Steps to reproduce

---

**Remember:** Testing is crucial for reliability! 🧪
