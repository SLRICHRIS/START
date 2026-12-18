"""Reconstruct the bank callback attribution benchmark. Python 3.10+, standard library.

Use: python -B bank_audit.py --data /path/to/files
Or:  python -B bank_audit.py --fetch
Credit: I. Guedj and A. Mandelbaum, "Anonymous Bank" Call-Center Data,
Technion, 9 February 2000. See BANK.md for provenance, caveats and proof.
"""
import argparse, csv, hashlib, io, json, math, urllib.request
from collections import Counter, defaultdict
from pathlib import Path

REV='1378c2d167b19c1bfff866e0b93663b5fe97c993'
BASE=f'https://raw.githubusercontent.com/Rajesh-Nair/Call-centre-timeseries-data-analysis/{REV}/data/'
SHA256={
    'april.txt': '831bd7e8d4c4d612ad9366d271773f26ee5fa96233bbba5b62a4f32552928920',
    'august.txt': '2a61cf61d52cc62d18d0fe96f89aae8b5378d5b345775ecfcbe704bf30d9af60',
    'december.txt': '1c723ffc05d1567d59025b1b68079739bc4c339f80aafba4398ee80f639a3209',
    'february.txt': '30ab4eb9e02a4f89fbd468964ef76367969d8205462a660329478aed938b44c9',
    'january.txt': '13d249d48a1ca5dff267ba3adea03358734c6c8958b3d712b14893959751fbd7',
    'july.txt': '80012ee43912072e26c3fc00369a925e75102b61776e25130bfac8750addd9b0',
    'june.txt': '440da9c640e54492715c92250cc64cb56bee29cdc17d742951b44b7be2b59be5',
    'march.txt': '5de374ac6628982dec3a2e4553c3fa7b8d4249bb85bba79bdae185b8408ddae7',
    'may.txt': '3ff4cc196134a4b3b2b57e5688f059979be2af4f5275e78693f5735d123914c6',
    'november.txt': '15cf6ea228fd3718ee961bdfe7cf6d938a458d010df5dcc0475fdb084e246918',
    'october.txt': '078b3faccfbc86b8ca97d8c0ad2750119e6a36fd5184d058330e16f698a81932',
    'september.txt': 'a6d8a914d232b02b171279033ec8c87c3f607ed218a86c36c06847769a15f00d',
}
MONTHS='january february march april may june july august september october november december'.split()
TYPES={'PS','PE','IN','NE','NW','TT'}

def seconds(z):
    h,m,s=map(int,z.split(':'))
    assert 0<=h<24 and 0<=m<60 and 0<=s<60
    return h*3600+60*m+s

def load_month(month, data):
    name=MONTHS[month-1]+'.txt'
    if data is None:
        with urllib.request.urlopen(BASE+name,timeout=120) as stream:
            body=stream.read()
    else:
        body=(data/name).read_bytes()
    if hashlib.sha256(body).hexdigest()!=SHA256[name]:
        raise ValueError(f'Unexpected local file or line endings for {name}')
    r=csv.reader(io.StringIO(body.decode('ascii')),delimiter='\t')
    header=next(r)
    assert len(header)==17
    seen=set()
    rows=[]
    c=Counter()
    for z in r:
        c['rows']+=1
        if len(z)!=17:
            c['malformed']+=1
            continue
        channel,call,_,_,typ,day,_,_,_,_,_,_,outcome,start,finish,duration,server=z
        typ,server=typ.strip(),server.strip()
        assert day.startswith(f'99{month:02d}')
        key=(day,int(call),channel)
        assert key not in seen
        seen.add(key)
        if typ not in TYPES:
            c['undocumented_type']+=1
            continue
        assert outcome in {'PHANTOM','AGENT','HANG'}
        c[outcome]+=1
        if typ=='TT': c['TT_'+outcome]+=1
        if outcome!='AGENT':
            continue
        dt=int(duration)
        if dt<=0:
            c['zero_service']+=1
            if typ=='TT': c['TT_zero_service']+=1
            continue
        if server=='NO_SERVER' or not server:
            c['positive_missing_server']+=1
            if typ=='TT':
                c['TT_positive_missing_server']+=1
                c['TT_seconds_missing_server']+=dt
            continue
        t=seconds(start)
        assert dt==(seconds(finish)-t)%86400
        c['retained']+=1
        c['service_seconds']+=dt
        if typ=='TT':
            c['TT_retained']+=1
            c['TT_service_seconds']+=dt
        # Tie order uses submitted identifiers. No customer ID is accessed.
        rows.append((day,dt,t,key,server,typ=='TT'))
    assert c['rows']==sum(c[q] for q in ['malformed','undocumented_type','AGENT','PHANTOM','HANG'])
    assert c['AGENT']==c['zero_service']+c['positive_missing_server']+c['retained']
    return c,rows

