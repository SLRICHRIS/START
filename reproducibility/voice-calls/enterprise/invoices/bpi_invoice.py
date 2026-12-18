"""START evidence test on the BPI Challenge 2019 invoice receipt and clearing log.
Run python -B bpi_invoice.py bpi2019.zip or python -B bpi_invoice.py --fetch.
Source and interpretation are in BPI_INVOICE.md. No raw rows are exported.
"""
import argparse, csv, hashlib, io, json, sys, tempfile, urllib.request, zipfile
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from itertools import permutations
from pathlib import Path

MIRROR='https://raw.githubusercontent.com/mrsonuk/BPI_Challenge_2019/7e88affd1584a33ad1a6df73113df6a2633b017e/Dataset/BPIChallenge2019_Original.zip'
ZIP_SHA256='372b5a15c30f4a21b370db25b1912cc60ad1104d4198cfd34f8aecb2f4c2425a'
CSV_SHA256='7d592fb425690d13011d1b874fe2af63f61a66acfc368ecf87b4ed266e6cdb00'
IR='Record Invoice Receipt'
CL='Clear Invoice'
GR='Record Goods Receipt'
RP='Remove Payment Block'
EXCLUDE={'Cancel Goods Receipt','Cancel Invoice Receipt','Cancel Subsequent Invoice',
         'Vendor creates debit memo','Record Subsequent Invoice'}

def stamp(s):
    # Compare the recorded local timestamps directly, measuring delays by calendar date.
    assert len(s)==23 and s[2]==s[5]=='-' and s[10]==' '
    return (date(int(s[6:10]),int(s[3:5]),int(s[:2])).toordinal(),s[11:])

def load(zpath):
    if hashlib.sha256(zpath.read_bytes()).hexdigest()!=ZIP_SHA256:
        raise ValueError('Unexpected ZIP, use the pinned source listed in BPI_INVOICE.md.')
    groups=defaultdict(lambda:defaultdict(list))
    docs=set()
    acts=Counter()
    blocked=set()
    with zipfile.ZipFile(zpath) as z:
        name='BPI_Challenge_2019.csv'
        with z.open(name) as src:
            h=hashlib.sha256()
            for part in iter(lambda:src.read(1024*1024),b''):
                h.update(part)
            assert h.hexdigest()==CSV_SHA256
        with z.open(name) as src:
            # Latin-1 decodes the byte-valued free text losslessly. Used keys are ASCII.
            events=csv.reader(io.TextIOWrapper(src,encoding='latin-1',newline=''))
            header=next(events)
            assert [header[k] for k in (0,5,14,15,17,19,20,21)]==[
                'eventID ','case Purchasing Document','case Item','case concept:name','event User',
                'event concept:name','event Cumulative net worth (EUR)','event time:timestamp']
            for row in events:
                assert len(row)==22
                key,activity=row[15],row[19]
                assert key==row[5]+'_'+row[14]
                docs.add(row[5])
                acts[activity]+=1
                group=groups[key]
                if activity in EXCLUDE:
                    blocked.add(key)
                if activity in (IR,CL,GR,RP):
                    group[activity].append((stamp(row[21]),Decimal(row[20]),
                                            row[17].split('_')[0],int(row[0])))
    assert (sum(acts.values()),len(groups),len(docs),len(acts))==(1595923,251734,76349,42)
    meta={'events':sum(acts.values()),'activities':len(acts),'items':len(groups),'orders':len(docs),
          'invoice_receipts':acts[IR],'clearings':acts[CL],'goods_receipts':acts[GR]}
    return groups,blocked,meta

