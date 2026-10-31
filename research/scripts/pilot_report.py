"""Export aggregate telemetry. Raw ledger never committed to Git or exported by default."""
from __future__ import annotations
import argparse, csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pilot.core import aggregate_rows
from pilot.ledger import connect, rows_for_analysis


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--db',default='private/start_pilot.sqlite')
    ap.add_argument('--out',default='private/pilot_aggregate.csv')
    args=ap.parse_args()
    with connect(args.db) as conn:
        rows=aggregate_rows(rows_for_analysis(conn))
    p=Path(args.out);p.parent.mkdir(parents=True,exist_ok=True)
    if not rows:
        print('No records. No export created.')
        return
    with p.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
    print(f'Wrote {len(rows)} provenance-separated aggregate rows to {p}')

if __name__=='__main__': main()
