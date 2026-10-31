#!/usr/bin/env python3
"""Create artifact_tool-only Excel workbook for START v0.6."""
from pathlib import Path
import csv
from artifact_tool import Workbook,SpreadsheetFile
ROOT=Path(__file__).resolve().parent.parent;G=ROOT/'gold';Q=ROOT/'quality';OUT=ROOT/'dashboard/START_v0_6_Causal_Token_Economics.xlsx'
wb=Workbook.create()
NAVY='#18344B';TEAL='#0F766E';SOFT='#EAF2F3';GREY='#5B6875';WHITE='#FFFFFF';ORANGE='#AE6A24';INK='#203343'

def read(name):
 with open(G/name,newline='',encoding='utf-8') as f:return list(csv.DictReader(f))

def sheet(name,headers,items,widths=None):
 sh=wb.worksheets.add(name); n=len(headers)
 sh.merge_cells(f'A1:{letter(n)}1'); sh.get_range('A1').values=[[name+'  |  START v0.6']]
 sh.get_range(f'A1:{letter(n)}1').format={'fill':NAVY,'font':{'bold':True,'color':WHITE,'size':15},'row_height':28}
 sh.merge_cells(f'A2:{letter(n)}2');sh.get_range('A2').values=[['SYNTHETIC RESEARCH TESTBED  •  No observations from actual commercial AI billing']]
 sh.get_range(f'A2:{letter(n)}2').format={'fill':SOFT,'font':{'color':GREY,'size':10},'row_height':24}
 sh.get_range_by_indexes(3,0,1,n).values=[headers]
 sh.get_range_by_indexes(3,0,1,n).format={'fill':TEAL,'font':{'bold':True,'color':WHITE},'row_height':28,'wrap_text':True}
 if items:sh.get_range_by_indexes(4,0,len(items),n).values=items
 sh.freeze_panes.freeze_rows(4)
 for j,width in enumerate(widths or [16]*n):sh.get_range_by_indexes(0,j,len(items)+5,1).format.column_width=width
 sh.get_range_by_indexes(4,0,len(items),n).format.row_height=19
 return sh

def letter(n):
 s=''
 while n:s=chr(65+(n-1)%26)+s;n=(n-1)//26
 return s

def floatval(x):
 if x in (None,''):return None
 try: return float(x)
 except ValueError:return x

def ints(x):return int(float(x))

stage=read('stage_profile.csv');policy=read('policy_comparison.csv');causal=read('causal_policy_itt.csv');payer=read('payer_ledger.csv');sens=read('subscription_cost_sensitivity.csv');bal=read('pre_treatment_balance.csv');stake=read('stakeholder_stage_profile.csv'); checks=list(csv.DictReader((Q/'checks.csv').open()))
sh_stage=sheet('Stage Tokens',
 ['Funnel Stage','Requests','All Tokens','Share (%)','Tokens / Request','P50 Tokens','P90 Tokens','P95 Tokens','Enterprise Metered ($)','Vendor Inference ($)','Partner Inference ($)','Stage Entry Events','Requests / 1000 Entries','Provider Errors','Mean Latency (ms)','Evidence'],
 [[x['stage'],ints(x['requests']),ints(x['all_tokens']),floatval(x['token_share_pct']),floatval(x['tokens_per_request']),floatval(x['p50_tokens']),floatval(x['p90_tokens']),floatval(x['p95_tokens']),floatval(x['enterprise_metered_usd']),floatval(x['vendor_burden_usd']),floatval(x['partner_burden_usd']),ints(x['stage_entry_events']),floatval(x['requests_per_1000_stage_entries']),ints(x['provider_errors']),floatval(x['mean_latency_ms']),'SIMULATED']for x in stage],
 [17,13,19,12,19,14,14,14,23,22,21,21,24,18,20,17])
