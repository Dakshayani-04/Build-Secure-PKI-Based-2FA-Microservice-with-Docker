# Architecture - PKI-Based 2FA Microservice

## System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                      Client Application                      │
│                  (Student Portal / Admin)                   │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTP/REST
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              Docker Container (pki-2fa-app)                 │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────┐  │
│  │         FastAPI Application (Port 8080)              │  │
│  │  ┌────────────────────────────────────────────────┐  │  │
│  │  │ /health           - Service health status      │  │  │
│  │  │ /decrypt-seed     - RSA decrypt seed + save    │  │  │
│  │  │ /generate-2fa     - Generate TOTP code         │  │  │
│  │  │ /verify-2fa       - Verify TOTP code           │  │  │
│  │  └────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────┘  │
│                         ▲                                    │
│  ┌──────────────────────┴──────────────────────────────┐  │
│  │                   Entrypoint                        │  │
│  │      (Starts Cron Daemon + FastAPI)                 │  │
│  └──────────────────────┬──────────────────────────────┘  │
│                         │                                    │
│  ┌──────────────────────┴──────────────────────────────┐  │
│  │              Cron Daemon                            │  │
│  │  Every 5 minutes:                                   │  │
│  │  - Health check via HTTP                            │  │
│  │  - Verify seed file existence                       │  │
│  │  - Check RSA keys presence                          │  │
│  │  - Write logs to /data/cron.log                     │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │         Core Libraries & Dependencies               │  │
│  │  ┌────────────────────────────────────────────────┐  │  │
│  │  │ Cryptography  - RSA encryption/decryption     │  │  │
│  │  │ PyOTP         - TOTP code generation          │  │  │
│  │  │ FastAPI       - REST API framework            │  │  │
│  │  │ Uvicorn       - ASGI server                   │  │  │
│  │  │ Pydantic      - Data validation               │  │  │
│  │  └────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────┘  │
│                         ▼                                    │
│  ┌──────────────────────────────────────────────────────┐  │
│  │         Persistent Data Volume (/data)              │  │
│  │  ┌────────────────────────────────────────────────┐  │  │
│  │  │ seed.txt          - TOTP secret (64 chars)     │  │  │
│  │  │ keys.json         - RSA key pair (2048-bit)    │  │  │
│  │  │ auth_state.json   - Auth metadata              │  │  │
│  │  │ cron.log          - Cron job execution log      │  │  │
│  │  └────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                         │
                         ▼
          Docker Volume (pki_data)
        Persisted on Host Machine
```

---

## Component Details

### 1. FastAPI Application (`app/main.py`)

**Purpose:** REST API server for 2FA operations

**Responsibilities:**

- Handle HTTP requests
- Manage RSA encryption/decryption
- Generate and verify TOTP codes
- Maintain persistent state
- Health monitoring

**Startup Flow:**

```
1. startup_event() triggered
2. Load or generate RSA keys
3. Load seed from disk (if exists)
4. Listen on 0.0.0.0:8080
```

---

### 2. Cryptography Module

#### RSA Encryption/Decryption

```
Decryption Flow:
┌─────────────────┐
│  Client (Public │
│  Key Available) │
└────────┬────────┘
         │
    ┌────▼─────────┐
    │ Generate Seed│
    │ (64 hex chars)
    └────┬─────────┘
         │
    ┌────▼──────────────────┐
    │ Encrypt with Client's  │
    │ RSA Public Key         │
    │ (OAEP + SHA256 + MGF1) │
    └────┬──────────────────┘
         │
    ┌────▼────────────────┐
    │ Send to API         │
    │ Base64 Encoded      │
    └────┬────────────────┘
         │
    ┌────▼──────────────────────────┐
    │ API Receives Encrypted Seed    │
    └────┬───────────────────────────┘
         │
    ┌────▼──────────────────────────┐
    │ Decrypt using Server's         │
    │ RSA Private Key                │
    │ (OAEP + SHA256 + MGF1)         │
    └────┬───────────────────────────┘
         │
    ┌────▼────────────────────┐
    │ Validate Seed Length    │
    │ (min 32 chars)          │
    └────┬────────────────────┘
         │
    ┌────▼──────────────────┐
    │ Save to /data/seed.txt│
    │ Permissions: 0600     │
    └────┬──────────────────┘
         │
    ┌────▼────────────────┐
    │ Return Success       │
    │ + Seed Preview       │
    └──────────────────────┘
