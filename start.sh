#!/bin/bash
# Startup script for PKI-Based 2FA Microservice

set -e

echo "================================"
echo "PKI-Based 2FA Microservice"
echo "================================"

echo "Checking Docker installation..."
if ! command -v docker &> /dev/null; then
    echo "Error: Docker is not installed"
    exit 1
fi

echo "Checking docker-compose..."
if ! command -v docker-compose &> /dev/null; then
    echo "Error: docker-compose is not installed"
    exit 1
fi

echo ""
echo "Building Docker image..."
docker-compose build

echo ""
echo "Starting services..."
docker-compose up -d

echo ""
echo "Waiting for API to be ready..."
max_attempts=30
attempt=0

while [ $attempt -lt $max_attempts ]; do
    if curl -s -f http://localhost:8080/health > /dev/null 2>&1; then
        echo "✓ API is ready!"
        break
    fi
    echo "  Waiting... ($((attempt + 1))/$max_attempts)"
    sleep 1
    attempt=$((attempt + 1))
done

if [ $attempt -eq $max_attempts ]; then
    echo "✗ API failed to start within timeout"
    docker-compose logs app
    exit 1
fi

echo ""
echo "✓ Service is running!"
echo ""
echo "API Endpoint: http://localhost:8080"
echo "Health Check: http://localhost:8080/health"
echo ""
echo "View logs: docker-compose logs -f app"
echo "Stop services: docker-compose down"
echo ""
