"""Optional sensitivity to a fixed false comparison under sampling risk.

Run python -B waterdrop_screen.py beside waterdrop.json. No network access.
First reproduce the input using waterdrop.py. The audit is constructed.
"""
import csv, json, sys
from fractions import Fraction
from math import comb
from pathlib import Path

def main():
    if not __debug__:
        raise SystemExit('Use Python with assertions enabled.')
    data=json.loads(Path(__file__).with_name('waterdrop.json').read_text(encoding='utf-8'))
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['AI_price_pct','target','proposed_labels','exact_confirmations','min_discrepancies_if_wrong','checks_1pct','conditional_miss_bound'])
    for row in data['constructed_agent_link_test']:
        r,mode,k=row['AI_price_pct'],row['target'],row['minimum_confirmations']
        if k==0:
            writer.writerow([r,'none',0,0,'',0,''])
            continue
        m=data[mode]['any_refund_calls']
        # A wrong comparison permits at most k-1 true labels of this type
        # anywhere. Given m proposed labels of that type, the least favorable
        # case has exactly k-1 of them correct. All other labels may be changed.
        # Draw uniformly without replacement from those m. Escalate any conflict.
        d=m-k+1
        assert 1<=d<=m
        p=lambda j:Fraction(comb(k-1,j),comb(m,j))
        j=next(i for i in range(k+1) if p(i)<=Fraction(1,100))
        assert p(j)<=Fraction(1,100)<p(j-1)
        assert p(j)==Fraction(comb(m-j,d),comb(m,d))
        writer.writerow([r,mode,m,k,d,j,round(float(p(j)),10)])

if __name__=='__main__':
    main()
