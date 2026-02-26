# Deployment Guide - PKI-Based 2FA Microservice

## Prerequisites

- Docker & Docker Compose (v20.10+)
- Linux/Mac/Windows with WSL2
- At least 2GB available disk space
- Port 8080 available

## Quick Start (5 minutes)

### 1. Clone or Download

```bash
cd /path/to/workspace
git clone <repository-url> pki-2fa-service
cd pki-2fa-service
```

### 2. Build & Start

```bash
docker-compose up --build
```

### 3. Verify

```bash
curl http://localhost:8080/health
```

Expected response:

```json
{ "status": "ok", "timestamp": 1766317273.123 }
```

---

## Complete Workflow

### Step 1: Setup Environment

```bash
# Set up .env file (optional - defaults are fine)
cat > .env << EOF
# API Configuration
API_HOST=0.0.0.0
API_PORT=8080

# Logging
LOG_LEVEL=INFO
EOF
```

### Step 2: Build Docker Image

```bash
# Build image with all dependencies
docker-compose build

# Verify build
docker images | grep pki-2fa
```

### Step 3: Start Services

```bash
# Start in background
docker-compose up -d

# Check status
docker-compose ps

# Monitor logs
docker-compose logs -f app
```

### Step 4: Test API

```bash
# Method 1: Using Python test script
python test_api.py

# Method 2: Using curl directly
curl -s http://localhost:8080/health | python -m json.tool

# Method 3: Manual API testing
python

import requests, base64, json
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend

# Generate test RSA key
private_key = rsa.generate_private_key(
    public_exponent=65537,
    key_size=2048,
    backend=default_backend()
)
public_key = private_key.public_key()

# Test seed
test_seed = "d8a15b4bc0d5cff2a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e"

# Encrypt
encrypted = public_key.encrypt(
    test_seed.encode(),
    padding.OAEP(
        mgf=padding.MGF1(algorithm=hashes.SHA256()),
        algorithm=hashes.SHA256(),
        label=None,
    )
)

# Send to API
encrypted_b64 = base64.b64encode(encrypted).decode()
response = requests.post(
    "http://localhost:8080/decrypt-seed",
    json={
        "encrypted_seed": encrypted_b64,
        "student_id": "23a91a1211"
    }
)
print(response.json())
```

---

## Production Deployment

### Using Docker Swarm

```bash
# Initialize swarm
docker swarm init

# Deploy stack
docker stack deploy -c docker-compose.yml pki-app
```

### Using Kubernetes

```bash
# Create deployment
kubectl apply -f - << EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pki-2fa-app
spec:
  replicas: 2
  selector:
    matchLabels:
      app: pki-2fa
  template:
    metadata:
      labels:
        app: pki-2fa
    spec:
      containers:
      - name: app
        image: pki-2fa-app:latest
        ports:
        - containerPort: 8080
        volumeMounts:
        - name: data
          mountPath: /data
      volumes:
      - name: data
        persistentVolumeClaim:
          claimName: pki-data-pvc
---
apiVersion: v1
kind: Service
metadata:
  name: pki-2fa-service
spec:
  selector:
    app: pki-2fa
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8080
  type: LoadBalancer
EOF
```

### Using Azure Container Instances

```bash
# Create resource group
az group create -n pki-app -l eastus

# Deploy container
az container create \
  --resource-group pki-app \
  --name pki-2fa-app \
  --image pki-2fa-app:latest \
  --ports 8080 \
  --environment-variables API_HOST=0.0.0.0 API_PORT=8080 \
  --volumes /data \
  --azure-file-volume-share-name pki-data

# Get public IP
az container show --resource-group pki-app --name pki-2fa-app \
  --query ipAddress.fqdn
```

---

## Configuration

### Environment Variables

```bash
# Application Settings
API_HOST=0.0.0.0        # Bind address
API_PORT=8080           # Bind port
LOG_LEVEL=INFO          # Logging level
PYTHONUNBUFFERED=1      # Unbuffered output
```

### Docker Compose Override

```yaml
# docker-compose.override.yml (local development)
version: "3.8"
services:
  app:
    environment:
      - LOG_LEVEL=DEBUG
    ports:
      - "8080:8080"
    volumes:
      - ./app:/app
```

---

## Monitoring & Logs

### View Logs

```bash
# All logs
docker-compose logs

# Continuous logs
docker-compose logs -f

# Specific service
docker-compose logs app

# Last 50 lines
docker-compose logs --tail=50
```

