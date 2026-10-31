"""Offline smoke test: demo participants, explicit fixture provenance; creates only private output."""
import tempfile
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pilot.runner import run_trial
from pilot.ledger import connect, record_outcome, rows_for_analysis
from pilot.core import aggregate_rows

def main():
    with tempfile.TemporaryDirectory() as tmp:
        c = connect(Path(tmp)/'smoke.sqlite')
        for i,task in enumerate(('shipping','returns','order_tracking','availability')*5):
            trial,arm,answer=run_trial(c,f'offline-{i}','study-smoke',task,live_enabled=False,
                       payer_class='unknown',rates_file=Path(__file__).resolve().parents[1]/'pilot'/'rates.json')
            record_outcome(c,trial,int(i%3!=0))
        rows=rows_for_analysis(c)
        assert len(rows)==20
        assert all(x['source_class']!='provider_reported' for x in rows)
        assert sum(x['total_tokens'] for x in rows if x['arm']=='baseline')==0
        assert sum(int(x['resolved'] is not None) for x in rows)==20
        print(f'PASS: 20 demo trials, {len(aggregate_rows(rows))} provenance-separated aggregate groups, zero live requests')
        c.close()

if __name__=='__main__':main()
