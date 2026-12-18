"""Recompute the enterprise tests and simulated fee bound. See README.md."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
SHA = 'a44b5cc7789427da882459d7ccf8d2e24fac95f1c4e84a58e4587ec1253b0e52'

def check_hash(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f'Unexpected file contents in {path}')

def check(script, expected, *args):
    print('Running', script, flush=True)
    result = subprocess.run([sys.executable, '-B', ROOT / script, *args],
                            cwd=ROOT, check=True, stdout=subprocess.PIPE, encoding='utf-8')
    if expected is None:
        print(result.stdout.strip())
        return
    ref = (ROOT / expected).read_text(encoding='utf-8')
    parse = json.loads if expected.endswith('.json') else str.splitlines
    if parse(ref) != parse(result.stdout):
        raise ValueError('Mismatch in '+expected)
    print('Matched', expected, flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--data', type=Path, help='Use a local directory of pinned public sources')
    mode.add_argument('--fetch', action='store_true', help='Download pinned inputs for all public tests')
    p.add_argument('--archive', type=Path, default=ROOT.parent/'START_Voice_Agents_Replication.zip')
    args = p.parse_args()
    if not __debug__:
        p.error('Keep assertions enabled.')
    for line in (ROOT/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        digest, name = line.split('  ', 1)
        check_hash(ROOT/name, digest)
    check_hash(args.archive, SHA)
    print('Verified checksums', flush=True)
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(args.archive) as z:
        z.extractall(tmp)
        check('fee/certificate.py','fee/certificate.json',Path(tmp)/'START_Voice_Replication')
    check('insurance/waterdrop_screen.py','insurance/waterdrop_screen.csv')
    if args.data is None and not args.fetch:
        print('Offline checks passed. Add --data DIR or --fetch to recompute the public-source results.')
        return
    path = args.data.resolve() if args.data else None
    check('insurance/waterdrop.py','insurance/waterdrop.json',*([path/'insurance'] if path else []))
    bank_args = ['--data',path/'bank'] if path else ['--fetch']
    check('bank/bank_audit.py','bank/bank_results.json',*bank_args)
    check('bank/bank_crosscheck.py',None,*bank_args)
    check('lender/lender.py','lender/lender_results.json',*(['--data',path/'lender'] if path else ['--fetch']))
    check('invoices/bpi_invoice.py','invoices/bpi_invoice.json',path/'invoices/bpi2019.zip' if path else '--fetch')
    print('All enterprise tests and fee checks passed.')

if __name__=='__main__':
    main()
