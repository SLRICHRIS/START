"""Reproduce START's verification tests without writing to the source directory."""
import argparse, hashlib, json, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
ARCHIVE=HERE.parent/'START_Voice_Agents_Replication.zip'
DIGEST='a44b5cc7789427da882459d7ccf8d2e24fac95f1c4e84a58e4587ec1253b0e52'

def check_hash(path,digest):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError(f'Failed SHA-256 for {path.name}. Check revision and line endings.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,default=ARCHIVE,help='unchanged voice replication ZIP')
    group=p.add_mutually_exclusive_group()
    group.add_argument('--fetch',action='store_true',help='download source CSVs into a temporary directory')
    group.add_argument('--data',type=Path,help='one directory containing the four unmodified public CSVs')
    p.add_argument('--populations',action='store_true',help='replay F and U for all 20 additional seeds')
    args=p.parse_args()
    if not __debug__:
        raise SystemExit('Run without -O and with PYTHONOPTIMIZE unset.')
    for line in (HERE/'SHA256SUMS').read_text().splitlines():
        digest,name=line.split('  ',1)
        check_hash(HERE/name,digest)
    check_hash(args.archive,DIGEST)
    print('Study archive and supplement hashes passed.',flush=True)
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp)
        with zipfile.ZipFile(args.archive) as z:
            z.extractall(work)
        base=work/'START_Voice_Replication'
        def run(script,*argv,compare=None):
            print('Running',script.name,flush=True)
            result=subprocess.run([sys.executable,'-B',script,*argv],cwd=work,check=True,
                                  stdout=subprocess.PIPE if compare else None)
            if compare:
                ref=(HERE/compare).read_bytes()
                if compare.endswith('.json'):
                    assert json.loads(result.stdout)==json.loads(ref),compare
                else:
                    assert result.stdout==ref,compare
        run(HERE/'fee_test.py',base)
        for name in ['fee_results.json','thresholds.csv','risks.csv','economics.csv']:
            assert (work/name).read_bytes()==(HERE/name).read_bytes(),name
        print('Callback rankings, disjoint exchanges, alternative thresholds, risk and cost grids passed.',flush=True)
        if args.fetch or args.data:
            src=args.data.resolve() if args.data else work
            if args.fetch:
                sys.path.insert(0,str(base/'olist'))
                import audit, leeds_audit
                for name in audit.SHA256:
                    audit.checked(name,src,True)
                with urllib.request.urlopen(leeds_audit.URL,timeout=120) as r:
                    (src/'2022-08.csv').write_bytes(r.read())
                check_hash(src/'2022-08.csv',leeds_audit.SHA256)
            run(base/'olist/audit.py','--data',src)
            run(base/'seller/check.py',src)
            run(base/'seller/alternatives.py',src)
            run(HERE/'olist_baselines.py',src/'olist_order_items_dataset.csv',compare='olist_baselines.json')
            run(HERE/'leeds_audit.py',src/'2022-08.csv',compare='leeds_results.json')
            run(HERE/'leeds_crosscheck.py',src/'2022-08.csv')
            print('Olist and Leeds source checks passed.',flush=True)
        else:
            print('Source CSV checks skipped. Use --fetch or --data.',flush=True)
        if args.populations:
            run(HERE/'fee_populations.py',base,compare='fee_populations.csv')
            print('All 20 additional paired replays reproduced.',flush=True)
        else:
            print('Additional simulations skipped. Use --populations to run them.',flush=True)
    print('All requested verification tests passed.')

if __name__=='__main__':
    main()