sh_stage.get_range('C5:C10').set_number_format('#,##0');sh_stage.get_range('D5:D10').set_number_format('0.00"%"')
sh_stage.get_range('E5:E10').set_number_format('#,##0.0')
sh_stage.get_range('I5:K10').set_number_format('$#,##0.00')

sh_policy=sheet('Policy Results',
 ['Platform','AI Policy','Eligible Journeys','Booking Rate','Fulfilment Rate','30d Retention','Net INR / Journey','Before AI INR','Tokens / Eligible','Internal AI Usage','Metered API USD','Allocated Fees USD','Enterprise Total USD','Referrals Rate','Evidence'],
 [[x['platform_id'],x['policy'],ints(x['eligible_journeys']),floatval(x['booking_rate']),floatval(x['fulfilment_rate']),floatval(x['retention_rate']),floatval(x['avg_net_contribution_inr']),floatval(x['avg_pre_ai_contribution_inr']),floatval(x['known_internal_tokens_per_eligible_journey']),floatval(x['in_platform_ai_adoption_rate']),floatval(x['enterprise_metered_cost_usd']),floatval(x['subscription_allocated_cost_usd']),floatval(x['enterprise_total_ai_cost_usd']),floatval(x['external_ai_referral_rate']),'SIMULATED'] for x in policy],
 [15,20,19,16,18,17,20,17,18,18,20,21,23,18,17])
sh_policy.get_range('D5:F25').set_number_format('0.00%');sh_policy.get_range('J5:J25').set_number_format('0.0%');sh_policy.get_range('N5:N25').set_number_format('0.0%');sh_policy.get_range('G5:H25').set_number_format('₹#,##0.00');sh_policy.get_range('K5:M25').set_number_format('$#,##0.00')

sh_itt=sheet('Causal ITT',
 ['Outcome','Policy','Effect','CI 95% Low','CI 95% High','Cluster SE','p-value','Holm p (primary)','User Clusters','Unit','Evidence'],
 [[x['metric'],x['treatment'],floatval(x['effect']),floatval(x['ci95_low']),floatval(x['ci95_high']),floatval(x['cluster_se']),floatval(x['p_value']),floatval(x['holm_p_primary_family']),ints(x['n_user_clusters']),x['unit'],'SIMULATED / PLANTED']for x in causal],
 [29,18,16,17,17,17,17,20,18,29,24])
sh_itt.get_range('C5:F14').set_number_format('0.0000');sh_itt.get_range('G5:H14').set_number_format('0.00E+00')

sh_payer=sheet('Payer Ledger',
 ['Payer Class','Requests','All Tokens','Provider Cost USD','Enterprise Metered USD','Vendor Burden USD','Partner Burden USD','Enterprise Fixed Fees USD','Note'],
 [[x['payer_class'],ints(x['requests']),ints(x['all_tokens']),floatval(x['provider_estimated_cost_usd']),floatval(x['enterprise_metered_usd']),floatval(x['vendor_burden_usd']),floatval(x['partner_burden_usd']),floatval(x['enterprise_subscription_usd_aggregate_only']),'Subscription separate from provider cost']for x in payer],
 [24,15,19,23,26,22,23,28,42]);sh_payer.get_range('D5:H7').set_number_format('$#,##0.00')

sh_sens=sheet('Cost Sensitivity',
 ['Subscription Multiplier','Policy','Net INR / Journey','Incremental INR vs Baseline','Enterprise USD Total','Type','Evidence'],
 [[floatval(x['subscription_multiplier']),x['policy'],floatval(x['net_inr_per_eligible_journey']),floatval(x['incremental_net_vs_baseline_inr']),floatval(x['enterprise_cost_usd_total']),'Subscription-only sensitivity','SIMULATED']for x in sens],
 [27,21,23,30,27,34,22]);sh_sens.get_range('A5:A22').set_number_format('0%');sh_sens.get_range('C5:D22').set_number_format('₹#,##0.00');sh_sens.get_range('E5:E22').set_number_format('$#,##0.00')

