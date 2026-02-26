# PKI-Based 2FA Microservice with Docker

A secure microservice implementing Public Key Infrastructure (PKI) for authentication and Time-based One-Time Password (TOTP) for 2FA verification.

## Architecture

### Components

- **FastAPI Backend**: Python-based REST API for managing 2FA
- **RSA Encryption**: 2048-bit RSA for seed decryption
- **TOTP Authentication**: Time-based one-time passwords for 2FA
- **Docker**: Multi-stage containerization for optimized images
- **Cron Job**: Periodic health checks and maintenance tasks
- **Persistent Storage**: Docker volumes for data persistence

## Features

✓ **Cryptography & PKI**

- RSA 2048-bit encryption/decryption
- Secure seed management
- Cryptographic key generation and storage

✓ **2FA Implementation**

- TOTP-based authentication
- 30-second code validity window
- Tolerance for time sync issues

✓ **Docker Implementation**

- Multi-stage Docker build
- Health checks
- Non-root user execution
- Volume-based persistence

✓ **API Endpoints**

- `/health` - Service health status
- `POST /decrypt-seed` - Decrypt and load seed using RSA
- `GET /generate-2fa` - Generate TOTP code
- `POST /verify-2fa` - Verify TOTP code

✓ **Cron Jobs**

- Periodic health monitoring
- File validation
- System status logging

✓ **Data Persistence**

- RSA key storage
- TOTP seed persistence
- Authentication state logs
- Cron execution logs

## Project Structure

```
.
├── app/
│   ├── main.py                 # FastAPI application
│   └── requirements.txt         # Python dependencies
├── cron/
│   └── cron-job.sh            # Cron job script
├── data/                        # Persistent data directory
├── Dockerfile                   # Multi-stage container definition
├── docker-compose.yml          # Service orchestration
├── test_api.py                 # API test suite
├── .gitignore                  # Git ignore rules
└── README.md                   # This file
```

## Requirements

- Docker & Docker Compose
- Or: Python 3.11+, pip
- Linux/Unix environment for cron support

## Quick Start

### Using Docker Compose (Recommended)

1. **Build and run the service:**

   ```bash
   docker-compose up --build
   ```

2. **Verify health:**

   ```bash
   curl http://localhost:8080/health
   ```

3. **Stop services:**
   ```bash
   docker-compose down
   ```

### Local Development

1. **Create virtual environment:**

   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies:**

   ```bash
   pip install -r app/requirements.txt
   ```

3. **Run application:**
   ```bash
   python app/main.py
   ```

## API Usage

### 1. Decrypt Seed

Decrypts a seed using RSA private key and loads it for TOTP generation.

**Endpoint:** `POST /decrypt-seed`

**Request:**

```json
{
  "encrypted_seed": "base64_encoded_rsa_encrypted_seed",
  "student_id": "23a91a1211"
}
```

**Response:**

```json
{
  "status": "success",
  "message": "Seed decrypted and saved",
  "seed_preview": "d8a15b4bc0d5...",
  "timestamp": 1766317273.123
}
```

**Error Handling:**

- Returns 500 if RSA keys not initialized
- Returns 500 if decryption fails
- Returns 500 if seed validation fails

### 2. Generate 2FA Code

Generates a current TOTP code using the loaded seed.

**Endpoint:** `GET /generate-2fa`

**Response:**

```json
{
  "status": "success",
  "code": "491776",
  "expires_in": 15,
  "timestamp": 1766317273.123
}
```

**Error Handling:**

- Returns 500 if seed not initialized
- Returns 500 for any generation errors

### 3. Verify 2FA Code

Verifies if a provided TOTP code is valid.

**Endpoint:** `POST /verify-2fa`

**Request:**

```json
{
  "code": "491776"
}
```

**Response (Valid):**

```json
{
  "status": "success",
  "valid": true,
  "message": "Code verified successfully",
  "timestamp": 1766317273.123
}
```

