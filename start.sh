#!/bin/bash
# Start script for arcAdE

set -e

echo "🚀 Starting arcAdE..."

# Check if images exist
if ! docker images | grep -q "arcade-dos"; then
    echo "⚠️  Emulator images not found. Running build first..."
    ./build.sh
fi

# Create vm_images directory if it doesn't exist
mkdir -p vm_images

# Start services
echo "🎮 Starting services..."
docker-compose up -d

echo ""
echo "✅ arcAdE is running!"
echo ""
echo "🌐 Frontend: http://localhost:3000"
echo "📚 API Docs: http://localhost:8000/docs"
echo ""
echo "To view logs:"
echo "  docker-compose logs -f"
echo ""
echo "To stop:"
echo "  docker-compose down"
