#!/bin/bash
# Build script for arcAdE

set -e

echo "🎮 Building arcAdE - Containerized Retro Computing Emulator Farm"
echo "================================================================"

# Build emulator containers
echo "📦 Building DOS emulator..."
docker build -t arcade-dos:latest ./emulator-containers/dos

echo "📦 Building Windows 95 emulator..."
docker build -t arcade-windows95:latest ./emulator-containers/windows95

echo "📦 Building Linux emulator..."
docker build -t arcade-linux:latest ./emulator-containers/linux

# Build backend and frontend
echo "📦 Building orchestrator backend and frontend..."
docker-compose build

echo "✅ Build completed successfully!"
echo ""
echo "To start arcAdE, run:"
echo "  docker-compose up -d"
echo ""
echo "Access the interface at: http://localhost:3000"
echo "API documentation at: http://localhost:8000/docs"
