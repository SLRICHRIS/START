"""Reconstruct aggregate call outcomes and test a deliberately withheld link.

python -B waterdrop.py [path/to/replication-repo] > waterdrop.json
No argument downloads only the two public aggregate logs. Python 3.10+.
Data credit: Liao et al. (2026), doi:10.1093/pnasnexus/pgag371.
The Waterdrop raw calls are private. No call-level records are used or inferred.
"""
import hashlib
import json
import re
import sys
import urllib.request
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

REV = '8ecf0d519cddf801e324ce2de78c225ffc2e272a'
URL = ('https://raw.githubusercontent.com/holyfantasticyc/'
       'generative-ai-agent-holiday-production-replication/'+REV+'/logs/')
HASH = {
    'tableA1_summary_statistics.log': 'a6d378dcb198c60d5e2439760a496af6c1485e1ddf4f43905b95514c251f6e4c',
    'tableA3_robust_notcontrols.log': '6c81288e9b018c12f1661878614513bc57d3f50728d984dcbf93bf5fc4e2f856',
}

def read(name, root):
    if root is None:
        with urllib.request.urlopen(URL+name,timeout=60) as response:
            raw=response.read()
    else:
        raw=(root/'logs'/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=HASH[name]:
        raise ValueError('Unexpected revision or line endings in '+name)
    return raw.decode('utf-8')

def limits(s):
    """Conservative intervals, half of the final displayed digit on each side."""
    d=Decimal(s)
    half=F(10)**d.as_tuple().exponent/2
    return F(d)-half,F(d)+half

def contains(span,x):
    return span[0]<=x<=span[1]

def nums(interval,k=2):
    a,b=interval
    # The same displayed answer must hold at both extremes.
    assert round(a,k)==round(b,k),(a,b,k)
    return float(round(a,k))

def scale(interval,mult):
    return tuple(z*mult for z in interval)

def plus(a,b):
    return a[0]+b[0],a[1]+b[1]

def rate_counts(n,total,base,delta):
    """Enumerate integer counts consistent with both displayed rate coefficients."""
    for nh in range(1,n):
        na=n-nh
        # The printed staff rate confines this count to at most one integer.
        assert (base[1]-base[0])*nh/100 < 1
        sh=round((base[0]+base[1])*nh/200)
        sa=total-sh
        if 0<=sh<=nh and 0<=sa<=na and contains(base,F(100*sh,nh)):
            if contains(delta,F(100*sa,na)-F(100*sh,nh)):
                yield nh,na,sh,sa

def compute(root=None):
    a1,a3=[read(name,root) for name in HASH]
    a1rows=re.findall(r'^\s*N \|([^\n]+)\n\s*Mean \|([^\n]+)',a1,re.M)
    n=int(a1rows[1][0].split()[0])
    sales=int(a1rows[2][0].split()[0])
    assert contains(limits(a1rows[1][1].split()[0]),F(100*sales,n))
    refund_share=limits(a1rows[2][1].split()[4])
    refunds,=[r for r in range(sales+1) if contains(refund_share,F(r,sales))]
    assert (n,sales,refunds)==(42537,1255,221)
    assert re.search(r'reghdfe .y. if_AI\s+///\s+, noa\s+cl\(crm_user_id\)',a3)
    # No other regressors or fixed effects. The intercept is the human
    # sample mean and the slope is the AI mean minus that mean.
    rows=re.findall(r'^\s*if_AI \|\s+([-.\d]+)[^\n]*\n\s*_cons \|\s+([-.\d]+)',a3,re.M)
    ns=[int(z.replace(',','')) for z in re.findall(r'Number of obs\s*=\s*([\d,]+)',a3)]
    assert len(rows)==9 and ns[:7]==[n,n,sales,sales,n,sales,sales]
    coeff=[(limits(base),limits(delta)) for delta,base in rows]
    (nh,na,sh,sa),=list(rate_counts(n,sales,*coeff[0]))
    # An independent pooled check counts calls contributing to the raw
    # regression indicators after the Stata percentage transformation.
    assert f'({sales:,} real changes made)' in a3
    assert f'({refunds:,} real changes made)' in a3
    base,diff=coeff[6]
    (rh,ra),=[(h,refunds-h) for h in range(refunds+1)
              if h<=sh and refunds-h<=sa and contains(base,F(100*h,sh))
              and contains(diff,F(100*(refunds-h),sa)-F(100*h,sh))]
    assert (nh,na,sh,sa,rh,ra)==(27313,15224,967,288,166,55)
    h_mean,delta=coeff[1]
    a_mean=plus(h_mean,delta)
    th,ta=scale(h_mean,nh),scale(a_mean,na)
    # Check the independent pooled mean as well.
    pooled=scale(limits(a1rows[1][1].split()[1]),n)
    l,u=plus(th,ta)
    assert max(l,pooled[0])<=min(u,pooled[1])
    def summary(calls,with_sale,with_refund,mean,time):
        clean=with_sale-with_refund
        return dict(calls=calls,sale_calls=with_sale,any_refund_calls=with_refund,
                    sale_calls_no_refund=clean,seconds_per_call=nums(mean),
                    minutes_per_sale_call=nums(scale(time,F(1,60*with_sale))),
                    minutes_per_sale_call_no_refund=nums(scale(time,F(1,60*clean))))
    # AI price / staff price for tied linear talk expenditure per qualifying call.
    ratio=th[0]/ta[1],th[1]/ta[0]
    break_even=nums(scale(ratio,F(100*(sa-ra),sh-rh)))
    key='constructed_agent_link_test'
    output={'staff':summary(nh,sh,rh,h_mean,th),
            'AI':summary(na,sa,ra,a_mean,ta),
            'break_even_AI_pct_of_staff_minute_price':break_even,
            'all_refund_call_labels_checks':refunds,
            key:[]}
    # Constructed experiment. Delete the group split of the refund total.
    # One confirmation reveals whether one refund-flagged sale call was AI.
    # Every binary flag assignment is eligible, with fixed actor sale totals.
    # This is a thought experiment, not an observed audit or payment record.
    assert refunds<min(sa,sh)
    for pct in [10,25,50,60,65,69,70,75,80,90,95,100]:
        # x ranges over every feasible number of AI-handled refund flags.
        # At each x, compare the two linear costs for all rounding intervals.
        dearer=[]
        for x in range(refunds+1):
            cost_a=scale(ta,F(pct,100*(sa-x)))
            cost_h=scale(th,F(1,sh-refunds+x))
            assert cost_a[0]>cost_h[1] or cost_a[1]<cost_h[0]
            dearer.append(cost_a[0]>cost_h[1])
        assert dearer==sorted(dearer)
        threshold=sum(not y for y in dearer)
        # Enumerate all confirming plans by counts of each type. A plan
        # with a AI confirmations and h staff confirmations leaves x in
        # [a,refunds-h]. Both endpoints must yield the same decision.
        minimum=min(a+h for a in range(ra+1) for h in range(rh+1)
                    if dearer[a]==dearer[refunds-h])
        assert minimum==(threshold if dearer[ra] else refunds-threshold+1)
        # A uniform order of the same 221 items needs the minimum-th
        # desired label. Confirmed opposite labels do not help certify
        # that side. The negative hypergeometric expectation follows
        # from equally spaced mean positions in a random permutation.
        good=ra if dearer[ra] else rh
        expected=F(minimum*(refunds+1),good+1)
        assert minimum<=expected<=refunds
        output[key].append(dict(AI_price_pct=pct,AI_cost_higher=dearer[ra],
                                target=('AI' if dearer[ra] else 'staff') if minimum else None,
                                uniform_order_mean_checks=round(float(expected),6),
                                first_x_with_higher_AI_cost=threshold if threshold<=refunds else None,
                                minimum_confirmations=minimum))
    assert output[key][6]['minimum_confirmations']==54
    return output

if __name__=='__main__':
    if not __debug__ or len(sys.argv)>2:
        raise SystemExit('Use python -B waterdrop.py [path/to/repo]')
    print(json.dumps(compute(Path(sys.argv[1]) if len(sys.argv)==2 else None),indent=2))