def multinomial(values):
    v=list(values)
    return math.factorial(sum(v))//math.prod(math.factorial(x) for x in v)

def select(rows,rule):
    """Rows sorted by call ID, then VRU+line. Identify conflicts within the current block."""
    pairs=[(s,t) for _,s,t in rows]
    checks=0
    while pairs:
        a=Counter(s for s,t in pairs)
        b=Counter(t for s,t in pairs)
        if len(a)<2 or len(b)<2:
            break
        n=len(pairs)
        cells=Counter(pairs)
        if rule=='greedy':
            allways=multinomial(a.values())
            same=multinomial(cells[s,True] for s in a)*multinomial(cells[s,False] for s in a)
        def score(st):
            s,t=st
            if rule=='greedy':
                # Total residual distinct assignments minus those preserving
                # callback seconds. Each possible confirmation removes one line.
                return allways*a[s]//n - same*cells[s,t]//b[t]
            if rule=='tt_first':
                return not t
            if rule=='pair_greedy':
                return -(b[not t]-cells[s,not t])
            if rule=='minority_first':
                return b[t]
            if rule=='id_order':
                return 0
            raise ValueError(rule)
        j=min(range(n),key=lambda i: score(pairs[i]))
        pairs.pop(j)
        checks+=1
    return checks

RULES=('greedy','tt_first','pair_greedy','minority_first','id_order')
def analyze(rows,width,threshold=1):
    blocks=defaultdict(list)
    for day,dt,t,key,server,tt in rows:
        if dt>=threshold:
            blocks[day,dt,t//width].append((key,server,tt))
    r=Counter()
    for (_,dt,_),v in blocks.items():
        n=len(v)
        r['blocks']+=1
        r['rows']+=n
        aa=Counter(s for _,s,t in v)
        b=sum(t for _,s,t in v)
        r['TT']+=b
        r['TT_seconds']+=dt*b
        a=max(aa.values())
        full=n-a
        m=n-max(a,b,n-b)
        r['label_checks']+=full
        r['ambiguous_label_blocks']+=int(full>0)
        if not m: continue
        r['ambiguous_TT_blocks']+=1
        r['ambiguous_TT_rows']+=b
        r['ambiguous_TT_seconds']+=dt*b
        r['label_checks_in_ambiguous_TT_blocks']+=full
        r['minimum']+=m
        v.sort()
        for rule in RULES:
            count=select(v,rule)
            assert count>=m
            r[rule]+=count
            r[rule+'_suboptimal_blocks']+=int(count>m)
    return r

KEYS={'day':86400,'hour':3600,'minute':60,'second':1}
def analyze_all(data):
    counts=Counter()
    out=defaultdict(Counter)
    by_month={}
    for month in range(1,13):
        c,rows=load_month(month,data)
        counts.update(c)
        sub={}
        for k,width in KEYS.items():
            stats=analyze(rows,width)
            out[k].update(stats)
            sub[k]=stats['minimum']
        out['day_5s'].update(analyze(rows,86400,5))
        out['day_10s'].update(analyze(rows,86400,10))
        by_month[f'1999-{month:02d}']=dict(c,minimum=sub)
    fields=['blocks','rows','TT','TT_seconds','label_checks','ambiguous_label_blocks',
            'ambiguous_TT_blocks','ambiguous_TT_rows','ambiguous_TT_seconds',
            'label_checks_in_ambiguous_TT_blocks','minimum',*RULES,
            *(rule+'_suboptimal_blocks' for rule in RULES)]
    return {'input':dict(counts),'tests':{k:{f:r[f] for f in fields} for k,r in out.items()},
            'months':by_month}

def args():
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--data',type=Path)
    group.add_argument('--fetch',action='store_true')
    if not __debug__: raise SystemExit('Enable Python assertions for these checks')
    return p.parse_args()
if __name__=='__main__':
    print(json.dumps(analyze_all(args().data),indent=2,sort_keys=True))
