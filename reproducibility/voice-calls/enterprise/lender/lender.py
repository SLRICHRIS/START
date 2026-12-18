"""Reproduce the same-lender BPI 2012 and BPI 2017 workflow comparison."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import gzip
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import urllib.request
import xml.etree.ElementTree as ET

BASE=('https://raw.githubusercontent.com/ERamaM/ProcessMiningDatasets/'
      'b6f4acbca242b036c21384835922a4a931974937/XES/')
SOURCES={
  '2012':('BPI_Challenge_2012.xes.gz','5cd9cc16b9bcb20bd4aae45666a5d87479ddbf47e6371618b6ad217174cecdf3',
          '10.4121/uuid:3926db30-f712-4394-aebc-75976070e91f',
          ('W_Nabellen offertes','W_Nabellen incomplete dossiers')),
  '2017':('BPI_2017.xes.gz','183c5e5189282779c811c78c33ff936351b3dd201165d612211fc220936f8249',
          '10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b',
          ('W_Call after offers','W_Call incomplete files'))}
COUNTS={'2012':(13087,262200,2243,2243,2243,1865,1865,15754,3473),
        '2017':(31509,1202267,17228,17228,1989,14826,4259,83697,29875)}


def read(source,year):
    _,digest,doi,tasks=SOURCES[year]
    if hashlib.sha256(source).hexdigest()!=digest:
        raise ValueError('Expected the pinned BPI '+year+' gzip file')
    with gzip.open(io.BytesIO(source),'rb') as stream:
        meta={}
        for _,node in ET.iterparse(stream,events=['end']):
            key=node.get('key','')
            if key.startswith('meta_3TU:'):
                meta[key]=node.get('value')
            if node.tag.split('}')[-1]!='trace':
                continue
            assert meta['meta_3TU:doi'].removeprefix('doi:')==doi
            assert meta['meta_3TU:log_type']=='Real-life'
            case=next(f.get('value') for f in node if f.get('key')=='concept:name')
            events=[]
            count=0
            for item in node.findall('{*}event'):
                count+=1
                values={f.get('key'):f.get('value') for f in item}
                name=values['concept:name']
                if name not in tasks and name.lower()!='o_accepted':
                    continue
                t=datetime.fromisoformat(values['time:timestamp'].replace('Z','+00:00'))
                assert t.tzinfo is not None
                events.append((name.lower(),values['lifecycle:transition'].lower(),t))
            yield case,count,events
            node.clear()


def run(source,year):
    db=sqlite3.connect(':memory:')
    db.execute('CREATE TABLE ev (app INTEGER, task TEXT, state TEXT, ms INTEGER)')
    seen=set()
    total=0
    transitions=Counter()
    before=Counter()
    cohort=Counter()
    variants={'start_or_resume':{'start','resume'},'start':{'start'},'complete':{'complete'}}
    results={key:Counter() for key in variants}
    for case,count,events in read(source,year):
        assert case and case not in seen
        seen.add(case)
        total+=count
        db.executemany('INSERT INTO ev VALUES (?,?,?,?)',
                       [(len(seen),n,v,round(t.timestamp()*1000)) for n,v,t in events])
        accepted=[t for n,v,t in events if n=='o_accepted' and v=='complete']
        assert len(accepted)<=1
        transitions.update(v for n,v,t in events if n!='o_accepted')
        if not accepted:
            continue
        cohort['accepted']+=1
        cutoff=accepted[0]
        early=[(n,v,t) for n,v,t in events if n!='o_accepted' and t<cutoff]
        before.update(v for n,v,t in early)
        for key,states in variants.items():
            groups=defaultdict(list)
            for n,v,t in early:
                if v in states:
                    groups[n].append(t)
            spans=[max(g)-min(g) for g in groups.values()]
            r=results[key]
            r['applications']+=int(bool(groups))
            r['events']+=sum(map(len,groups.values()))
            r['application_task_groups']+=len(groups)
            r['applications_repeating_type']+=int(any(len(g)>1 for g in groups.values()))
            r['applications_over_24h']+=int(any(d>timedelta(hours=24) for d in spans))
            r['applications_over_48h']+=int(any(d>timedelta(hours=48) for d in spans))
    a=cohort['accepted']
    # Verify the operational definitions with an independent SQL aggregation
    # on all selected events, rebuilding the endpoint join and window.
    db.execute('CREATE INDEX e_index ON ev(app, task, state)')
    assert db.execute("SELECT count(DISTINCT app) FROM ev WHERE task='o_accepted' AND state='complete'").fetchone()[0]==a
    for key,states in variants.items():
        r=results[key]
        template=','.join('?' for _ in states)
        sql="""WITH accepted AS (SELECT app,ms AS cutoff FROM ev WHERE task='o_accepted' AND state='complete'),
        groups AS (SELECT app,task,count(*) AS n,max(ms)-min(ms) AS span FROM ev JOIN accepted USING(app)
                 WHERE ms<cutoff AND task<>'o_accepted' AND state IN ("""+template+""")
                 GROUP BY app,task)
        SELECT count(DISTINCT app),sum(n),count(*),
               count(DISTINCT CASE WHEN n>1 THEN app END),
               count(DISTINCT CASE WHEN span>86400000 THEN app END),
               count(DISTINCT CASE WHEN span>172800000 THEN app END) FROM groups"""
        values=db.execute(sql,tuple(sorted(states))).fetchone()
        assert tuple(r.values())==values,(key,r,values)
        r['applications_missing']=a-r['applications']
        r['missing_pct']=round(100*r['applications_missing']/a,4)
        r['events_omitted_if_last_per_application_task']=r['events']-r['application_task_groups']
    db.close()
    joint=results['start_or_resume']
    assert (len(seen),total,a,results['start']['applications'],results['complete']['applications'],
            joint['applications_over_24h'],results['start']['applications_over_24h'],
            joint['events'],joint['application_task_groups'])==COUNTS[year]
    return dict(doi=SOURCES[year][2],sha256=SOURCES[year][1],applications=len(seen),
                events=total,accepted_applications=a,phone_workflow_all_transitions=transitions,
                phone_workflow_pre_acceptance_transitions=before,pre_acceptance=results)


def main():
    if not __debug__:raise SystemExit('Enable Python assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--data',type=Path,help='Folder containing the two original XES gzip files')
    mode.add_argument('--fetch',action='store_true',help='Read from pinned public mirrors')
    args=p.parse_args()
    output={}
    for year,(name,*_) in SOURCES.items():
        if args.fetch:
            with urllib.request.urlopen(BASE+name,timeout=180) as response:
                data=response.read()
        else:
            data=(args.data/name).read_bytes()
        output[year]=run(data,year)
    print(json.dumps(output,indent=2,sort_keys=True))


if __name__=='__main__':
    main()
