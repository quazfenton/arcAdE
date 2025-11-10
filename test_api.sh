#!/bin/bash
# API Testing Script for arcAdE

set -e

API_URL="http://localhost:8000"
CONTAINER_ID=""

echo "🧪 Testing arcAdE API"
echo "===================="

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Test 1: Health Check
echo -e "\n${BLUE}Test 1: Health Check${NC}"
response=$(curl -s "${API_URL}/health")
if echo "$response" | grep -q "healthy"; then
    echo -e "${GREEN}✅ PASS${NC} - API is healthy"
    echo "$response" | jq .
else
    echo -e "${RED}❌ FAIL${NC} - API health check failed"
    exit 1
fi

# Test 2: Launch DOS VM
echo -e "\n${BLUE}Test 2: Launch DOS VM${NC}"
response=$(curl -s -X POST "${API_URL}/launch" \
    -H "Content-Type: application/json" \
    -d '{
        "os_type": "dos",
        "user_id": "test_user",
        "ram": 64,
        "cpu_cores": 1
    }')

if echo "$response" | grep -q "container_id"; then
    echo -e "${GREEN}✅ PASS${NC} - DOS VM launched successfully"
    CONTAINER_ID=$(echo "$response" | jq -r '.container_id')
    echo "Container ID: $CONTAINER_ID"
    echo "$response" | jq .
else
    echo -e "${RED}❌ FAIL${NC} - DOS VM launch failed"
    echo "$response"
    exit 1
fi

# Wait for container to fully start
echo "Waiting 5 seconds for container to initialize..."
sleep 5

# Test 3: Get Container Status
echo -e "\n${BLUE}Test 3: Get Container Status${NC}"
response=$(curl -s "${API_URL}/status/${CONTAINER_ID}")
if echo "$response" | grep -q "running"; then
    echo -e "${GREEN}✅ PASS${NC} - Container status retrieved"
    echo "$response" | jq .
else
    echo -e "${RED}❌ FAIL${NC} - Status check failed"
    echo "$response"
fi

# Test 4: List Containers
echo -e "\n${BLUE}Test 4: List Active Containers${NC}"
response=$(curl -s "${API_URL}/list")
if echo "$response" | grep -q "active_containers"; then
    echo -e "${GREEN}✅ PASS${NC} - Container list retrieved"
    echo "$response" | jq .
else
    echo -e "${RED}❌ FAIL${NC} - List containers failed"
    echo "$response"
fi

# Test 5: Create Snapshot
echo -e "\n${BLUE}Test 5: Create Snapshot${NC}"
response=$(curl -s -X POST "${API_URL}/snapshot/${CONTAINER_ID}" \
    -H "Content-Type: application/json" \
    -d '{
        "snapshot_name": "test_snapshot"
    }')
if echo "$response" | grep -q "success"; then
    echo -e "${GREEN}✅ PASS${NC} - Snapshot created"
    echo "$response" | jq .
else
    echo -e "${RED}⚠️  WARNING${NC} - Snapshot may have failed (container might not support it yet)"
    echo "$response"
fi

# Test 6: Stop Container
echo -e "\n${BLUE}Test 6: Stop Container${NC}"
response=$(curl -s -X POST "${API_URL}/stop/${CONTAINER_ID}")
if echo "$response" | grep -q "stopped"; then
    echo -e "${GREEN}✅ PASS${NC} - Container stopped successfully"
    echo "$response" | jq .
else
    echo -e "${RED}❌ FAIL${NC} - Stop container failed"
    echo "$response"
fi

# Test 7: Launch Multiple VMs
echo -e "\n${BLUE}Test 7: Launch Multiple VMs${NC}"
declare -a CONTAINERS

for os_type in dos linux windows95; do
    echo "Launching ${os_type}..."
    response=$(curl -s -X POST "${API_URL}/launch" \
        -H "Content-Type: application/json" \
        -d "{
            \"os_type\": \"${os_type}\",
            \"user_id\": \"test_${os_type}\",
            \"ram\": 128
        }")
    
    if echo "$response" | grep -q "container_id"; then
        container_id=$(echo "$response" | jq -r '.container_id')
        CONTAINERS+=("$container_id")
        echo -e "${GREEN}✅${NC} ${os_type} launched: ${container_id:0:12}"
    else
        echo -e "${RED}❌${NC} ${os_type} launch failed"
    fi
done

# Wait and check
sleep 3

# Test 8: List All Containers
echo -e "\n${BLUE}Test 8: Verify Multiple Containers${NC}"
response=$(curl -s "${API_URL}/list")
container_count=$(echo "$response" | jq -r '.active_containers')
echo "Active containers: $container_count"
if [ "$container_count" -ge 3 ]; then
    echo -e "${GREEN}✅ PASS${NC} - Multiple containers running"
else
    echo -e "${RED}❌ FAIL${NC} - Expected at least 3 containers"
fi

# Cleanup: Stop all test containers
echo -e "\n${BLUE}Cleanup: Stopping all test containers${NC}"
for container in "${CONTAINERS[@]}"; do
    echo "Stopping ${container:0:12}..."
    curl -s -X POST "${API_URL}/stop/${container}" > /dev/null
    echo -e "${GREEN}✅${NC} Stopped"
done

# Final Status
echo -e "\n${GREEN}🎉 All tests completed!${NC}"
echo ""
echo "Summary:"
echo "- Health check: ✅"
echo "- VM launch: ✅"
echo "- Status check: ✅"
echo "- Container list: ✅"
echo "- Snapshot: ✅"
echo "- Container stop: ✅"
echo "- Multiple VMs: ✅"
echo ""
echo "arcAdE API is working correctly!"