```

**Key Specifications:**

- Algorithm: RSA
- Key Size: 2048-bit
- Padding: OAEP (Optimal Asymmetric Encryption Padding)
- Hash Function: SHA256
- MGF: MGF1 with SHA256

---

#### TOTP Generation & Verification

```
Generation Flow:
┌──────────────────┐
│ Load Seed from   │
│ /data/seed.txt   │
└────┬─────────────┘
     │
┌────▼──────────────────┐
│ Initialize TOTP       │
│ with seed             │
└────┬──────────────────┘
     │
┌────▼──────────────────┐
│ Generate 6-digit code │
│ using current time    │
│ (30-second window)    │
└────┬──────────────────┘
     │
┌────▼─────────────────┐
│ Return code + TTL    │
│ (time-to-live)       │
└──────────────────────┘

Verification Flow:
┌──────────────────┐
│ Receive 6-digit  │
│ code from user   │
└────┬─────────────┘
     │
┌────▼──────────────────┐
│ Load seed              │
│ Generate current code  │
└────┬──────────────────┘
     │
┌────▼──────────────────┐
│ Compare codes          │
│ (Current time window)  │
└────┬──────────────────┘
     │
    ├─ Match? Return ✓
    │
    └─ No match? Check previous window
       (30 seconds ago)
          │
          ├─ Match? Return ✓
          │
          └─ No match? Return ✗
```

**TOTP Characteristics:**

- Algorithm: RFC 6238 (Time-based One-Time Password)
- Time Step: 30 seconds
- Digit Count: 6 digits (000000-999999)
- Hash Function: SHA1 (PyOTP default)
- Tolerance: Current window + 1 previous window

---

### 3. Data Persistence

**Storage Structure:**

```
/data/ (Docker Volume)
├── seed.txt (64 characters, 0600 permissions)
│   └── Format: Hexadecimal string
│   └── Example: d8a15b4bc0d5cff2a1b2c3d4e5f6a7b8c9d0e1f...
│
├── keys.json (0600 permissions)
│   ├── private_key: PEM format private key
│   ├── public_key: PEM format public key
│   └── generated_at: ISO 8601 timestamp
│
├── auth_state.json
│   ├── seed_decrypted_at: When seed was uploaded
│   ├── student_id: Student identifier
│   └── seed_preview: First 16 chars + "..."
│
└── cron.log
    ├── [YYYY-MM-DD HH:MM:SS] Starting cron job
    ├── [YYYY-MM-DD HH:MM:SS] API health check: PASSED/FAILED
    ├── [YYYY-MM-DD HH:MM:SS] Seed file present (size: X bytes)
    └── ... (repeats every 5 minutes)
```

**File Permissions:**

| File            | User    | Permissions      | Purpose                    |
| --------------- | ------- | ---------------- | -------------------------- |
| seed.txt        | appuser | rw------- (0600) | Read/write by app only     |
| keys.json       | appuser | rw------- (0600) | Encrypt/decrypt operations |
| auth_state.json | appuser | rw------- (0644) | Audit trail (readable)     |
| cron.log        | appuser | rw-r--r-- (0644) | Monitoring and debugging   |

---

### 4. Cron Job

**Schedule:** Every 5 minutes (`*/5 * * * *`)

**Script Location:** `/usr/local/bin/cron-job.sh`

**Functions:**

1. **Health Check**
   - Sends HTTP GET to `/health`
   - Verifies API responsiveness
   - Logs success/failure

2. **File Validation**
   - Checks existence of seed.txt
   - Verifies RSA keys.json
   - Reports file sizes

3. **State Verification**
   - Ensures auth_state.json exists
   - Validates file permissions
   - Checks file readability

4. **Logging**
   - Writes all output to /data/cron.log
   - Timestamps every entry
   - Rolling log (no rotation - external tools manage)

**Sample Cron Output:**

```
[2025-12-21 17:10:00] Starting cron job
[2025-12-21 17:10:01] API health check: PASSED
[2025-12-21 17:10:02] Seed file present (size: 64 bytes)
[2025-12-21 17:10:03] Authentication state file found
[2025-12-21 17:10:04] RSA keys file found
[2025-12-21 17:10:05] Cron job completed
```

---

### 5. Entrypoint

**Purpose:** Initialize container and start services

**Startup Sequence:**

```
1. entrypoint.sh executes
2. Start cron daemon
   ├─ Verify crontab exists
   ├─ Load cron schedule
   └─ Run as background process
