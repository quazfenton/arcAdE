#!/bin/bash
# Real-time monitoring script for arcAdE

API_URL="http://localhost:8000"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

clear_screen() {
    clear
    echo -e "${BLUE}╔══════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║       🕹️  arcAdE Monitoring Dashboard 🕹️           ║${NC}"
    echo -e "${BLUE}╚══════════════════════════════════════════════════════╝${NC}"
    echo ""
}

show_api_status() {
    echo -e "${YELLOW}API Health:${NC}"
    health=$(curl -s "${API_URL}/health" 2>/dev/null)
    
    if [ $? -eq 0 ]; then
        status=$(echo "$health" | jq -r '.status' 2>/dev/null)
        active=$(echo "$health" | jq -r '.active_containers' 2>/dev/null)
        max=$(echo "$health" | jq -r '.max_containers' 2>/dev/null)
        
        if [ "$status" = "healthy" ]; then
            echo -e "  Status: ${GREEN}●${NC} Healthy"
        else
            echo -e "  Status: ${RED}●${NC} Unhealthy"
        fi
        
        echo -e "  Active Containers: ${active}/${max}"
    else
        echo -e "  Status: ${RED}●${NC} Unreachable"
    fi
    echo ""
}

show_containers() {
    echo -e "${YELLOW}Active Containers:${NC}"
    
    containers=$(curl -s "${API_URL}/list" 2>/dev/null)
    
    if [ $? -eq 0 ]; then
        count=$(echo "$containers" | jq -r '.active_containers' 2>/dev/null)
        
        if [ "$count" = "0" ]; then
            echo -e "  ${RED}No active containers${NC}"
        else
            echo "$containers" | jq -r '.containers[] | "  • \(.os_type) | User: \(.user_id) | Port: \(.vnc_port) | Uptime: \(.uptime_seconds | floor / 60)m"' 2>/dev/null
        fi
    else
        echo -e "  ${RED}Unable to fetch containers${NC}"
    fi
    echo ""
}

show_docker_stats() {
    echo -e "${YELLOW}Docker Resource Usage:${NC}"
    
    # Count arcade containers
    arcade_count=$(docker ps | grep -c "arcade-" || echo "0")
    echo -e "  Total arcade containers: ${arcade_count}"
    
    # Show resource usage
    if [ "$arcade_count" -gt 0 ]; then
        docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" \
            | grep "arcade-" | head -5 | while read line; do
            echo -e "  ${line}"
        done
    fi
    echo ""
}

show_system_info() {
    echo -e "${YELLOW}System Resources:${NC}"
    
    # CPU usage
    cpu_usage=$(top -bn1 | grep "Cpu(s)" | sed "s/.*, *\([0-9.]*\)%* id.*/\1/" | awk '{print 100 - $1"%"}')
    echo -e "  CPU Usage: ${cpu_usage}"
    
    # Memory usage
    mem_usage=$(free | grep Mem | awk '{printf "%.1f%%", $3/$2 * 100.0}')
    echo -e "  Memory Usage: ${mem_usage}"
    
    # Disk usage
    disk_usage=$(df -h . | awk 'NR==2 {print $5}')
    echo -e "  Disk Usage: ${disk_usage}"
    echo ""
}

# Main monitoring loop
while true; do
    clear_screen
    show_api_status
    show_containers
    show_docker_stats
    show_system_info
    
    echo -e "${BLUE}Press Ctrl+C to exit | Refreshing every 5 seconds...${NC}"
    
    sleep 5
done
