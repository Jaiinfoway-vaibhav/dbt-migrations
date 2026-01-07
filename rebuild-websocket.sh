#!/bin/bash
# Quick script to rebuild websocket with python-multipart fix

echo "Rebuilding websocket image with python-multipart..."
docker stop websocket-test 2>/dev/null || true
docker rm websocket-test 2>/dev/null || true
docker rmi websocket:test 2>/dev/null || true

echo "Building new image..."
docker build -t websocket:test -f services/websocket/Dockerfile.cloudrun services/websocket

echo ""
echo "Build complete! Now run: ./run-container.sh websocket"