def select(groups,blocked):
    pairs=[]
    records=Counter()
    auto=Counter()
    for key,g in groups.items():
        invoices=sorted(g.get(IR,()))
        clear=sorted(g.get(CL,()))
        if len(invoices)==1 and invoices[0][2]=='batch':
            auto['one_batch_receipt']+=1
            t,v,_,_=invoices[0]
            if key not in blocked:
                auto['without_adjustments']+=1
                if len(clear)==1 and t<clear[0][0] and v==clear[0][1] and v>0:
                    auto['paired']+=1
                    auto['human_coded_clearing']+=int(clear[0][2]=='user')
                    auto['human_coded_intervening_block_removal']+=int(
                        any(t<ts<clear[0][0] and value==v and actor=='user'
                            for ts,value,actor,_ in g.get(RP,())))
        if key in blocked:
            continue
        records['without_adjustments']+=1
        if len(invoices)!=2 or len(clear)!=2:
            continue
        records['two_receipts_two_clearings']+=1
        events=invoices+clear
        if len(set(e[1] for e in events))!=1 or events[0][1]<=0:
            continue
        records['common_positive_value']+=1
        if any(r[0]>c[0] for r,c in zip(invoices,clear)):
            continue
        records['feasible_timestamps']+=1
        if len({e[0][0] for e in events})!=4:
            continue
        records['four_distinct_dates']+=1
        assert len({e[3] for e in events})==4
        goods=sorted(g.get(GR,()))
        gr_ok=len(goods)==2 and all(a[1]==events[0][1] and a[0]<=b[0] for a,b in zip(goods,clear))
        early=gr_ok and goods[1][0][0]<invoices[0][0][0]
        pairs.append((key,tuple(e[0][0] for e in invoices),tuple(e[0][0] for e in clear),gr_ok,early))
    return sorted(pairs),dict(records),dict(auto)

def bounds(pairs,t):
    out=Counter()
    reachable=1
    for _,r,c,_,_ in pairs:
        # Enumerate every chronological bijection. An item contributes one or two.
        possible=[sum(0<=b-a<=t for a,b in zip(u,c)) for u in permutations(r)
                  if all(a<b for a,b in zip(u,c))]
        assert len(possible) in (1,2)
        lo,hi=min(possible),max(possible)
        assert hi-lo in (0,1)
        # Independent construction by choosing the oldest or newest available
        # receipt when each clearing is encountered.
        assigned=[]
        for newest in (False,True):
            pool=list(r)
            count=0
            for b in c:
                available=[v for v in pool if v<b]
                chosen=max(available) if newest else min(available)
                pool.remove(chosen)
                count+=int(b-chosen<=t)
            assigned.append(count)
        assert sorted(set(assigned))==sorted(set(possible))
        reachable=(reachable<<lo)|(reachable<<hi)
        out.update(dict(items=1,receipts=2,link_checks=len(possible)-1,count_checks=hi-lo,
                        all_within_disputed=int(hi==2 and lo<2),minimum=lo,maximum=hi,
                        oldest_first=assigned[0],newest_first=assigned[1]))
    # Verify every integer between the reported endpoints is attainable.
    assert reachable==((1<<(out['maximum']-out['minimum']+1))-1)<<out['minimum']
    assert out['count_checks']==out['maximum']-out['minimum']
    return dict(out)

def analyze(path):
    groups,blocked,meta=load(path)
    pairs,flow,auto=select(groups,blocked)
    result={'source':meta,'items_retained_in_sequence':flow,'automated_single_receipts':auto}
    primary=bounds(pairs,30)
    assert tuple(primary[k] for k in ('items','receipts','link_checks','count_checks','minimum',
                       'maximum','oldest_first','newest_first'))==(1022,2044,603,173,972,1145,1010,1107)
    result['calendar_days']={str(t):bounds(pairs,t) for t in (7,14,21,28,30,31,45,60,90)}
    result['half_threshold']={'required':len(pairs),'high_replies_prove':len(pairs)-primary['minimum'],
                            'low_replies_refute':primary['maximum']-len(pairs)+1}
    one={}
    for row in pairs:
        one.setdefault(row[0].split('_')[0],row)
    result['one_item_per_order']=bounds(list(one.values()),30)
    result['matching_goods_receipts']=bounds([q for q in pairs if q[3]],30)
    result['both_goods_receipts_before_first_invoice']=bounds([q for q in pairs if q[4]],30)
    return result

def main():
    if not __debug__:
        raise SystemExit('Python assertions must be enabled.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',nargs='?',type=Path)
    parser.add_argument('--fetch',action='store_true')
    args=parser.parse_args()
    if bool(args.archive)==args.fetch:
        parser.error('Supply one local ZIP or --fetch.')
    with tempfile.TemporaryDirectory() as temp:
        path=args.archive
        if args.fetch:
            path=Path(temp)/'bpi2019.zip'
            with urllib.request.urlopen(MIRROR,timeout=180) as stream:
                path.write_bytes(stream.read())
        result=analyze(path)
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=='__main__':
    main()