**Response (Invalid):**

```json
{
  "status": "invalid",
  "valid": false,
  "message": "Invalid code",
  "timestamp": 1766317273.123
}
```

### 4. Health Check

**Endpoint:** `GET /health`

**Response:**

```json
{
  "status": "ok",
  "timestamp": 1766317273.123
}
```

## Data Persistence

The service persists the following files in `/data/` (Docker volume):

- **seed.txt** - TOTP secret seed (created after decryption)
- **keys.json** - RSA public and private keys
- **auth_state.json** - Authentication metadata
- **cron.log** - Cron job execution log

### Volume Management

```bash
# View volumes
docker volume ls

# Inspect volume
docker volume inspect pki_data

# Remove volume
docker volume rm pki_data
```

## Cron Job

A cron job runs every 5 minutes (`*/5 * * * *`) to:

- Check API health
- Verify seed file existence
- Validate authentication state
- Log execution status

**Log file:** `/data/cron.log`

## Security Considerations

1. **RSA Encryption**
   - 2048-bit keys for strong encryption
   - OAEP padding with SHA256 for security

2. **Data Protection**
   - Seed file readable only by app user (600 permissions)
   - RSA keys stored securely with restricted permissions
   - Non-root container execution

3. **Time Synchronization**
   - TOTP allows 30-second validity window
   - Previous time window checked for tolerance
   - Logged for debugging

## Testing

Run the test suite:

```bash
# Ensure service is running
docker-compose up -d

# Run tests
python test_api.py

# Check logs
docker-compose logs -f app

# Check cron logs
docker exec pki-2fa-app cat /data/cron.log
```

## Troubleshooting

### API Returning 500 Errors

1. **Check seed file:**

   ```bash
   docker exec pki-2fa-app cat /data/seed.txt
   ```

2. **View logs:**

   ```bash
   docker-compose logs app
   ```

3. **Verify RSA keys:**
   ```bash
   docker exec pki-2fa-app test -f /data/keys.json && echo "Keys present" || echo "Keys missing"
   ```

### Cron Job Not Running

1. **Check cron status:**

   ```bash
   docker exec pki-2fa-app /bin/bash -c "ps aux | grep cron"
   ```

2. **View cron log:**
   ```bash
   docker exec pki-2fa-app cat /data/cron.log
   ```

## Environment Variables

No environment variables required. Configuration can be modified in:

- `app/main.py` - For API behavior
- `docker-compose.yml` - For container settings
- `cron/cron-job.sh` - For cron schedule

## Container Lifecycle

```bash
# Build image
docker-compose build

# Start services
docker-compose up

# View logs
docker-compose logs -f

# Execute command in container
docker-compose exec app python -c "import pyotp; print(pyotp.__version__)"

# Stop services
docker-compose down

# Remove volumes (careful - deletes data)
docker-compose down -v
```

## Performance Characteristics

- **Code Generation:** <10ms
- **Code Verification:** <5ms
- **Seed Decryption:** <100ms (RSA 2048-bit)
- **Memory Usage:** ~150MB per container
- **Disk Usage:** ~500MB for base image

## Dependencies

### Python Packages

- **fastapi** - Web framework
- **uvicorn** - ASGI server
- **pyotp** - TOTP implementation
- **cryptography** - RSA operations
- **pydantic** - Data validation

### System Packages

- **Python 3.11** - Runtime
- **OpenSSL** - Cryptography support
- **cron** - Job scheduling

## Contributing

When modifying the code:

1. Update `requirements.txt` if adding Python packages
2. Update `Dockerfile` if adding system packages
3. Test all endpoints
4. Check cron logs
5. Verify persistence across restarts

## License

This project is provided as-is for educational purposes.

## Support

For issues or questions, check:

1. Docker logs: `docker-compose logs`
2. Cron logs: `/data/cron.log`
3. Application logs: Check `/data/` directory

---

**Last Updated:** February 2026  
**Version:** 1.0.0