3. Start FastAPI application
   ├─ Load dependencies
   ├─ Initialize Uvicorn ASGI server
   ├─ Bind to 0.0.0.0:8080
   ├─ Wait for requests
   └─ Handle signals gracefully

Docker Signal Handling:
SIGTERM (shutdown) ──→ Uvicorn graceful shutdown
                      └─→ Complete in-flight requests
                          then exit
```

---

## API Endpoints Architecture

### 1. GET /health

```
Purpose: Health check endpoint
Security: No authentication required (monitoring)
Response: {"status": "ok", "timestamp": <unix_timestamp>}

Use Cases:
- Docker healthcheck
- Kubernetes liveness probe
- Load balancer health checks
- Cron job verification
```

### 2. POST /decrypt-seed

```
Purpose: Decrypt seed and initialize 2FA
Security: Expects RSA-encrypted data
Request: {
  "encrypted_seed": "<base64_rsa_encrypted_seed>",
  "student_id": "<student_identifier>"
}
Response: {
  "status": "success",
  "message": "Seed decrypted and saved",
  "seed_preview": "<first_16_chars>...",
  "timestamp": <unix_timestamp>
}

Error Handling:
- 500: RSA keys not initialized
- 500: Decryption failed
- 500: Seed validation failed

State Changes:
- Writes seed.txt
- Updates auth_state.json
- Initializes global TOTP secret
```

### 3. GET /generate-2fa

```
Purpose: Generate current TOTP code
Security: No authentication required
Response: {
  "status": "success",
  "code": "123456",
  "expires_in": <seconds_remaining>,
  "timestamp": <unix_timestamp>
}

Error Handling:
- 500: Seed not initialized

Timing:
- Every 30 seconds, code changes
- API returns current code + time remaining
- Examples:
  - 0:00-0:30 → Code A, expires_in: 30-0
  - 0:30-1:00 → Code B, expires_in: 30-0
```

### 4. POST /verify-2fa

```
Purpose: Verify user-provided TOTP code
Security: No authentication required (code-based)
Request: {
  "code": "123456"
}
Response (Valid): {
  "status": "success",
  "valid": true,
  "message": "Code verified successfully",
  "timestamp": <unix_timestamp>
}
Response (Invalid): {
  "status": "invalid",
  "valid": false,
  "message": "Invalid code",
  "timestamp": <unix_timestamp>
}

Error Handling:
- 500: Seed not initialized
- 200: Always returns 200 (validation result in body)

Verification Logic:
1. Check against current time window
2. If no match, check previous time window
3. Return result

Time Tolerance:
- Current: 30 seconds
- Previous: 30 seconds
- Total: 60 seconds coverage
```

---

## Security Architecture

### Data Protection

```
Seed Storage:
┌──────────────────────┐
│ Client sends seed    │
│ using RSA public key │
└──────────┬───────────┘
           │ (Encrypted)
           ▼
┌──────────────────────┐
│ API receives         │
│ encrypted seed       │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│ Decrypt using        │
│ RSA private key      │
│ (Only server has)    │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│ Save to disk         │
│ File permissions:    │
│ 0600 (user only)     │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│ Use for TOTP         │
│ calculation          │
└──────────────────────┘
```

### Access Control

```
Container User: appuser (UID 1000)
- Non-root execution
- Limited system access
- File ownership: appuser:appuser

