"""
PKI-Based 2FA Microservice
Secure authentication using RSA encryption and TOTP-based 2FA
"""
import os
import json
import base64
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import pyotp
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.backends import default_backend

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Data paths
DATA_DIR = Path("/data")
DATA_DIR.mkdir(exist_ok=True)
SEED_FILE = DATA_DIR / "seed.txt"
KEYS_FILE = DATA_DIR / "keys.json"
AUTH_STATE_FILE = DATA_DIR / "auth_state.json"
CRON_LOG_FILE = DATA_DIR / "cron.log"

app = FastAPI(title="PKI-Based 2FA Microservice", version="1.0.0")

# Global state
current_totp_secret = None
rsa_private_key = None
rsa_public_key = None


class DecryptSeedRequest(BaseModel):
    """Request model for /decrypt-seed endpoint"""
    encrypted_seed: str
    student_id: str


class Verify2FARequest(BaseModel):
    """Request model for /verify-2fa endpoint"""
    code: str


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    timestamp: float


@app.on_event("startup")
async def startup_event():
    """Initialize application on startup"""
    global current_totp_secret, rsa_private_key, rsa_public_key
    
    logger.info("Starting PKI-Based 2FA Microservice")
    
    # Load or generate RSA keys
    load_or_generate_rsa_keys()
    
    # Try to load seed from file
    if SEED_FILE.exists():
        with open(SEED_FILE, 'r') as f:
            current_totp_secret = f.read().strip()
        logger.info("Loaded TOTP secret from file")
    else:
        logger.warning("Seed file not found on startup")


@app.get("/health")
async def health_check() -> HealthResponse:
    """Health check endpoint"""
    return HealthResponse(status="ok", timestamp=datetime.utcnow().timestamp())


@app.post("/decrypt-seed")
async def decrypt_seed(request: DecryptSeedRequest) -> Dict:
    """
    Decrypt seed using RSA private key and save to file
    
    Args:
        encrypted_seed: Base64 encoded encrypted seed
        student_id: Student ID for verification
    
    Returns:
        Status and decrypted seed preview
    """
    global current_totp_secret
    
    try:
        if rsa_private_key is None:
            raise HTTPException(status_code=500, detail={"error": "RSA keys not initialized"})
        
        # Decode base64
        encrypted_data = base64.b64decode(request.encrypted_seed)
        
        # Decrypt using RSA private key
        decrypted_seed = rsa_private_key.decrypt(
            encrypted_data,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            )
        )
        
        seed_value = decrypted_seed.decode('utf-8').strip()
        
        # Validate seed length (should be 64 hex characters)
        if len(seed_value) < 32:
            raise ValueError("Seed is too short")
        
        # Save to file with proper permissions
        SEED_FILE.write_text(seed_value)
        os.chmod(SEED_FILE, 0o600)
        
        # Update global state
        current_totp_secret = seed_value
        
        # Log to auth state
        auth_state = {
            "seed_decrypted_at": datetime.utcnow().isoformat(),
            "student_id": request.student_id,
            "seed_preview": seed_value[:16] + "..."
        }
        with open(AUTH_STATE_FILE, 'w') as f:
            json.dump(auth_state, f, indent=2)
        
        logger.info(f"Seed decrypted successfully for student {request.student_id}")
        
        return {
            "status": "success",
            "message": "Seed decrypted and saved",
            "seed_preview": seed_value[:16] + "...",
            "timestamp": datetime.utcnow().timestamp()
        }
    
    except Exception as e:
        logger.error(f"Decryption failed: {str(e)}")
        raise HTTPException(status_code=500, detail={"error": "Decryption failed"})


@app.get("/generate-2fa")
async def generate_2fa() -> Dict:
    """
    Generate a 2FA code using TOTP
    
    Returns:
        Current TOTP code and validity information
    """
    try:
        if current_totp_secret is None:
            raise HTTPException(status_code=500, detail={"error": "Seed not initialized"})
        
        # Generate TOTP
        totp = pyotp.TOTP(current_totp_secret)
        code = totp.now()
        
        # Get time validity info
        import time
        current_time = int(time.time())
        time_remaining = 30 - (current_time % 30)
        
        logger.info(f"Generated 2FA code: {code}")
        
        return {
            "status": "success",
            "code": code,
            "expires_in": time_remaining,
            "timestamp": datetime.utcnow().timestamp()
        }
    
    except Exception as e:
        logger.error(f"2FA generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail={"error": str(e)})


@app.post("/verify-2fa")
async def verify_2fa(request: Verify2FARequest) -> Dict:
    """
    Verify a 2FA code using TOTP
    
    Args:
        code: 6-digit TOTP code
    
    Returns:
        Verification status
    """
    try:
        if current_totp_secret is None:
            raise HTTPException(status_code=500, detail={"error": "Seed not initialized"})
        
        # Clean the code (remove any whitespace)
        code = request.code.strip()
        
        # Verify using TOTP with some tolerance (allow codes from past 30 seconds)
        totp = pyotp.TOTP(current_totp_secret)
        
        # Check current code
        is_valid = totp.verify(code)
        
        if not is_valid:
            # Check previous time window
            import time
            current_time = int(time.time())
            previous_code = totp.at(current_time - 30)
            is_valid = (code == previous_code)
        
        if not is_valid:
            logger.warning(f"Invalid 2FA code attempt: {code}")
            return {
                "status": "invalid",
                "valid": False,
                "message": "Invalid code",
                "timestamp": datetime.utcnow().timestamp()
            }
        
        logger.info(f"Valid 2FA code verified")
        
        return {
            "status": "success",
            "valid": True,
            "message": "Code verified successfully",
            "timestamp": datetime.utcnow().timestamp()
        }
    
    except Exception as e:
        logger.error(f"2FA verification failed: {str(e)}")
        raise HTTPException(status_code=500, detail={"error": str(e)})


def load_or_generate_rsa_keys():
    """Load or generate RSA key pair"""
    global rsa_private_key, rsa_public_key
    
    try:
        if KEYS_FILE.exists():
            with open(KEYS_FILE, 'r') as f:
                keys_data = json.load(f)
            
            # Load private key
            private_key_pem = keys_data['private_key'].encode()
            rsa_private_key = serialization.load_pem_private_key(
                private_key_pem,
                password=None,
                backend=default_backend()
            )
            
            # Load public key
            public_key_pem = keys_data['public_key'].encode()
            rsa_public_key = serialization.load_pem_public_key(
                public_key_pem,
                backend=default_backend()
            )
            
            logger.info("Loaded RSA keys from file")
        else:
            # Generate new key pair
            logger.info("Generating new RSA key pair")
            rsa_private_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048,
                backend=default_backend()
            )
            rsa_public_key = rsa_private_key.public_key()
            
            # Save keys
            private_pem = rsa_private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            ).decode()
            
            public_pem = rsa_public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            ).decode()
            
            keys_data = {
                'private_key': private_pem,
                'public_key': public_pem,
                'generated_at': datetime.utcnow().isoformat()
            }
            
            with open(KEYS_FILE, 'w') as f:
                json.dump(keys_data, f, indent=2)
            
            os.chmod(KEYS_FILE, 0o600)
            logger.info("Generated and saved new RSA keys")
    
    except Exception as e:
        logger.error(f"Failed to load/generate RSA keys: {str(e)}")
        raise


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
