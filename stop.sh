#!/bin/bash
# Stop script for arcAdE

set -e

echo "🛑 Stopping arcAdE..."

# Stop all services
docker-compose down

# Optional: Stop and remove all arcade containers
echo "Cleaning up VM containers..."
docker ps -a | grep "arcade-" | awk '{print $1}' | xargs -r docker rm -f

echo "✅ arcAdE stopped successfully!"
