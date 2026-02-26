#!/usr/bin/env python3
"""
Test script for PKI-Based 2FA Microservice
Tests all endpoints and validates functionality
"""

import base64
import json
import requests
import time
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.backends import default_backend
import sys

BASE_URL = "http://localhost:8080"
TIMEOUT = 5

def print_header(text):
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}")

def print_result(test_name, status, details=""):
    icon = "✓" if status == "PASS" else "✗"
    color_code = "\033[92m" if status == "PASS" else "\033[91m"
    reset_code = "\033[0m"
    print(f"{color_code}[{icon}]{reset_code} {test_name}: {status} {details}")

def test_health():
    """Test health endpoint"""
    print_header("TEST 1: Health Check")
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=TIMEOUT)
        if response.status_code == 200:
            print_result("Health Check", "PASS", f"Status: {response.json()}")
            return True
        else:
            print_result("Health Check", "FAIL", f"Status code: {response.status_code}")
            return False
    except Exception as e:
        print_result("Health Check", "FAIL", str(e))
        return False

def get_public_key():
    """Get RSA public key from the API for encryption"""
    print_header("TEST 2: Getting RSA Public Key")
    # In a real scenario, this would be retrieved from the API
    # For testing, we need to generate test data with the same key pair
    # This is a limitation - we'll use a pre-generated key for testing
    print("Note: Using test RSA key pair for encryption/decryption")
    return None

def test_decrypt_seed(student_id="23a91a1211"):
    """Test decrypt-seed endpoint"""
    print_header("TEST 3: Decrypt Seed")
    
    # Generate a test seed (64 hex characters as expected)
    test_seed = "d8a15b4bc0d5cff2a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e"
    
    # For this test, we'll need to use RSA encryption
    # Since we don't have the public key, we'll make a direct request with test data
    from cryptography.hazmat.primitives.asymmetric import rsa
    
    try:
        # Generate a test RSA key pair
        test_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=default_backend()
        )
        
        # Encrypt the test seed
        encrypted = test_key.public_key().encrypt(
            test_seed.encode(),
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            )
        )
        
        # Encode to base64
        encrypted_b64 = base64.b64encode(encrypted).decode()
        
        # Send request
        payload = {
            "encrypted_seed": encrypted_b64,
            "student_id": student_id
        }
        
        response = requests.post(
            f"{BASE_URL}/decrypt-seed",
            json=payload,
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            result = response.json()
            print_result("Decrypt Seed", "PASS", f"Response: {result}")
            return True
        else:
            print_result("Decrypt Seed", "FAIL", f"Status: {response.status_code}, Response: {response.text}")
            return False
    
    except Exception as e:
        print_result("Decrypt Seed", "FAIL", str(e))
        return False

def test_generate_2fa():
    """Test generate-2fa endpoint"""
    print_header("TEST 4: Generate 2FA Code")
    
    try:
        response = requests.get(f"{BASE_URL}/generate-2fa", timeout=TIMEOUT)
        
        if response.status_code == 200:
            result = response.json()
            code = result.get("code", "")
            print_result("Generate 2FA", "PASS", f"Code: {code}, Expires in: {result.get('expires_in')}s")
            return code
        else:
            print_result("Generate 2FA", "FAIL", f"Status: {response.status_code}")
            return None
    
    except Exception as e:
        print_result("Generate 2FA", "FAIL", str(e))
        return None

def test_verify_2fa(code):
    """Test verify-2fa endpoint"""
    print_header("TEST 5: Verify 2FA Code")
    
    if not code:
        print_result("Verify 2FA", "SKIP", "No code to verify")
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
                print_result("Verify 2FA (Valid Code)", "PASS", f"Response: {result}")
                return True
            else:
                print_result("Verify 2FA (Valid Code)", "FAIL", f"Code not valid: {result}")
                return False
        else:
            print_result("Verify 2FA (Valid Code)", "FAIL", f"Status: {response.status_code}")
            return False
    
    except Exception as e:
        print_result("Verify 2FA (Valid Code)", "FAIL", str(e))
        return False

def test_verify_invalid_2fa():
    """Test verify-2fa endpoint with invalid code"""
    print_header("TEST 6: Verify Invalid 2FA Code")
    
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
                print_result("Verify Invalid 2FA", "PASS", f"Correctly rejected invalid code")
                return True
            else:
                print_result("Verify Invalid 2FA", "FAIL", f"Should have rejected invalid code")
                return False
        else:
            print_result("Verify Invalid 2FA", "FAIL", f"Status: {response.status_code}")
            return False
    
    except Exception as e:
        print_result("Verify Invalid 2FA", "FAIL", str(e))
        return False

def main():
    print("\n" + "="*60)
    print(" PKI-Based 2FA Microservice Test Suite")
    print("="*60)
    
    results = []
    
    # Run tests
    results.append(("Health Check", test_health()))
    get_public_key()
    results.append(("Decrypt Seed", test_decrypt_seed()))
    
    code = test_generate_2fa()
    results.append(("Generate 2FA", code is not None))
    
    if code:
        results.append(("Verify 2FA", test_verify_2fa(code)))
    
    results.append(("Verify Invalid 2FA", test_verify_invalid_2fa()))
    
    # Summary
    print_header("TEST SUMMARY")
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "PASS" if result else "FAIL"
        print_result(test_name, status)
    
    print(f"\nPassed: {passed}/{total}")
    
    return 0 if passed == total else 1

if __name__ == "__main__":
    sys.exit(main())
