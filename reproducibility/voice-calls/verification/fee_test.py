"""Confirm a callback spending threshold or limit the risk of paying in error.

Usage: python fee_test.py /path/to/START_Voice_Replication
Writes only aggregate outputs to the current directory. Inputs are simulated.
"""
import csv, json, random, statistics, sys
from itertools import accumulate
from bisect import bisect_left
from fractions import Fraction as Q
from math import comb
from pathlib import Path

def write_csv(name, rows):
    with open(name,'w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def bills(root):
    # Reconstruct fees from the order-level replay and validate all disjoint
    # exchanges. If this fails, the proof of minimality cannot be used.
    sys.path.insert(0,str(root/'callback_audit'))
    from compare import lines_by_policy, priced, construct
    data=lines_by_policy(root/'data'/'base.csv.gz')
    out={}
    for policy in 'FU':
        lines=priced(data[policy],100)
        report,covered,_,ordered,prefix=construct(lines)
        assert not report['unmatched'] and len(covered)==report['callbacks']
        with (root/'callback_audit'/'results'/('cents_'+policy+'_rank.csv')).open() as f:
            saved=list(csv.DictReader(f))
        assert len(saved)==len(ordered)
        for i,(j,row) in enumerate(zip(ordered,saved,strict=True),1):
            assert (j+1,lines[j][1],prefix[i]) == tuple(int(row[k]) for k in
                                                  ('callback_line','units','prefix_units'))
        out[policy]=[amount for flag,amount in lines if flag]
    return out['F'],out['U']

def stop(fees, target):
    return bisect_left(list(accumulate(fees,initial=0)),target)

def pps(bad,total,alpha,sensitivity=Q(1)):
    # Fixed labels, independent fee-proportional draws with replacement.
    # Sensitivity below 1 assumes fresh independent check errors each draw.
    miss=1-sensitivity*Q(bad,total)
    p=Q(1)
    r=0
    while p>alpha:
        r+=1
        p*=miss
    assert p<=alpha and miss**(r-1)>alpha
    return r,float(p)

def uniform(k,m,alpha):
    # Worst-case k mismatches. Exact hypergeometric tail, no replacement.
    for r in range(1,m+1):
        miss=Q(comb(m-k,r),comb(m,r))
        if miss<=alpha:
            return r,float(miss)
    raise ValueError('no possible false claim')

def main(root):
    fees,other=bills(root)
    m,total,C=len(fees),sum(fees),sum(other)
    assert (m,total,len(other),C)==(4886,53587,4079,45512)
    target=C+5000
    top=sorted(fees,reverse=True)
    exact=stop(top,target)
    assert (exact,sum(top[:exact-1])-C,sum(top[:exact])-C)==(4350,4998,5005)
    assert stop(top,C+1)==3658
    rng=random.Random(20261218)
    random_n=[]
    for i in range(1000):
        x=fees.copy()
        rng.shuffle(x)
        random_n.append(stop(x,target))
    random_n.sort()
    assert min(random_n)>=exact
    # Under any false claim, field-paid F callbacks sum to at most C+4999.
    bad=total-target+1
    k=stop(top,bad)
    assert sum(top[:k-1])<bad<=sum(top[:k])
    # Verify the missing-mass bound is attainable using the disjoint swaps.
    reachable=1
    for v in fees:
        reachable|=reachable<<v
    assert (reachable>>bad)&1
    test={'F_cents':total,'U_cents':C,'minimum_misassigned_cents':bad,
          'minimum_misassigned_lines':k,'exact_largest':exact,
          'invoice_order':stop(fees,target),'all_F':m,'all_F_and_U':m+len(other),
          'permutations':len(random_n),'seed':20261218,
          'order_median':statistics.median(random_n),
          'order_mean':statistics.mean(random_n),'order_p025_nearest_rank':random_n[24],
          'order_p975_nearest_rank':random_n[974]}
    risks=[]
    for a in [Q(1,20),Q(1,100),Q(1,1000)]:
        for s in [Q(1),Q(95,100),Q(9,10)]:
            n,p=pps(bad,total,a,s)
            risks.append(dict(test='fee_proportional_with_replacement',alpha=float(a),
                           check_sensitivity=float(s),checks=n,miss_bound=p))
        n,p=uniform(k,m,a)
        risks.append(dict(test='uniform_without_replacement',alpha=float(a),
                         check_sensitivity=1.0,checks=n,miss_bound=p))
    write_csv('risks.csv',risks)
    a=Q(1,100)
    nr=pps(bad,total,a)[0]
    nu=uniform(k,m,a)[0]
    assert nr==78
    plans=[('exact',exact,Q(0)),('all_F',m,Q(0)),('fee_proportional',nr,a),
           ('uniform',nu,a)]
    # Payment by default. A discrepancy triggers conclusive adjudication.
    # K is a fixed all-inclusive overhead. All n checks/draws are paid for.
    rows=[]
    for W in [10,25,50]:
        for pi in [Q(1,100),Q(1,10),Q(1,4)]:
            for K in [Q(0),Q(1,2),Q(5)]:
                for c in [Q(1,10000),Q(1,1000),Q(1,100),Q(1,10)]:
                    for method,n,alpha in plans:
                        lower=(1-alpha)*pi*W-K
                        cost=K+n*c
                        rows.append(dict(method=method,fee_USD=W,invalid_probability=float(pi),
                            fixed_USD=float(K),per_check_USD=float(c),checks=n,alpha=float(alpha),
                            total_cost_USD=float(cost),net_benefit_lower_USD=float(lower-n*c),
                            max_per_check_for_nonnegative_bound_USD=float(lower/n) if lower>=0 else 'none'))
    write_csv('economics.csv',rows)
    # Alternative contract thresholds on these same two bills.
    sensitivity=[]
    for t in [1,100,1000,2500,5000,7500,8000,8075]:
        missing=total-C-t+1
        reachable_tail=reachable>>missing
        missing+=(reachable_tail & -reachable_tail).bit_length()-1
        count=stop(top,C+t)
        draws=pps(missing,total,a)[0] if missing>100 else None
        if draws is None:
            # Keep powers with very small miss fractions compact in memory.
            from decimal import Decimal, localcontext
            with localcontext() as context:
                context.prec=55
                q=1-Decimal(missing)/total
                alpha=Decimal('0.01')
                draws=int(alpha.ln()/q.ln())+1
                assert q**draws<=alpha<q**(draws-1)
        sensitivity.append(dict(threshold_cents=t,exact=count,invoice_order=stop(fees,C+t),
                            minimum_missing_cents=missing,pps_draws_at_1pct=draws,
                            cheaper_by_count=min(count,draws)))
    write_csv('thresholds.csv',sensitivity)
    with open('fee_results.json','w') as f:
        print(json.dumps(test,indent=2,sort_keys=True),file=f)
    print(test)
    print('1% fee-proportional and uniform draws',nr,nu)

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Run python fee_test.py /path/to/START_Voice_Replication')
    main(Path(sys.argv[1]).resolve())