sh_bal=sheet('Balance',
 ['Pre-Assignment Covariate','Treatment','Baseline Mean','Treatment Mean','Standardized Mean Difference','Evidence'],
 [[x['covariate'],x['treatment'],floatval(x['baseline_mean']),floatval(x['treated_mean']),floatval(x['standardized_mean_difference']),'SIMULATED']for x in bal],
 [27,20,18,18,34,20]);sh_bal.get_range('C5:E10').set_number_format('0.0000')

sh_stake=sheet('Stakeholder Stage',
 ['Platform','Initiator','Economic Beneficiary','Stage','Requests','Tokens','Tokens / Request','P95 Tokens','Enterprise Metered USD','Vendor USD','Partner USD','Evidence'],
 [[x['platform_id'],x['stakeholder_actor'],x['economic_beneficiary'],x['stage'],ints(x['requests']),ints(x['all_tokens']),floatval(x['tokens_per_request']),floatval(x['p95_tokens']),floatval(x['enterprise_metered_usd']),floatval(x['vendor_burden_usd']),floatval(x['partner_burden_usd']),'SIMULATED']for x in stake],
 [15,22,24,20,13,20,20,17,25,18,19,19]);sh_stake.get_range_by_indexes(4,8,len(stake),3).set_number_format('$#,##0.00')

sh_q=sheet('Quality', ['Validation Check','Result','Observed'],[[x['check'],x['result'],x['observed']]for x in checks],[45,18,53])

# Overview: formulas depend on tabular sheets; maintain live connection to workbook tabs.
d=wb.worksheets.add('Executive Summary')
d.merge_cells('A1:H1');d.get_range('A1').values=[['START | CAUSAL & TOKEN ECONOMICS']]
d.get_range('A1:H1').format={'fill':NAVY,'font':{'color':WHITE,'bold':True,'size':17},'row_height':34}
d.merge_cells('A2:H2');d.get_range('A2').values=[['v0.6  •  Synthetic research testbed  •  Simulated policy effects, not real enterprise AI costs']]
d.get_range('A2:H2').format={'fill':SOFT,'font':{'color':GREY,'size':11},'row_height':26}
for col,width in zip('ABCDEFGH',[19,21,19,21,19,21,19,21]):d.get_range(f'{col}:{col}').format.column_width=width
for c,title_,formula in [('A','Eligible journeys',"=SUM('Policy Results'!C5:C7)"),('C','API requests',"=SUM('Stage Tokens'!B5:B10)"),('E','Internal tokens',"=SUM('Stage Tokens'!C5:C10)"),('G','Quality checks passed',"=COUNTIF(Quality!B5:B42,\"PASS\")")]:
 d.merge_cells(f'{c}4:{chr(ord(c)+1)}4');d.get_range(f'{c}4').values=[[title_]]
 d.merge_cells(f'{c}5:{chr(ord(c)+1)}5');d.get_range(f'{c}5').formulas=[[formula]]
 d.get_range(f'{c}4:{chr(ord(c)+1)}4').format={'fill':SOFT,'font':{'bold':True,'color':NAVY},'row_height':23}
 d.get_range(f'{c}5:{chr(ord(c)+1)}5').format={'font':{'bold':True,'size':19,'color':TEAL},'row_height':34}

d.merge_cells('A7:H7');d.get_range('A7').values=[['Stage-wise inference consumption  |  input + output tokens, not enterprise revenue']]
d.get_range('A7:H7').format={'fill':NAVY,'font':{'bold':True,'color':WHITE},'row_height':25}
d.get_range('A8:D8').values=[['Stage','All Tokens','Tokens / Request','Token Share']]
d.get_range('A8:D8').format={'fill':TEAL,'font':{'bold':True,'color':WHITE},'row_height':24}
for j in range(6):
 rr=j+9;sr=j+5
 for dst,src in [('A','A'),('B','C'),('C','E'),('D','D')]:d.get_range(f'{dst}{rr}').formulas=[[f"='Stage Tokens'!{src}{sr}"]]
