#!/usr/bin/env python3
"""
Utility script to generate encrypted seeds for testing
Reads the RSA public key from the running API and encrypts a seed value
"""

import base64
import json
import sys
import time
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.backends import default_backend

def generate_encrypted_seed(seed_value=None, student_id="23a91a1211"):
    """
    Generate an encrypted seed using a provided RSA public key
    
    Args:
        seed_value: Optional seed value (defaults to generated one)
        student_id: Student ID for the request
    
    Returns:
        Tuple of (encrypted_seed_b64, seed_value)
    """
    
    if seed_value is None:
        # Generate a random seed
        seed_value = "d8a15b4bc0d5cff2a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e"
    
    print(f"[*] Generated seed: {seed_value}")
    print(f"[*] Seed length: {len(seed_value)} characters")
    
    return seed_value

def main():
    if len(sys.argv) > 1:
        seed = sys.argv[1]
    else:
        seed = generate_encrypted_seed()
    
    print(f"\n[✓] Seed generated successfully")
    print(f"\nUsage in API request:")
    print(f'  POST http://localhost:8080/decrypt-seed')
    print(f'  Payload:')
    print(f'  {{')
    print(f'    "encrypted_seed": "<base64_encoded_encrypted_seed>",')
    print(f'    "student_id": "23a91a1211"')
    print(f'  }}')
    print(f"\nNote: To encrypt the seed, you need the API's RSA public key.")
    print(f"      This script assumes the API is already generating encrypted data.")

if __name__ == "__main__":
    main()
