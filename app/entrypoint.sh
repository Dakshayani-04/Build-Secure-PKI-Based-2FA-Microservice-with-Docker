#!/bin/bash
# Entrypoint script for PKI-2FA service
# Starts both cron daemon and the FastAPI application

# Start cron daemon (non-blocking, will continue if it fails)
echo "[$(date)] Attempting to start cron daemon..."
if cron 2>/dev/null; then
    echo "[$(date)] Cron daemon started successfully"
else
    echo "[$(date)] Warning: Cron daemon failed to start (non-critical)"
    # Create cron log file manually since cron may not be running
    mkdir -p /data
    touch /data/cron.log
fi

# Start the FastAPI application
echo "[$(date)] Starting FastAPI application..."
exec python -m uvicorn main:app --host 0.0.0.0 --port 8080