d.get_range('B9:B14').set_number_format('#,##0');d.get_range('C9:C14').set_number_format('#,##0.0');d.get_range('D9:D14').set_number_format('0.0"%"')
d.get_range('A5:H5').set_number_format('#,##0')
try:
 chart=d.charts.add('ColumnClustered',d.get_range('A8:B14'))
 chart.title_text='Simulated token volume by funnel stage'
 chart.has_legend=False
 chart.set_position('E8','H21')
except Exception as exc:
 print('Chart unavailable:',str(exc)[:150])

d.merge_cells('A17:D17');d.get_range('A17').values=[['Causal policy effects | adjusted, user-clustered']]
d.get_range('A17:D17').format={'fill':NAVY,'font':{'bold':True,'color':WHITE},'row_height':25}
d.get_range('A18:D18').values=[['Outcome','Policy','Effect','95% CI (Low, High)']]
d.get_range('A18:D18').format={'fill':TEAL,'font':{'bold':True,'color':WHITE}}
for j,k in enumerate([0,1,6,7]):
 er=19+j; cr=k+5;data=causal[k]
 is_booking=(data['metric']=='booked')
 d.get_range(f'A{er}').values=[['Booking effect (pp)' if is_booking else 'Net margin (₹)']]
 d.get_range(f'B{er}').values=[[data['treatment']]]
 d.get_range(f'C{er}').formulas=[[f"='Causal ITT'!C{cr}" + ('*100' if is_booking else '')]]
 lo=float(data['ci95_low'])*(100 if is_booking else 1); hi=float(data['ci95_high'])*(100 if is_booking else 1)
 d.get_range(f'D{er}').values=[[f'{lo:+.2f} to {hi:+.2f} '+('pp' if is_booking else '₹')]]
d.get_range('C19:C22').set_number_format('0.00')

d.merge_cells('A25:H25');d.get_range('A25').values=[['Interpretation and methodological boundaries']]
d.get_range('A25:H25').format={'fill':NAVY,'font':{'bold':True,'color':WHITE},'row_height':24}
for row,txt in [(26,'• Token expenditure is not randomized. The estimand is the intention-to-treat effect of AI POLICY assignment.'),
 (27,'• External ChatGPT discovery: upstream token counts and who paid are UNKNOWN; they are not assumed to be zero.'),
 (28,'• Enterprise metered bills, enterprise subscriptions, vendor burden and partner burden are separate ledgers.'),
 (29,'• The source simulator assumes ₹84 per USD; all platform, cost and outcome records are fictional.'),
 (30,'• Fixed-fee sensitivity holds the simulated customer outcomes constant and is accounting, not causal estimation.')]:
 d.merge_cells(f'A{row}:H{row}');d.get_range(f'A{row}').values=[[txt]]
 d.get_range(f'A{row}:H{row}').format={'wrap_text':True,'row_height':31 if len(txt)>95 else 24,'font':{'color':INK}}

d.freeze_panes.freeze_rows(2)
OUT.parent.mkdir(exist_ok=True,parents=True)
print('OVERVIEW INSPECT:',wb.inspect({'kind':'table','range':'Executive Summary!A4:H5','include':'values,formulas','table_max_rows':3,'table_max_cols':8}).ndjson[:2000])
print('ERROR SCAN:',wb.inspect({'kind':'match','search_term':'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A','options':{'use_regex':True,'max_results':25},'summary':'errors'}).ndjson[:1500])

try:
 wb.render({'sheet_name':'Executive Summary','range':'A1:H22','scale':1.25}).save(str(ROOT/'quality/dashboard_preview.png'))
 print('DASHBOARD RENDER OK')
except Exception as e:
 print('DASHBOARD RENDER UNAVAILABLE',str(e)[:160])
SpreadsheetFile.export_xlsx(wb).save(str(OUT))
print('EXPORTED',OUT,'BYTES',OUT.stat().st_size)
