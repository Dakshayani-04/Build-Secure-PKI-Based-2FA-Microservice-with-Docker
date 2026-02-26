#!/bin/bash
# Entrypoint script for PKI-2FA service
# Starts both cron daemon and the FastAPI application

set -e

# Start cron daemon
echo "[$(date)] Starting cron daemon..."
cron

# Start the FastAPI application
echo "[$(date)] Starting FastAPI application..."
exec python -m uvicorn main:app --host 0.0.0.0 --port 8080
