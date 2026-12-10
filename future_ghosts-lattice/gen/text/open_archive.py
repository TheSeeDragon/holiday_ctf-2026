#!/usr/bin/env python3
"""Scrooge & Marley archive tool. Opens a year-end ledger archive.

Usage: python3 open_archive.py SECRET_KEY.json [archive dir]
The archive dir holds ledger-2035.wrap.json and ledger-2035.enc.
"""
import json, os, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import marley_kem

AAD = b"Scrooge & Marley ledger archive 2035"

if len(sys.argv) < 2:
    sys.exit(__doc__)
sk = json.load(open(sys.argv[1]))
d = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "archive")
key = marley_kem.unwrap_key(sk, json.load(open(os.path.join(d, "ledger-2035.wrap.json"))))
blob = open(os.path.join(d, "ledger-2035.enc"), "rb").read()
try:
    print(AESGCM(key).decrypt(blob[:12], blob[12:], AAD).decode())
except Exception:
    sys.exit("Wrong key: the archive did not open.")
