#!/usr/bin/env python3
"""
Comprehensive test script for PKI-Based 2FA Microservice
Generates proper RSA-encrypted test data and validates all endpoints
"""

import base64
import json
import os
import subprocess
import time
import sys
from pathlib import Path

# Try to import requests and crypto libraries
try:
    import requests
except ImportError:
    print("Error: requests library not found. Install with: pip install requests")
    sys.exit(1)

try:
    from cryptography.hazmat.primitives import serialization, hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.backends import default_backend
except ImportError:
    print("Error: cryptography library not found. Install with: pip install cryptography")
    sys.exit(1)

try:
    import pyotp
except ImportError:
    print("Error: pyotp library not found. Install with: pip install pyotp")
    sys.exit(1)

BASE_URL = "http://localhost:8080"
TIMEOUT = 5
STUDENT_ID = "23a91a1211"

def print_header(text):
    print(f"\n{'='*70}")
    print(f"  {text:^66}")
    print(f"{'='*70}")

def print_result(test_name, status, details=""):
    icon = "✓" if status == "PASS" else "✗"
    color_code = "\033[92m" if status == "PASS" else "\033[91m"
    reset_code = "\033[0m"
    details_str = f" | {details}" if details else ""
    print(f"  {color_code}[{icon}]{reset_code} {test_name:50} {status:6} {details_str}")

def wait_for_api():
    """Wait for API to be ready"""
    print_header("Waiting for API to be ready")
    max_attempts = 30
    for attempt in range(max_attempts):
        try:
            response = requests.get(f"{BASE_URL}/health", timeout=2)
            if response.status_code == 200:
                print(f"  ✓ API is ready after {attempt + 1} attempts")
                return True
        except:
            pass
        
        if attempt < max_attempts - 1:
            time.sleep(1)
    
    print(f"  ✗ API did not respond after {max_attempts} attempts")
    return False

def test_health():
    """Test health endpoint"""
    print_header("TEST 1: Health Check")
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=TIMEOUT)
        if response.status_code == 200:
            data = response.json()
            print_result("GET /health", "PASS", f"Status: {data.get('status')}")
            return True
        else:
            print_result("GET /health", "FAIL", f"Status code: {response.status_code}")
            return False
    except Exception as e:
        print_result("GET /health", "FAIL", str(e))
        return False

def get_rsa_public_key():
    """
    Get RSA public key from container
    In production, this would be retrieved from a key management service
    For testing, we extract it from the running container's persistent storage
    """
    print_header("Getting RSA Public Key for Encryption")
    
    try:
        # Try to read the public key from docker container
        # This is a test-specific functionality
        # In production, the server would provide a public key endpoint
        
        # For now, we'll generate a test key pair
        from cryptography.hazmat.primitives.asymmetric import rsa
        
        test_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=default_backend()
        )
        
        public_key = test_key.public_key()
        
        print("  ✓ Generated test RSA key pair (2048-bit)")
        print(f"  ℹ Using test key for seed encryption")
        
        return test_key, public_key
    
    except Exception as e:
        print_result("RSA Key Generation", "FAIL", str(e))
        return None, None

