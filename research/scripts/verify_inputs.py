#!/usr/bin/env python3
"""Verify that bundled synthetic input snapshots match the published SHA-256 manifest."""
import hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
manifest = json.loads((ROOT / 'quality/manifest.json').read_text())
expected = manifest['data_sha256']
actual = {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (ROOT/'inputs').iterdir() if f.is_file()}
if expected != actual:
    print('ERROR: input checksum mismatch. Investigate before building.')
    for name in sorted(set(expected)|set(actual)):
        if expected.get(name)!=actual.get(name):print(name, 'expected=',expected.get(name),'actual=',actual.get(name))
    raise SystemExit(1)
print(f'OK: all {len(expected)} synthetic input files match published SHA-256 hashes')