### Health Check

```bash
# From host
curl -s http://localhost:8080/health

# From container
docker-compose exec app curl http://localhost:8080/health

# Check cron job logs
docker-compose exec app cat /data/cron.log
```

### Check Data

```bash
# List data files
docker-compose exec app ls -la /data/

# View seed file
docker-compose exec app cat /data/seed.txt

# View RSA keys
docker-compose exec app cat /data/keys.json | python -m json.tool
```

---

## Troubleshooting

### Issue: Container won't start

```bash
# Check logs
docker-compose logs app

# Check Docker status
docker ps -a
docker-compose ps

# Restart with clean slate
docker-compose down -v
docker-compose up --build
```

### Issue: Port 8080 already in use

```bash
# Option 1: Use different port
docker-compose -f docker-compose.yml -f docker-compose.override.yml up

# Option 2: Find and stop process
lsof -i :8080
kill -9 <PID>
```

### Issue: Permission denied errors

```bash
# Ensure Docker permissions
sudo usermod -aG docker $USER
newgrp docker

# Check file permissions in container
docker-compose exec app stat /data/seed.txt
```

### Issue: Seed file not created

```bash
# Verify API is running
docker-compose exec app curl http://localhost:8080/health

# Check for errors
docker-compose logs app | grep -i error

# Test decrypt endpoint manually
python test_api.py
```

---

## Backup & Recovery

### Backup Data

```bash
# Export volume
docker run --rm -v pki_data:/data -v $(pwd):/backup \
  alpine tar czf /backup/pki-data-backup.tar.gz -C /data .

# Backup entire container
docker-compose exec -T app tar czf /data/full-backup.tar.gz \
  /data/seed.txt /data/keys.json /data/auth_state.json
```

### Restore Data

```bash
# Restore from backup
docker run --rm -v pki_data:/data -v $(pwd):/backup \
  alpine tar xzf /backup/pki-data-backup.tar.gz -C /data
```

---

## Cleanup

### Stop Services

```bash
# Stop but keep data
docker-compose down

# Stop and remove volumes
docker-compose down -v

# Remove images
docker-compose down --rmi all
```

### Clean Up Images

```bash
# Remove specific image
docker rmi pki-2fa-app:latest

# Remove all dangling images
docker image prune -a
```

---

## Performance Tuning

### Resource Limits

```yaml
# docker-compose.yml
services:
  app:
    deploy:
      resources:
        limits:
          cpus: "1"
          memory: 512M
        reservations:
          cpus: "0.5"
          memory: 256M
```

### Network Optimization

```yaml
# Use host network (Linux only)
services:
  app:
    network_mode: host
```

---

## Security Hardening

### Additional Security Measures

1. **Use secrets management:**

   ```bash
   # Docker Secrets
   echo "your_seed_value" | docker secret create seed_secret -
   ```

2. **Enable TLS/HTTPS:**

   ```bash
   # Add reverse proxy with nginx
   # See docker-compose.prod.yml for example
   ```

3. **Implement rate limiting:**
   - Add nginx rate limiting proxy
   - Or use API gateway

4. **Network security:**
   - Run on private network only
   - Use firewall rules
   - Implement authentication gateway

---

## Support & Maintenance

### Regular Maintenance

```bash
# Check disk usage
docker system df

# Clean up unused resources
docker system prune -a

# Update base image
docker pull python:3.11-slim
docker-compose build --no-cache
```

### Monitoring Setup

Integrate with monitoring tools:

- Prometheus for metrics
- Grafana for visualization
- ELK stack for log aggregation
- Datadog or New Relic for APM

---

## Frequently Asked Questions

**Q: How do I change the port?**
A: Edit `docker-compose.yml` port mapping under `services.app.ports`

**Q: Can I run multiple instances?**
A: Yes, use Docker Swarm or Kubernetes with load balancer

**Q: How long are data files retained?**
A: Until volume is deleted. Implement retention policies separately.

**Q: Does it support TLS?**
A: Use a reverse proxy (nginx, traefik) in front for HTTPS

**Q: Can I scale this horizontally?**
A: Yes, but ensure shared storage for `/data/` volume

---

## Version History

- **v1.0.0** - Initial release
  - Multi-stage Docker build
  - RSA encryption for seed decryption
  - TOTP-based 2FA
  - Cron job support
  - Data persistence

---

**Last Updated:** February 2026