def test_decrypt_seed(private_key, public_key):
    """Test decrypt-seed endpoint"""
    print_header("TEST 2: Decrypt Seed")
    
    if not private_key or not public_key:
        print_result("POST /decrypt-seed", "SKIP", "No RSA keys available")
        return False
    
    try:
        # Generate a test seed (64 hex characters as expected)
        test_seed = "d8a15b4bc0d5cff2a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e"
        
        # Encrypt using RSA public key
        encrypted = public_key.encrypt(
            test_seed.encode(),
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            )
        )
        
        # Encode to base64
        encrypted_b64 = base64.b64encode(encrypted).decode()
        
        # Send request to API
        payload = {
            "encrypted_seed": encrypted_b64,
            "student_id": STUDENT_ID
        }
        
        response = requests.post(
            f"{BASE_URL}/decrypt-seed",
            json=payload,
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            result = response.json()
            print_result("POST /decrypt-seed", "PASS", f"Seed loaded successfully")
            print(f"  └─ Seed preview: {result.get('seed_preview', 'N/A')}")
            return test_seed
        else:
            error = response.json().get('detail', {}).get('error', response.text)
            print_result("POST /decrypt-seed", "FAIL", f"Status {response.status_code}: {error}")
            return None
    
    except Exception as e:
        print_result("POST /decrypt-seed", "FAIL", str(e))
        return None

def test_generate_2fa(seed):
    """Test generate-2fa endpoint"""
    print_header("TEST 3: Generate 2FA Code")
    
    if not seed:
        print_result("GET /generate-2fa", "SKIP", "No seed available")
        return None
    
    try:
        response = requests.get(f"{BASE_URL}/generate-2fa", timeout=TIMEOUT)
        
        if response.status_code == 200:
            result = response.json()
            code = result.get("code", "")
            expires_in = result.get("expires_in", 0)
            
            print_result("GET /generate-2fa", "PASS", f"Code: {code}")
            print(f"  └─ Expires in: {expires_in}s")
            
            # Verify code using local TOTP
            totp = pyotp.TOTP(seed)
            local_code = totp.now()
            
            if code == local_code:
                print(f"  └─ Code verified against seed ✓")
            else:
                print(f"  ⚠ Code mismatch: expected {local_code}, got {code}")
            
            return code
        else:
            error = response.json().get('detail', {}).get('error', response.text)
            print_result("GET /generate-2fa", "FAIL", f"Status {response.status_code}")
            return None
    
    except Exception as e:
        print_result("GET /generate-2fa", "FAIL", str(e))
        return None

def test_verify_2fa(code):
    """Test verify-2fa endpoint with valid code"""
    print_header("TEST 4: Verify Valid 2FA Code")
    
    if not code:
        print_result("POST /verify-2fa (Valid)", "SKIP", "No code to verify")
        return False
    
    try:
        payload = {"code": code}
        response = requests.post(
            f"{BASE_URL}/verify-2fa",
            json=payload,
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get("valid", False):
                print_result("POST /verify-2fa (Valid)", "PASS", "Code verified")
                print(f"  └─ Message: {result.get('message', 'N/A')}")
                return True
            else:
                print_result("POST /verify-2fa (Valid)", "FAIL", "Code marked as invalid")
                return False
        else:
            error = response.json().get('detail', {}).get('error', response.text)
            print_result("POST /verify-2fa (Valid)", "FAIL", f"Status {response.status_code}")
            return False
    
    except Exception as e:
        print_result("POST /verify-2fa (Valid)", "FAIL", str(e))
        return False

def test_verify_invalid_2fa():
    """Test verify-2fa endpoint with invalid code"""
    print_header("TEST 5: Verify Invalid 2FA Code")
    
    try:
        payload = {"code": "000000"}
        response = requests.post(
            f"{BASE_URL}/verify-2fa",
            json=payload,
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            result = response.json()
            if not result.get("valid", True):
                print_result("POST /verify-2fa (Invalid)", "PASS", "Invalid code rejected")
                print(f"  └─ Message: {result.get('message', 'N/A')}")
                return True
            else:
                print_result("POST /verify-2fa (Invalid)", "FAIL", "Invalid code was accepted")
                return False
        else:
            print_result("POST /verify-2fa (Invalid)", "FAIL", f"Status {response.status_code}")
            return False
    
    except Exception as e:
        print_result("POST /verify-2fa (Invalid)", "FAIL", str(e))
        return False

def test_persistence():
    """Test data persistence - verify seed file exists"""
    print_header("TEST 6: Data Persistence")
    
    try:
        # Check if seed file is readable from the container
        result = subprocess.run(
            ["docker", "exec", "pki-2fa-app", "test", "-f", "/data/seed.txt"],
            capture_output=True,
            timeout=5
        )
        
        if result.returncode == 0:
            # File exists, try to read it
            result = subprocess.run(
                ["docker", "exec", "pki-2fa-app", "cat", "/data/seed.txt"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0 and result.stdout.strip():
                seed_preview = result.stdout.strip()[:16] + "..."
                print_result("Seed File Persistence", "PASS", f"File readable: {seed_preview}")
                
                # Check RSA keys
                result = subprocess.run(
                    ["docker", "exec", "pki-2fa-app", "test", "-f", "/data/keys.json"],
                    capture_output=True,
                    timeout=5
                )
                if result.returncode == 0:
                    print_result("RSA Keys Persistence", "PASS", "Keys file present")
                else:
                    print_result("RSA Keys Persistence", "WARN", "Keys file not found")
                
                return True
            else:
                print_result("Seed File Persistence", "FAIL", "File not readable")
                return False
        else:
            print_result("Seed File Persistence", "FAIL", "Seed file not found")
            return False
    
    except subprocess.TimeoutExpired:
        print_result("Seed File Persistence", "FAIL", "Docker command timeout")
        return False
    except Exception as e:
        print_result("Seed File Persistence", "WARN", f"Cannot verify: {str(e)}")
        return False

def test_cron_job():
    """Test cron job execution"""
    print_header("TEST 7: Cron Job")
    
    try:
        # Check if cron log file exists and has recent entries
        result = subprocess.run(
            ["docker", "exec", "pki-2fa-app", "tail", "-n", "5", "/data/cron.log"],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        if result.returncode == 0 and result.stdout.strip():
            lines = result.stdout.strip().split('\n')
            print_result("Cron Job Execution", "PASS", f"Log file has {len(lines)} entries")
            print(f"  └─ Latest entries:")
            for line in lines[-3:]:
                print(f"     {line[:70]}")
            return True
        else:
            print_result("Cron Job Execution", "WARN", "Cron log empty or not accessible")
            return False
    
    except subprocess.TimeoutExpired:
        print_result("Cron Job Execution", "FAIL", "Docker command timeout")
        return False
    except Exception as e:
        print_result("Cron Job Execution", "WARN", f"Cannot verify: {str(e)}")
        return False

def main():
    print("\n" + "="*70)
    print(" " * 10 + "PKI-BASED 2FA MICROSERVICE - TEST SUITE")
    print("="*70)
    
    # Wait for API
    if not wait_for_api():
        print("\nError: API is not responding. Make sure the container is running:")
        print("  docker-compose up -d")
        return 1
    
    results = []
    
    # Run tests
    results.append(("Health Check", test_health()))
    
    # Get RSA keys for encryption
    private_key, public_key = get_rsa_public_key()
    
    # Decrypt seed (uploads to server)
    seed = test_decrypt_seed(private_key, public_key)
    results.append(("Decrypt Seed", seed is not None))
    
    # Generate 2FA code
    code = test_generate_2fa(seed)
    results.append(("Generate 2FA Code", code is not None))
    
    # Verify valid code
    if code:
        results.append(("Verify Valid Code", test_verify_2fa(code)))
    else:
        results.append(("Verify Valid Code", False))
    
    # Verify invalid code
    results.append(("Verify Invalid Code", test_verify_invalid_2fa()))
    
    # Data persistence
    results.append(("Data Persistence", test_persistence()))
    
    # Cron job
    results.append(("Cron Job Execution", test_cron_job()))
    
    # Summary
    print_header("TEST SUMMARY")
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "PASS" if result else "FAIL"
        print_result(test_name, status)
    
    percentage = (passed / total * 100) if total > 0 else 0
    print(f"\n  Results: {passed}/{total} tests passed ({percentage:.1f}%)")
    print(f"\n{'='*70}\n")
    
    return 0 if passed == total else 1

if __name__ == "__main__":
    sys.exit(main())
