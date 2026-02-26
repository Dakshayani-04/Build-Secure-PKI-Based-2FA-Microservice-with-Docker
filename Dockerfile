# Multi-stage Dockerfile for PKI-Based 2FA Microservice
FROM python:3.11-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY app/requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt


# Final stage
FROM python:3.11-slim

WORKDIR /app

# Install runtime dependencies and cron
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    cron \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 1000 appuser

# Copy Python dependencies from builder
COPY --from=builder /root/.local /home/appuser/.local

# Set environment variables
ENV PATH=/home/appuser/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Copy application code
COPY app/ /app/

# Copy entrypoint script
COPY app/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

# Create data directory with proper permissions
RUN mkdir -p /data && \
    chown -R appuser:appuser /app /data && \
    chmod 755 /data

# Setup cron job
COPY cron/cron-job.sh /usr/local/bin/cron-job.sh
RUN chmod +x /usr/local/bin/cron-job.sh
# Create crontab for appuser
RUN echo '*/5 * * * * /usr/local/bin/cron-job.sh >> /data/cron.log 2>&1' > /tmp/crontab.txt && \
    crontab /tmp/crontab.txt && \
    rm /tmp/crontab.txt

# Switch to non-root user
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# Expose port
EXPOSE 8080

# Command to run
ENTRYPOINT ["/app/entrypoint.sh"]
