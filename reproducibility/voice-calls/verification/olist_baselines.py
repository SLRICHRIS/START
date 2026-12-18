"""Certify Olist's published seller assignments by checking disambiguating lines.

Run with Python 3.12, assertions enabled. Input: the unmodified item CSV from
https://github.com/olist/work-at-olist-data/tree/d9e49802f3e92d09ee94ab9ccc5e457f207a8959/datasets
Source: Olist & A. Sionek, 2018, doi:10.34740/KAGGLE/DSV/195341.
Aggregate derivatives are distributed under CC BY-NC-SA 4.0.
The seller roster and item-level amounts are known. Per-seller totals are
calculated from the file and treated as trusted, not external receipts.
These are all-agreement counts for certifying the original assignment.
"""
import csv, hashlib, json, sys
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

HASH = '4f6abdbbc94036d0df4a76fa0520c072e31a40119d70f7f370fba1e2285d2bcb'

def records(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != HASH:
        raise ValueError('Unexpected Olist item file or line endings')
    orders = defaultdict(dict)
    with path.open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            g = orders[row['order_id']]
            line = int(row['order_item_id'])
            cash = [Decimal(row[k])*100 for k in ('price','freight_value')]
            assert line not in g and all(v >= 0 and int(v)==v for v in cash)
            g[line] = (row['seller_id'],int(cash[0]),int(cash[1]))
    assert sum(map(len,orders.values())) == 112650
    for g in orders.values():
        codes = {}
        rows = [(codes.setdefault(s,len(codes)),a,b) for _,(s,a,b) in sorted(g.items())]
        if len(codes)>1:
            yield rows

def certify(seller, amount):
    """Distinct rival assignments have separate votes, even with identical supports."""
    n,k = len(seller),len(set(seller))
    def totals(s):
        t=[0]*k
        for c,v in zip(s,amount,strict=True):
            t[c]+=v
        return t
    target=totals(seller)
    edges = tuple(sum(1<<i for i in range(n) if s[i] != seller[i])
                  for s in product(range(k),repeat=n)
                  if s!=seller and len(set(s))==k and totals(s)==target)
    minimum=next(r for r in range(n+1)
                 if any(all(sum(q) & e for e in edges)
                        for q in combinations([1<<i for i in range(n)],r)))
    @lru_cache(None)
    def plans(rivals):
        if not rivals:
            return (0,0,0,Fraction(0))
        disputed=[i for i in range(n) if any(e & (1<<i) for e in rivals)]
        after={i:tuple(e for e in rivals if not e & (1<<i)) for i in disputed}
        largest=min(disputed,key=lambda i:(-amount[i],i))
        greedy=min(disputed,key=lambda i:(len(after[i]),i))
        future={i:plans(after[i]) for i in disputed}
        return (1+min(v[0] for v in future.values()),1+future[largest][1],
                1+future[greedy][2],1+sum(v[3] for v in future.values())/len(disputed))
    opt,high,greedy,random_mean=plans(edges)
    assert minimum==opt<=high and opt<=greedy and opt<=random_mean
    return dict(orders=1,items=n,ambiguous=int(bool(edges)),rivals=len(edges),
                exact=opt,largest=high,most_rivals=greedy,uniform_mean=random_mean,
                largest_worse=int(high>opt),most_rivals_worse=int(greedy>opt))

def analyze(path):
    out={name:Counter() for name in ('freight','price_plus_freight')}
    for rows in records(path):
        seller=tuple(x[0] for x in rows)
        out['freight'].update(certify(seller,[x[2] for x in rows]))
        out['price_plus_freight'].update(certify(seller,[x[1]+x[2] for x in rows]))
    for report in out.values():
        report['uniform_exact_fraction']=str(report['uniform_mean'])
        report['uniform_mean']=float(report['uniform_mean'])
    return out

if __name__=='__main__':
    if len(sys.argv)!=2 or not __debug__:
        raise SystemExit('Usage: python olist_baselines.py /path/to/olist_order_items_dataset.csv')
    print(json.dumps(analyze(Path(sys.argv[1])),sort_keys=True,indent=2))
