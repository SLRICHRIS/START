"""Verify the lower bound for a one-sided audit of the simulated USD 50 claim.

Run: python -B certificate.py /path/to/START_Voice_Replication
This uses the original per-order replay and validates a concrete witness.
No optimizer or network is needed for verification.
"""
import csv
from collections import defaultdict
from fractions import Fraction as Q
import json
from math import comb
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent

def verify(root):
    sys.path.insert(0,str(root/'callback_audit'))
    from compare import lines_by_policy, priced
    rows=lines_by_policy(root/'data/base.csv.gz')
    bills={k:priced(rows[k],100) for k in 'FU'}
    balances={k:sum(v for f,v in bill if f) for k,bill in bills.items()}
    assert balances==dict(F=53587,U=45512)
    threshold=5000
    missing=balances['F']-balances['U']-threshold+1
    assert missing==3076
    by_cost=defaultdict(list)
    used=set()
    f=bills['F']
    with (root/'callback_audit/results/cents_F_groups.csv').open() as inp:
        for row in csv.DictReader(inp):
            cb=int(row['callback_line'])-1
            fee=int(row['callback_units'])
            init=tuple(int(row[k])-1 for k in ['initial_1','initial_2'] if row[k])
            assert 0<=cb<len(f) and f[cb]==(1,fee)
            assert all(0<=i<len(f) and f[i][0]==0 for i in init)
            assert sum(f[i][1] for i in init)==fee
            group=(cb,)+init
            assert len(set(group))==len(group) and used.isdisjoint(group)
            used.update(group)
            by_cost[fee].append(group)
    assert len([i for i in used if f[i][0]])==sum(x[0] for x in f)==4886
    bundles=[]
    with (HERE/'bundles.csv').open() as inp:
        for row in csv.DictReader(inp):
            costs=[int(x) for x in row['amounts'].split()]
            assert sum(costs)>=28 and int(row['multiplicity'])>0
            for _ in range(int(row['multiplicity'])):
                bundles.append(tuple(i for v in costs for i in by_cost[v].pop()))
    touched=set()
    amounts=[]
    for g in bundles:
        assert touched.isdisjoint(g)
        touched.update(g)
        a=sum(f[i][1] for i in g if f[i][0])
        b=sum(f[i][1] for i in g if not f[i][0])
        assert a==b and a>=28
        amounts.append(a)
    M=len(bundles)
    k=110
    assert M==1912
    least=sum(sorted(amounts)[:k])
    assert least==3080>=missing
    # A uniform k-subset of the M bundles switches all its payer labels.
    # An all-agreement path of length n can touch at most n bundles.
    miss=lambda n: Q(comb(M-n,k),comb(M,k))
    pps=lambda n: Q(balances['F']-missing,balances['F'])**n
    alpha=Q(1,100)
    assert miss(76)>alpha>=miss(77)
    assert pps(77)>alpha>=pps(78)
    # Evaluate a separate historical query-price stress test.
    pi=Q(1,10)
    W=10
    fixed=Q(1,2)
    price=Q(1,10)
    stress={}
    for n,risk in [(4350,0),(78,alpha)]:
        cost=n*price+fixed
        stress[str(n)]=dict(retrieval_USD=float(n*price),total_USD=float(cost),
            net_lower_USD=float((1-risk)*pi*W-cost),net_upper_USD=float(pi*W-cost))
    return dict(bundles=M,switched_bundles=k,min_switched_cents=least,
        min_bundle_cents=min(amounts),callbacks_bundled=sum(f[i][0] for i in touched),
        single_line_one_sided_worst_case_at_least=77,fee_sampling_sufficient=78,
        lower_bound_at_76=float(miss(76)),lower_bound_at_77=float(miss(77)),
        pps_miss_bound_at_77=float(pps(77)),pps_miss_bound_at_78=float(pps(78)),
        historical_query_scenario=stress)

if __name__=='__main__':
    if len(sys.argv)!=2 or not __debug__:
        raise SystemExit('Usage: python -B certificate.py /path/to/START_Voice_Replication')
    print(json.dumps(verify(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
