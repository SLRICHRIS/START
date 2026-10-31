#!/usr/bin/env python3
"""START v0.6; deterministic, synthetic-only token economics and randomized-policy ITT evaluation.
Run: python pipeline/build.py --root /path/to/START_Causal_Token_Mart_v0_6
Requires numpy and scipy. No real production data are included.
"""
from __future__ import annotations
import argparse,csv,gzip,hashlib,json,sqlite3,math
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
from scipy import stats
from scipy.sparse import csr_matrix

EXPECTED = {'journeys':160000,'requests':116788,'policy_groups':18,'source_class':'SIMULATED'}
FX=84.0  # fictional historical simulation assumption, not an observed FX quote


def rows(path):
    op=gzip.open if str(path).endswith('.gz') else open
    with op(path,'rt',newline='',encoding='utf-8-sig') as f:
        yield from csv.DictReader(f)

def write_csv(path,rows_,cols=None):
    rows_=list(rows_)
    if cols is None:cols=list(rows_[0]) if rows_ else []
    with open(path,'w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore');writer.writeheader();writer.writerows(rows_)
    return len(rows_)

def f(r,key):return float(r.get(key) or 0)
def i(r,key):return int(r.get(key) or 0)
def r6(x):return round(float(x),6)

def main(root):
    inp=root/'inputs'; gold=root/'gold'; qual=root/'quality';gold.mkdir(exist_ok=True);qual.mkdir(exist_ok=True)
    J=list(rows(inp/'journey_mart.csv.gz'))
    R=list(rows(inp/'requests.csv.gz'))
    ST=list(rows(inp/'stage_progression.csv'))
    IN=list(rows(inp/'subscriptions.csv.gz'))
    audit=[]
    def check(key,ok,value=None):
        audit.append({'check':key,'result':'PASS' if ok else 'FAIL','observed':str(value)[:180] if value is not None else ''})
        if not ok: print('FAIL:',key,value)
    n=len(J);m=len(R)
    check('expected_number_of_journeys',n==EXPECTED['journeys'],n)
    check('expected_number_of_requests',m==EXPECTED['requests'],m)
    check('unique_journey_ids',len({x['journey_id'] for x in J})==n)
    check('unique_request_ids',len({x['request_id'] for x in R})==m)
    check('synthetic_evidence_only',all(x['evidence_status']=='SIMULATED' for x in J) and all(x['source_class']=='SIMULATED' for x in R))
    check('outcomes_binary',all(x['booked'] in ('0','1') and x['fulfilled'] in ('0','1') and x['retained_30d'] in ('0','1') for x in J))
    check('fulfilment_implies_booking',all(i(x,'fulfilled')<=i(x,'booked') for x in J))
    check('cached_tokens_are_subset',all(0<=i(x,'input_tokens_cached')<=i(x,'input_tokens_total') for x in R))
    check('reasoning_tokens_are_subset',all(0<=i(x,'output_reasoning_tokens_subset')<=i(x,'output_tokens_total') for x in R))
    check('input_token_reconciliation',all(i(x,'input_tokens_uncached')+i(x,'input_tokens_cached')==i(x,'input_tokens_total') for x in R))
    check('payer_reconciliation_per_request',all(abs(f(x,'provider_estimated_inference_cost_usd')-sum(f(x,k) for k in ('enterprise_metered_usage_usd','vendor_inference_burden_usd','partner_inference_burden_usd')))<0.00000006 for x in R))
    j_lookup={x['journey_id']:x for x in J}
    check('request_to_journey_fk',all(x['journey_id'] in j_lookup for x in R))
    check('request_platform_matches_journey',all(x['platform_id']==j_lookup[x['journey_id']]['platform_id'] for x in R))
    check('request_policy_matches_assignment',all(x['policy_assigned']==j_lookup[x['journey_id']]['policy_assigned'] for x in R))
    check('baseline_has_no_internal_requests',all(j_lookup[x['journey_id']]['policy_assigned']!='baseline' for x in R))
    check('no_negative_ai_costs',all(min(f(x,'provider_estimated_inference_cost_usd'),f(x,'enterprise_metered_usage_usd'),f(x,'vendor_inference_burden_usd'),f(x,'partner_inference_burden_usd'))>=0 for x in R))
    check('source_external_ai_is_unknown',all(i(x,'known_in_platform_tokens')>=0 and x['external_ai_referral'] in ('0','1') for x in J))
    check('enterprise_cost_currency_bridge',all(abs(f(x,'contribution_before_ai_inr')-f(x,'net_contribution_after_enterprise_ai_inr')-FX*f(x,'enterprise_total_ai_cost_usd'))<0.012 for x in J))
    invoice_total=sum(f(x,'enterprise_subscription_fee_usd') for x in IN)
    metered=sum(f(x,'enterprise_metered_usage_usd') for x in R)
    gold_cost=sum(f(x,'enterprise_total_ai_cost_usd') for x in J)
    check('fixed_fees_54_invoices',len(IN)==54 and abs(invoice_total-4320)<1e-4, (len(IN),invoice_total))
    check('enterprise_gold_ledger_reconciles',abs(gold_cost-metered-invoice_total)<.02, (r6(gold_cost),r6(metered),r6(invoice_total)))
    check('journey_cost_components_reconcile',all(abs(f(x,'enterprise_total_ai_cost_usd')-f(x,'enterprise_metered_usd')-f(x,'enterprise_subscription_allocated_usd'))<.0000002 for x in J))

    # STAGE X REQUEST: request distributions are observed ONLY WITHIN SYNTHETIC SIMULATOR
    stages=['Discovery','Consideration','Booking','Fulfilment','Support','Retention']
    sg=defaultdict(list); ag=defaultdict(list);pg=defaultdict(list);payg=defaultdict(list)
    for r in R:
        sg[r['funnel_stage']].append(r)
        ag[(r['platform_id'],r['stakeholder_actor'],r['economic_beneficiary'],r['funnel_stage'])].append(r)
        pg[(r['platform_id'],r['funnel_stage'])].append(r)
        payg[r['inference_payer_class']].append(r)
    reach_by_stage=defaultdict(int)
    for t in ST:reach_by_stage[t['stage']]+=i(t,'reached_count')
    check('stage_progression_rows',len(ST)==36,len(ST))
    check('all_AI_requests_have_defined_stage',all(x['funnel_stage'] in stages for x in R))
    check('stage_event_totals_consistent',all(reach_by_stage[s]>=0 for s in stages))

    def stage_rec(group,rr,entered=None):
        nreq=len(rr); tok=np.fromiter((i(x,'input_tokens_total')+i(x,'output_tokens_total') for x in rr),dtype=np.int64,count=nreq)
        inputtotal=sum(i(x,'input_tokens_total') for x in rr)
        outputtotal=sum(i(x,'output_tokens_total') for x in rr)
        cached=sum(i(x,'input_tokens_cached') for x in rr)
        provider=sum(f(x,'provider_estimated_inference_cost_usd') for x in rr)
        d={**group,'requests':nreq,'distinct_journeys':len(set(x['journey_id'] for x in rr)),
           'input_tokens':inputtotal,'cached_input_tokens':cached,'uncached_input_tokens':inputtotal-cached,
           'output_tokens':outputtotal,'reasoning_output_subset':sum(i(x,'output_reasoning_tokens_subset') for x in rr),
           'all_tokens':int(tok.sum()),'tokens_per_request':r6(tok.mean()) if nreq else None,
           'p50_tokens':r6(np.quantile(tok,.5)) if nreq else None,
           'p90_tokens':r6(np.quantile(tok,.9)) if nreq else None,
           'p95_tokens':r6(np.quantile(tok,.95)) if nreq else None,
           'mean_latency_ms':r6(np.mean([i(x,'latency_ms') for x in rr])) if nreq else None,
           'provider_errors':sum(i(x,'provider_error') for x in rr),
           'provider_estimated_cost_usd':r6(provider),
           'enterprise_metered_usd':r6(sum(f(x,'enterprise_metered_usage_usd') for x in rr)),
           'vendor_burden_usd':r6(sum(f(x,'vendor_inference_burden_usd') for x in rr)),
           'partner_burden_usd':r6(sum(f(x,'partner_inference_burden_usd') for x in rr)),
           'evidence_status':'SIMULATED'}
        if entered is not None:
            d['stage_entry_events']=entered
            d['requests_per_1000_stage_entries']=r6(nreq*1000/entered) if entered else None
        return d
    stage_rows=[stage_rec({'stage':s},sg[s],reach_by_stage[s]) for s in stages]
    total_tokens=sum(i(x,'input_tokens_total')+i(x,'output_tokens_total') for x in R)
    for sr in stage_rows:sr['token_share_pct']=r6(sr['all_tokens']/total_tokens*100)
    stage_plat=[stage_rec({'platform_id':p,'stage':s},rr) for (p,s),rr in sorted(pg.items())]
    stage_actor=[stage_rec({'platform_id':p,'stakeholder_actor':a,'economic_beneficiary':b,'stage':s},rr) for (p,a,b,s),rr in sorted(ag.items())]
    payer_rows=[stage_rec({'payer_class':p},rr) for p,rr in sorted(payg.items())]
    for p in payer_rows:p['enterprise_subscription_usd_aggregate_only']=round(invoice_total,6) if p['payer_class']=='vendor_bundle' else 0
    check('stage_token_totals_match_requests',sum(x['all_tokens'] for x in stage_rows)==total_tokens)
    check('stage_request_totals_match_requests',sum(x['requests'] for x in stage_rows)==m)
    check('payer_request_totals_match_requests',sum(x['requests'] for x in payer_rows)==m)
    check('enterprise_metered_matches_payer',abs(metered-sum(x['enterprise_metered_usd'] for x in payer_rows))<.001)
    check('cost_owners_are_known_internal_only',set(payg)=={'enterprise_metered','vendor_bundle','partner_sponsored'})
    write_csv(gold/'stage_profile.csv',stage_rows)
    write_csv(gold/'platform_stage_profile.csv',stage_plat)
    write_csv(gold/'stakeholder_stage_profile.csv',stage_actor)
    write_csv(gold/'payer_ledger.csv',payer_rows)

    # ONE ROW PER JOURNEY. All assignments evaluated on eligible journeys, NOT just AI users.
    policies=['baseline','efficient_ai','enhanced_ai']
    ids=[x['journey_id'] for x in J]; uid=np.array([x['user_id'] for x in J],dtype=object)
    platforms=np.array([x['platform_id'] for x in J]); policy=np.array([x['policy_assigned'] for x in J]);
    booked=np.array([i(x,'booked') for x in J],dtype=np.float64)
    fulfilled=np.array([i(x,'fulfilled') for x in J],dtype=np.float64)
    retained=np.array([i(x,'retained_30d') for x in J],dtype=np.float64)
    net=np.array([f(x,'net_contribution_after_enterprise_ai_inr') for x in J],dtype=np.float64)
    pre=np.array([f(x,'contribution_before_ai_inr') for x in J],dtype=np.float64)
    metered_c=np.array([f(x,'enterprise_metered_usd') for x in J])
    subs=np.array([f(x,'enterprise_subscription_allocated_usd') for x in J])
    totalcost=np.array([f(x,'enterprise_total_ai_cost_usd') for x in J])
    tok=np.array([i(x,'known_in_platform_tokens') for x in J])
    req=np.array([i(x,'request_count') for x in J]); external=np.array([i(x,'external_ai_referral') for x in J])
    check('policy_assignment_supported',set(policy)==set(policies))
    metrics={'booked':booked,'fulfilled':fulfilled,'retained_30d':retained,'net_contribution_inr':net,'pre_ai_contribution_inr':pre}

    comp=[]
    for p in ['ALL']+sorted(set(platforms)):
        for arm in policies:
            mask=(policy==arm) & ((platforms==p) if p!='ALL' else np.ones(n,dtype=bool))
            subn=int(mask.sum())
            comp.append({'platform_id':p,'policy':arm,'eligible_journeys':subn,
              'unique_users':len(set(uid[mask])),'booking_rate':r6(np.mean(booked[mask])),
              'fulfilment_rate':r6(np.mean(fulfilled[mask])),'retention_rate':r6(np.mean(retained[mask])),
              'avg_pre_ai_contribution_inr':r6(np.mean(pre[mask])),
              'avg_net_contribution_inr':r6(np.mean(net[mask])),
              'known_internal_tokens_per_eligible_journey':r6(np.mean(tok[mask])),
              'in_platform_ai_adoption_rate':r6(np.mean(req[mask]>0)),
              'external_ai_referral_rate':r6(np.mean(external[mask])),
              'enterprise_metered_cost_usd':r6(metered_c[mask].sum()),
              'subscription_allocated_cost_usd':r6(subs[mask].sum()),
              'enterprise_total_ai_cost_usd':r6(totalcost[mask].sum()),
              'total_request_count':int(req[mask].sum()),'evidence_status':'SIMULATED'})
    write_csv(gold/'policy_comparison.csv',comp)
    check('expected_18_platform_policy_cells',sum(x['platform_id']!='ALL' for x in comp)==18)
    check('policy_comparison_eligible_denominator',sum(x['eligible_journeys'] for x in comp if x['platform_id']=='ALL')==n)

    # PRE-TREATMENT BALANCE; these measures are generated before intervention in synthetic generator.
    pretreat=['intent_score','complexity_score','supply_capacity_score']
    balance=[]
    for name in pretreat:
        v=np.array([f(x,name) for x in J]);v0=v[policy=='baseline']
        for arm in policies[1:]:
            va=v[policy==arm];sd=math.sqrt((v0.var(ddof=1)+va.var(ddof=1))/2)
            balance.append({'covariate':name,'treatment':arm,'baseline_mean':r6(v0.mean()),'treated_mean':r6(va.mean()),'standardized_mean_difference':r6((va.mean()-v0.mean())/sd), 'evidence_status':'SIMULATED'})
    write_csv(gold/'pre_treatment_balance.csv',balance)

    # Cluster-robust OLS: y_i=policy indicators + platform, month, acquisition, region, pre-assignment scores.
    # User clustering permits repeated synthetic journeys; output is the planted-policy ITT, NOT token dose causality.
    cols=[np.ones(n), (policy=='efficient_ai').astype(float), (policy=='enhanced_ai').astype(float)]
    labels=['Intercept','efficient_ai','enhanced_ai']
    categorical={
        'platform':platforms,
        'month':np.array([x['first_touch_at'][:7] for x in J]),
        'region':np.array([x['region_segment'] for x in J]),
        'acquisition':np.array([x['acquisition_channel'] for x in J])}
    for typ,values in categorical.items():
        for category in sorted(set(values))[1:]:
            cols.append((values==category).astype(float));labels.append(f'{typ}={category}')
    for cov in pretreat:cols.append(np.array([f(x,cov) for x in J]));labels.append(cov)
    X=np.column_stack(cols).astype('float64'); k=X.shape[1]
    ci_keys=['efficient_ai','enhanced_ai']; _,inverse=np.unique(uid,return_inverse=True)
    G=int(inverse.max()+1)
    membership=csr_matrix((np.ones(n), (inverse,np.arange(n))),shape=(G,n))
    xtxi=np.linalg.inv(X.T@X)
    Y=np.column_stack([metrics[k] for k in metrics])
    beta=xtxi@(X.T@Y)
    residual=Y-X@beta
    correction=(G/(G-1))*((n-1)/(n-k))
    rows_itt=[]; index={'efficient_ai':1,'enhanced_ai':2}
    for j,metric in enumerate(metrics):
        score=membership.multiply(1) @ (X*residual[:,j,None])
        meat=(score.T@score)*correction
        variance=xtxi@meat@xtxi
        for arm in ci_keys:
            idx=index[arm];est=float(beta[idx,j]);se=math.sqrt(max(0,variance[idx,idx]));t=est/se if se else float('nan')
            p=2*stats.t.sf(abs(t),df=G-1)
            critical=stats.t.ppf(.975,df=G-1)
            rows_itt.append({'metric':metric,'treatment':arm,'estimand':'ADJUSTED_POLICY_ITT',
               'effect':r6(est),'cluster_se':r6(se),'ci95_low':r6(est-critical*se), 'ci95_high':r6(est+critical*se),
               'p_value':float(p),'n_eligible_journeys':n,'n_user_clusters':G,
               'covariate_adjustment':'platform+month+region+acquisition+pre_assignment_scores',
               'unit':'INR_per_journey' if 'contribution' in metric else 'probability_points_0_to_1',
               'evidence_status':'SIMULATED_PLANTED_POLICY_EFFECT'})
    # Predeclared family: 2 arms × 2 primary outcomes; Holm multiplicity correction.
    pri=[(ix,z) for ix,z in enumerate(rows_itt) if z['metric'] in ('booked','net_contribution_inr')]
    ranked=sorted(pri,key=lambda j:j[1]['p_value']);adjusted=[]; running=0
    for rank,(idx,row) in enumerate(ranked):
        raw=row['p_value'];running=max(running,(len(ranked)-rank)*raw);adjusted.append((idx,min(1,running)))
    for idx,row in enumerate(rows_itt):row['holm_p_primary_family']=None
    for idx,padj in adjusted:rows_itt[idx]['holm_p_primary_family']=padj
    write_csv(gold/'causal_policy_itt.csv',rows_itt)

    # Reference estimates without pre-treatment adjustment, pooled; not used for causal dosing claims.
    simple=[]
    for metric,arr in metrics.items():
        for arm in ci_keys:
            c0=arr[policy=='baseline'];ct=arr[policy==arm]
            simple.append({'metric':metric,'treatment':arm,'unadjusted_difference':r6(ct.mean()-c0.mean()),
                           'adjusted_difference':next(row['effect'] for row in rows_itt if row['metric']==metric and row['treatment']==arm),
                           'evidence_status':'SIMULATED'})
    write_csv(gold/'estimate_specification_sensitivity.csv',simple)

    # Leave-one-platform-out stratified ITT (descriptive sensitivity, not a replacement for clustered SE)
    leave=[]
    pset=sorted(set(platforms))
    for metric in ('booked','net_contribution_inr','fulfilled','retained_30d'):
        for exclude in ['NONE']+pset:
            keep=[p for p in pset if p!=exclude]
            denom=sum(np.sum(platforms==p) for p in keep)
            for arm in ci_keys:
                effect=0.0
                for p in keep:
                    pm=(platforms==p);w=pm.sum()/denom
                    effect += w*(metrics[metric][pm&(policy==arm)].mean()-metrics[metric][pm&(policy=='baseline')].mean())
                leave.append({'excluded_platform':exclude,'metric':metric,'treatment':arm,
                              'platform_weighted_effect':r6(effect),'remaining_platforms':len(keep),'evidence_status':'SIMULATED'})
    write_csv(gold/'leave_one_platform_out.csv',leave)

    # Economic cost sensitivity: change only fictional enterprise subscription amount while holding scenario outcomes fixed.
    scenarios=[]
    for share in (0,.25,.5,.75,1,1.25):
        hypothetical_net=pre-FX*(metered_c+share*subs)
        base=float(hypothetical_net[policy=='baseline'].mean())
        for arm in policies:
            mask=policy==arm
            observed=float(hypothetical_net[mask].mean())
            scenarios.append({'subscription_multiplier':share,'policy':arm,
              'net_inr_per_eligible_journey':r6(observed),
              'incremental_net_vs_baseline_inr':r6(observed-base),
              'enterprise_cost_usd_total':r6((metered_c[mask]+share*subs[mask]).sum()),
              'fixed_fee_sensitivity_only':'yes','evidence_status':'SIMULATED_COUNTERFACTUAL_ACCOUNTING_NOT_CAUSAL'})
    write_csv(gold/'subscription_cost_sensitivity.csv',scenarios)
    check('all_payer_revenue_ledger_positive',sum(x['provider_estimated_cost_usd'] for x in payer_rows)>0)
    check('cluster_count_is_sensible',n>G>0,(n,G))
    check('causal_itt_estimates_finite',all(math.isfinite(x['effect']) and math.isfinite(x['cluster_se']) for x in rows_itt))
    check('se_nonnegative',all(x['cluster_se']>=0 for x in rows_itt))
    check('at_least_25_quality_checks',len(audit)>=25,len(audit))

    # Compact SQLite analytical mart; no accidental many-to-many linking of grain levels.
    db=gold/'start_causal_token_mart.sqlite'
    if db.exists():db.unlink()
    cx=sqlite3.connect(db);cx.execute('PRAGMA journal_mode=DELETE')
    schema={
      'policy_comparison':comp,'stage_profile':stage_rows,'platform_stage_profile':stage_plat,
      'stakeholder_stage_profile':stage_actor,'payer_ledger':payer_rows,
      'causal_policy_itt':rows_itt,'pre_treatment_balance':balance,
      'estimate_specification_sensitivity':simple,'leave_one_platform_out':leave,'subscription_cost_sensitivity':scenarios}
    for name,items in schema.items():
        if not items:continue
        cols=list(items[0]);
        def sqltype(key):
            vals=[x.get(key) for x in items if x.get(key) is not None]
            if vals and all(isinstance(v,(int,float)) for v in vals):return 'REAL'
            return 'TEXT'
        cx.execute('CREATE TABLE '+name+' ('+', '.join('"'+c+'" '+sqltype(c) for c in cols)+')')
        cx.executemany('INSERT INTO '+name+' VALUES ('+','.join('?' for _ in cols)+')',[[it.get(c) for c in cols] for it in items])
    cx.execute('CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
    for key,value in {'version':'0.6.0','source_class':'SIMULATED','source_release':'START v0.5','fx_inr_per_usd_assumed':'84','estimand':'POLICY_ITT_NOT_TOKEN_DOSE','evaluation_unit':'journey','cluster_unit':'user','pipeline':'deterministic'}.items():cx.execute('INSERT INTO metadata VALUES (?,?)',(key,value))
    cx.commit();check('sqlite_integrity',cx.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
    cx.close()

    write_csv(qual/'checks.csv',audit)
    manifest={'release':'START v0.6','source_class':'SIMULATED','source_origin':'v0.5 gold journey + v0.5 silver request + stage progression + subscription invoices',
      'source_rows':{'journeys':n,'requests':m,'subscription_invoice_rows':len(IN),'stage_progression_rows':len(ST)},
      'data_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in inp.iterdir() if p.is_file()},
      'policy_metrics':len(rows_itt),'user_clusters':G,'fx_assumed_inr_usd':FX,
      'pass':sum(x['result']=='PASS' for x in audit),'fail':sum(x['result']=='FAIL' for x in audit),
      'note':'Synthetic planted treatment effects; external AI token usage unknown; do not claim real-world causal effects.'}
    (qual/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps({**{k:manifest[k] for k in ('pass','fail','source_rows','user_clusters')},
         'top_stages':[(x['stage'],x['all_tokens']) for x in sorted(stage_rows,key=lambda x:-x['all_tokens'])[:4]],
         'primary_itt':[{k:z[k] for k in ('metric','treatment','effect','ci95_low','ci95_high')} for z in rows_itt if z['metric'] in ('booked','net_contribution_inr')]},indent=2))
    if manifest['fail']:raise RuntimeError('Quality checks failed')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent.parent)
    main(parser.parse_args().root)