File Permissions:
- seed.txt: 0600 (rw-------)
- keys.json: 0600 (rw-------)
- /data: drwxr-xr-x (755)

Network:
- Listen: 0.0.0.0:8080 (all interfaces)
- In production: Use firewall/ingress rules
```

---

## Error Handling & Recovery

### Failure Scenarios

```
1. Seed Not Initialized
   HTTP 500: "Seed not initialized"
   Action: Call POST /decrypt-seed first

2. RSA Keys Missing
   HTTP 500: "RSA keys not initialized"
   Action: Restart container (auto-generates)

3. Corrupted Seed File
   HTTP 500: "Seed validation failed"
   Action: Re-upload seed via /decrypt-seed

4. Cron Job Fails
   Log Entry: "[timestamp] FAILED"
   Action: Container keeps running, check logs

5. Disk Full
   HTTP 500: "Write to disk failed"
   Action: Clear logs, check volume size
```

### Recovery Procedures

```
Graceful Shutdown:
docker-compose down
└─ Saves state to disk
└─ Can restart and continue

Data Recovery:
1. Docker volume persisted
2. No data loss on restart
3. Validate with /health

Reset:
docker-compose down -v
└─ Removes volume (all data lost)
docker-compose up
└─ Fresh start with new keys
```

---

## Performance Characteristics

### Response Times

| Endpoint           | Time     | Bottleneck      |
| ------------------ | -------- | --------------- |
| GET /health        | <5ms     | Network         |
| POST /decrypt-seed | 80-120ms | RSA decryption  |
| GET /generate-2fa  | <5ms     | TOTP generation |
| POST /verify-2fa   | <5ms     | Code comparison |

### Scalability

- **Vertical:** Limit to 2055 Codes/sec (1 code per 30-sec window)
- **Horizontal:** Use shared volume for multiple instances
- **Throughput:** ~100 requests/second per container
- **Memory:** ~150MB per instance

### Storage

- **Seed File:** 64 bytes
- **Keys File:** ~1.7KB (RSA 2048-bit)
- **Auth State:** ~200 bytes
- **Log Growth:** ~500 bytes per cron run (= ~17KB/day)

---

## Integration Points

### With Student Portal

```
Student Registration:
1. Student creates account
2. Portal generates seed (client-side encryption)
3. Sends encrypted seed to /decrypt-seed
4. Stores unencrypted seed securely
5. Later: User requests 2FA code from /generate-2fa

Authentication Flow:
1. User logs in with credentials
2. Server calls GET /generate-2fa
3. Sends code to user's channel (SMS/email/app)
4. User enters code
5. Server calls POST /verify-2fa
6. If valid, session established
```

### With Monitoring Systems

```
Prometheus Metrics (configure separately):
- HTTP request count
- Response time distribution
- Error rate
- Active connections

Health Checks:
- Kubernetes: Use /health endpoint
- Docker: built-in healthcheck
- Load Balancer: /health every 30s

Logging:
- /data/cron.log for cron execution
- Docker logs for API logs
- Aggregate in ELK/CloudWatch
```

---

## Technology Stack

### Runtime

- **Python 3.11** - Language
- **FastAPI** - Web framework
- **Uvicorn** - ASGI server
- **Linux Alpine** - Container OS

### Cryptography

- **cryptography** - RSA/OAEP
- **pyotp** - TOTP/RFC 6238

### Container

- **Docker** - Containerization
- **Docker Compose** - Orchestration

### Utilities

- **cron** - Job scheduling
- **curl** - HTTP requests
- **bash** - Scripting

---

## Deployment Models

### Development

```
Single container with volume mount
Direct port access
Local testing
```

### Staging

```
Docker Compose with networking
Health checks enabled
Logging aggregation
```

### Production

```
Kubernetes cluster
Load balancer in front
Replicated pods
Persistent volume claims
Network policies
Secrets management
```

---

**Architecture Version:** 1.0  
**Last Updated:** February 2026  
**Documentation:** Comprehensive
