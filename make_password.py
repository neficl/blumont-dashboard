"""
Run this to generate a hashed password for credentials.yaml
Usage: python3 make_password.py
"""
import hashlib

password = input("Enter new password: ")
hashed = hashlib.sha256(password.encode("utf-8")).hexdigest()
print(f"\nPaste this into credentials.yaml:\n  password: \"{hashed}\"")
