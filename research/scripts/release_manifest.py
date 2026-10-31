"""Build/verify signed-by-hash (not cryptographically signed) public release file inventory.

`--check` fails on changed public files. Never includes local participant ledgers or secrets.
"""
from __future__ import annotations
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/'quality'/'repository_manifest.json'
EXCLUDE={'__pycache__','.git','.venv','.pytest_cache','private','secrets'}

def inventory():
    result={}
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file() or any(part in EXCLUDE for part in p.relative_to(ROOT).parts):continue
        rel=p.relative_to(ROOT).as_posix()
        if rel=='quality/repository_manifest.json' or rel.endswith(('.pyc','.log','.sqlite-journal','.sqlite-wal','.sqlite-shm')):continue
        result[rel]=hashlib.sha256(p.read_bytes()).hexdigest()
    return result

def main():
    a=argparse.ArgumentParser();a.add_argument('--check',action='store_true');args=a.parse_args()
    data={'name':'START-Tokenomics','release':'0.7.0-pilot',
          'included_data':'synthetic_only',
          'live_api_measurements_included':0,
          'pilot_status':'offline_mock_tested_live_mode_not_run',
          'files_sha256':inventory()}
    if args.check:
        old=json.loads(TARGET.read_text(encoding='utf-8'))
        if old!=data:raise SystemExit('ERROR: release manifest changed or files missing. Investigate and regenerate intentionally.')
        print(f'PASS: {len(data["files_sha256"])} public project files match SHA-256 inventory')
    else:
        TARGET.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n',encoding='utf-8')
        print(f'Wrote SHA-256 manifest for {len(data["files_sha256"])} public files')
if __name__=='__main__':main()
