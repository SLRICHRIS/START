"""Cross-check the public bank exercise without using the closed-form minimum.

For every cohort and key, find disjoint incompatible pairs by maximum matching.
For small ambiguous day groups, enumerate alternative labelings and actual
agreement-path checks. Print aggregates only. See BANK.md for the assumptions.
"""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import json,urllib.request
import bank_audit as ref

def matching(pairs):
    # Bipartite graph with edge (TT row, other row) iff server labels differ.
    opposite=[(j,x) for j,(x,t) in enumerate(pairs) if not t]
    match={}
    def assign(i,seen):
        for j,x in opposite:
            if j not in seen and pairs[i][0]!=x:
                seen.add(j)
                if j not in match or assign(match[j],seen):
                    match[j]=i
                    return True
        return False
    for i,(_,t) in enumerate(pairs):
        if t:
            assign(i,set())
    assert len(set(match.values()))==len(match)
    return len(match)

def check_small(v,m):
    # Independent enumeration. Repeated server labels count as one assignment.
    labels=[s for _,s,t in v]
    tt=[t for _,s,t in v]
    expected=Counter(s for s,t in zip(labels,tt) if t)
    remaining=Counter(labels)
    wrong=Counter()
    def search(i,a,mask):
        if i==len(v):
            if a!=expected:
                wrong[mask]+=1
            return
        for s in remaining:
            if remaining[s]:
                remaining[s]-=1
                if tt[i]: a[s]+=1
                search(i+1,a,mask | (int(s!=labels[i])<<i))
                if tt[i]: a[s]-=1
                remaining[s]+=1
    search(0,Counter(),0)
    n=len(v)
    first=next(k for k in range(n+1)
               if any(all(sum(mask)&diff for diff in wrong)
                      for mask in combinations([1<<i for i in range(n)],k)))
    assert m==first
    left=wrong.copy()
    steps=0
    while left:
        j=max(range(n),key=lambda i:sum(k for d,k in left.items() if d & (1<<i)))
        left={d:k for d,k in left.items() if not (d & (1<<j))}
        steps+=1
    assert steps==ref.select(v,'greedy')
    return sum(wrong.values())

def main(data):
    result=json.loads(Path(__file__).with_name('bank_results.json').read_text())
    totals=Counter()
    diagnostic=Counter()
    for month in ref.MONTHS:
        fname=month+'.txt'
        if data is None:
            with urllib.request.urlopen(ref.BASE+fname,timeout=120) as stream:
                b=stream.read()
        else:
            b=(data/fname).read_bytes()
        assert sha256(b).hexdigest()==ref.SHA256[fname]
        rows=[]
        for line in b.decode('ascii').splitlines()[1:]:
            row=line.split('\t')
            if len(row)!=17 or row[12]!='AGENT': continue
            if row[4].strip() not in ref.TYPES: continue
            if int(row[15])<=0 or row[16].strip() in ('','NO_SERVER'): continue
            stamp=tuple(map(int,row[13].split(':')))
            t=row[4].strip()=='TT'
            rows.append((row[5],int(row[15]),stamp,(int(row[1]),row[0]),row[16].strip(),t))
            diagnostic['rows']+=1
            diagnostic['TT']+=int(t)
            diagnostic['TT_seconds']+=t*int(row[15])
        for name,digits,cutoff in [('day',0,1),('hour',1,1),('minute',2,1),('second',3,1),
                                  ('day_5s',0,5),('day_10s',0,10)]:
            blocks=defaultdict(list)
            for day,q,stamp,order,server,t in rows:
                if q>=cutoff:
                    blocks[day,q,stamp[:digits]].append((order,server,t))
            for group in blocks.values():
                if len(group)<2 or not any(t for _,_,t in group):
                    continue
                pairs=[(s,t) for _,s,t in group]
                m=matching(pairs)
                totals[name]+=m
                if name=='day' and m and len(group)<=7:
                    diagnostic['small_groups']+=1
                    diagnostic['small_wrong_assignments']+=check_small(sorted(group),m)
    assert diagnostic['rows']==result['input']['retained']
    assert diagnostic['TT']==result['input']['TT_retained']
    assert diagnostic['TT_seconds']==result['input']['TT_service_seconds']
    for k,r in result['tests'].items():
        assert totals[k]==r['minimum'],k
    print(dict(diagnostic))
    print('All six minimum totals agree with maximum matching.',dict(totals))

if __name__=='__main__':
    main(ref.args().data)
