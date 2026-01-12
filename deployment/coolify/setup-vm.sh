#!/bin/bash
# IntelliBooks Studio - VM Setup Script for Coolify
# Run this script on your GCP VM to prepare it for deployment

set -e

echo "=========================================="
echo "  IntelliBooks Studio - VM Setup"
echo "=========================================="
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo "Please run as root or with sudo"
    exit 1
fi

# Update system
echo "[1/5] Updating system packages..."
apt-get update && apt-get upgrade -y

# Install basic tools
echo "[2/5] Installing basic tools..."
apt-get install -y curl wget git ufw

# Install Docker (if not already installed)
if ! command -v docker &> /dev/null; then
    echo "[3/5] Installing Docker..."
    curl -fsSL https://get.docker.com -o get-docker.sh
    sh get-docker.sh
    rm get-docker.sh
else
    echo "[3/5] Docker already installed"
fi

# Install Docker Compose (if not already installed)
if ! command -v docker-compose &> /dev/null; then
    echo "[4/5] Installing Docker Compose..."
    curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose
else
    echo "[4/5] Docker Compose already installed"
fi

# Install Coolify (if not already installed)
if ! docker ps | grep -q coolify; then
    echo "[5/5] Installing Coolify..."
    curl -fsSL https://cdn.coollabs.io/coolify/install.sh | bash
else
    echo "[5/5] Coolify already installed"
fi

# Configure firewall (basic setup)
echo ""
echo "Configuring firewall..."
ufw --force enable
ufw allow 22/tcp    # SSH
ufw allow 80/tcp    # HTTP
ufw allow 443/tcp   # HTTPS
ufw allow 8000/tcp  # Coolify

# Get external IP
EXTERNAL_IP=$(curl -s ifconfig.me || curl -s icanhazip.com || echo "Unable to detect")

echo ""
echo "=========================================="
echo "  Setup Complete!"
echo "=========================================="
echo ""
echo "VM External IP: $EXTERNAL_IP"
echo ""
echo "Next Steps:"
echo "1. Access Coolify at: http://$EXTERNAL_IP:8000"
echo "2. Complete Coolify setup wizard"
echo "3. Follow deployment/coolify/README.md for deployment"
echo ""
echo "Firewall Status:"
ufw status
echo ""

