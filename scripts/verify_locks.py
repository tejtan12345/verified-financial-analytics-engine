"""Verify immutable evaluation code and manifest hashes without model weights."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for lock_name in ('holdout-lock.json', 'v3-lock.json', 'finqa-lock.json'):
    lock = json.loads((root / lock_name).read_text(encoding='utf-8'))
    for name, expected in lock.items():
        actual = hashlib.sha256((root / name).read_bytes()).hexdigest()
        if actual != expected:
            raise SystemExit(f'{lock_name}: changed file {name}')
    print(f'{lock_name}: verified {len(lock)} SHA-256 hashes')
