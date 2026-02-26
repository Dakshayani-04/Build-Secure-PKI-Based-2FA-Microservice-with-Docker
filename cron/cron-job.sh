#!/bin/bash

# Cron job script for PKI-Based 2FA Microservice
# This runs every 5 minutes to perform maintenance tasks

TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
LOG_FILE="/data/cron.log"

# Ensure log file exists and is writable
touch "$LOG_FILE" 2>/dev/null || true

# Health check - verify API is responding
echo "[$TIMESTAMP] Starting cron job" >> "$LOG_FILE"

if curl -s -f http://localhost:8080/health > /dev/null 2>&1; then
    echo "[$TIMESTAMP] API health check: PASSED" >> "$LOG_FILE"
else
    echo "[$TIMESTAMP] API health check: FAILED" >> "$LOG_FILE"
fi

# Check if seed file exists and is readable
if [ -f /data/seed.txt ] && [ -r /data/seed.txt ]; then
    SEED_SIZE=$(stat -f%z /data/seed.txt 2>/dev/null || stat -c%s /data/seed.txt 2>/dev/null || echo "unknown")
    echo "[$TIMESTAMP] Seed file present (size: $SEED_SIZE bytes)" >> "$LOG_FILE"
else
    echo "[$TIMESTAMP] Seed file not found or not readable" >> "$LOG_FILE"
fi

# Verify authentication state
if [ -f /data/auth_state.json ] && [ -r /data/auth_state.json ]; then
    echo "[$TIMESTAMP] Authentication state file found" >> "$LOG_FILE"
else
    echo "[$TIMESTAMP] Authentication state file not found" >> "$LOG_FILE"
fi

# Verify RSA keys are in place
if [ -f /data/keys.json ] && [ -r /data/keys.json ]; then
    echo "[$TIMESTAMP] RSA keys file found" >> "$LOG_FILE"
else
    echo "[$TIMESTAMP] RSA keys file not found" >> "$LOG_FILE"
fi

echo "[$TIMESTAMP] Cron job completed" >> "$LOG_FILE"
