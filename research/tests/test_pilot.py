from __future__ import annotations
import json, os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from pilot.core import TASKS, assign_arm, parse_usage, load_rates, estimate_cost_usd, aggregate_rows
from pilot.ledger import connect, record_outcome, rows_for_analysis, record_trial
from pilot.runner import run_trial

RATES=Path(__file__).resolve().parents[1]/'pilot'/'rates.json'

class PilotTests(unittest.TestCase):
    def test_deterministic_user_assignment(self):
        self.assertEqual(assign_arm('id-1','secret'),assign_arm('id-1','secret'))
        self.assertIn(assign_arm('id-2','secret'),('baseline','ai_assist'))
    def test_distribution(self):
        n=sum(assign_arm(f'user-{i}','study-secret')=='ai_assist' for i in range(2000))
        self.assertTrue(900<n<1100,n)
    def test_missing_usage_rejected(self):
        with self.assertRaises(ValueError): parse_usage({'id':'resp_1'})
    def test_cached_subset_rejected(self):
        with self.assertRaises(ValueError): parse_usage({'usage':{'input_tokens':4,'output_tokens':3,'total_tokens':7,'input_tokens_details':{'cached_tokens':7}}})
    def test_total_must_reconcile(self):
        with self.assertRaises(ValueError): parse_usage({'usage':{'input_tokens':4,'output_tokens':3,'total_tokens':8}})
    def test_reasoning_subset(self):
        with self.assertRaises(ValueError): parse_usage({'usage':{'input_tokens':4,'output_tokens':3,'total_tokens':7,'output_tokens_details':{'reasoning_tokens':4}}})
    def test_price_calculation(self):
        rate=load_rates(RATES,'gpt-6-luna')
        r=estimate_cost_usd({'input_tokens':1100,'cached_input_tokens':100,'output_tokens':200},rate)
        self.assertEqual(r,'0.00010050')
    def test_cache_write_not_incorrectly_priced(self):
        t = parse_usage({'usage':{'input_tokens':110,'output_tokens':20,'total_tokens':130,'input_tokens_details':{'cached_tokens':0,'cache_write_tokens':40}}})
        self.assertEqual(t['cache_write_tokens'],40)
        self.assertIsNone(estimate_cost_usd(t,load_rates(RATES,'gpt-6-luna')))
    def test_unknown_price_is_null(self):
        self.assertIsNone(estimate_cost_usd({'input_tokens':10,'cached_input_tokens':0,'output_tokens':10},None))
        self.assertIsNone(load_rates(RATES,'nonexistent-model'))
    def test_real_call_mocked_with_provider_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn=connect(Path(tmp)/'pilot.sqlite')
            def mock_call(model,q,policy,key):
                self.assertEqual(key,'dummy'); self.assertIn('fictional',policy.lower()) if 'fictional' in policy.lower() else None
                return ({'id':'resp_provider_123','model':model,'status':'completed',
                         'output':[{'type':'message','content':[{'type':'output_text','text':'Fixture text from mock transport'}]}],
                         'usage':{'input_tokens':110,'output_tokens':30,'total_tokens':140,
                             'input_tokens_details':{'cached_tokens':10},'output_tokens_details':{'reasoning_tokens':4}}},'req-provider-1')
            idx=next(i for i in range(100) if assign_arm(str(i),'secret')=='ai_assist')
            trial,arm,answer=run_trial(conn,str(idx),'secret','returns',live_enabled=True,provider_key='dummy',
                  rates_file=RATES,api_call=mock_call)
            self.assertEqual(arm,'ai_assist')
            self.assertEqual(len(rows_for_analysis(conn)),1)
            t=rows_for_analysis(conn)[0]
            self.assertEqual(t['source_class'],'provider_reported')
            self.assertEqual(t['total_tokens'],140)
            self.assertEqual(t['provider_response_id'],'resp_provider_123')
            self.assertNotIn('Fixture text',str(t))
            self.assertNotIn('dummy',str(t))
            self.assertEqual(t['cache_write_tokens'],0)
            self.assertEqual(t['payer_evidence'],'configured_unverified')
            record_outcome(conn,trial,1)
            with self.assertRaises(ValueError):record_outcome(conn,trial,0)
            self.assertEqual(rows_for_analysis(conn)[0]['resolved'],1)
            conn.close()
    def test_baseline_without_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=connect(Path(tmp)/'x.db')
            idx=next(i for i in range(100) if assign_arm(str(i),'secret')=='baseline')
            trial,arm,answer=run_trial(c,str(idx),'secret','shipping',live_enabled=False, rates_file=RATES)
            t=rows_for_analysis(c)[0];self.assertEqual(t['source_class'],'baseline_no_api')
            self.assertEqual(t['total_tokens'],0); self.assertIsNone(t['provider_response_id'])
            c.close()
    def test_fixture_never_claims_real(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=connect(Path(tmp)/'x.db')
            idx=next(i for i in range(100) if assign_arm(str(i),'secret')=='ai_assist')
            run_trial(c,str(idx),'secret','shipping',live_enabled=False,rates_file=RATES)
            t=rows_for_analysis(c)[0]; self.assertEqual(t['source_class'],'fixture')
            self.assertTrue(t['provider_response_id'].startswith('fixture-'))
            c.close()
    def test_error_stored_not_mislabelled_provider_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=connect(Path(tmp)/'x.db')
            idx=next(i for i in range(100) if assign_arm(str(i),'secret')=='ai_assist')
            def bad(*args): return ({'id':'resp_1','output':[]},'req_1')
            with self.assertRaises(ValueError):run_trial(c,str(idx),'secret','returns',live_enabled=True,provider_key='dummy',api_call=bad)
            t=rows_for_analysis(c)[0]
            self.assertEqual(t['source_class'],'provider_error')
            self.assertEqual(t['status'],'missing_usage')
            self.assertIsNone(t['input_tokens'])
            c.close()
    def test_duplicate_trial_id_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=connect(Path(tmp)/'x.db')
            idx=next(i for i in range(100) if assign_arm(str(i),'secret')=='baseline')
            run_trial(c,str(idx),'secret','returns')
            row=rows_for_analysis(c)[0]
            with self.assertRaises(sqlite3.IntegrityError):record_trial(c,row)
            c.close()
    def test_aggregates_do_not_double_count(self):
        rows=[dict(stage='Support',arm='ai_assist',payer_class='enterprise_metered',source_class='provider_reported',status='success',input_tokens=13,output_tokens=7,cached_input_tokens=3,reasoning_output_tokens=2,cache_write_tokens=0,resolved=1,estimated_cost_usd='0.00000100')]
        r=aggregate_rows(rows)[0]
        self.assertEqual(r['responses_with_usage'],1)
        self.assertEqual(r['input_tokens'],13)
        self.assertEqual(r['estimated_cost_usd'],'0.00000100')
        self.assertEqual(r['outcome_rate_among_reported'],1)

if __name__=='__main__':unittest.main()
