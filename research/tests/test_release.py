import csv,gzip,sqlite3,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent

def load(name):
 with (ROOT/'gold'/name).open(newline='') as f:return list(csv.DictReader(f))

class MartChecks(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.cn=sqlite3.connect(ROOT/'gold/start_causal_token_mart.sqlite')
 def test_sqlite_integrity(self):
  self.assertEqual(self.cn.execute('pragma integrity_check').fetchone()[0],'ok')
 def test_source_counts(self):
  with gzip.open(ROOT/'inputs/requests.csv.gz','rt') as f:self.assertEqual(sum(1 for _ in f)-1,116788)
  with gzip.open(ROOT/'inputs/journey_mart.csv.gz','rt') as f:self.assertEqual(sum(1 for _ in f)-1,160000)
 def test_stage_token_count(self):
  self.assertEqual(sum(int(x['all_tokens']) for x in load('stage_profile.csv')),251281772)
 def test_stage_request_count(self):
  self.assertEqual(sum(int(x['requests']) for x in load('stage_profile.csv')),116788)
 def test_stage_share_totals(self):
  self.assertAlmostEqual(sum(float(x['token_share_pct']) for x in load('stage_profile.csv')),100,places=4)
 def test_payers_cover_requests_once(self):
  self.assertEqual(sum(int(x['requests']) for x in load('payer_ledger.csv')),116788)
 def test_enterprise_cost_reconciliation(self):
  p=load('payer_ledger.csv'); self.assertAlmostEqual(sum(float(x['enterprise_metered_usd']) for x in p),219.832626,places=4)
  self.assertAlmostEqual(sum(float(x['enterprise_subscription_usd_aggregate_only']) for x in p),4320.0,places=4)
 def test_policies_total_only_all_scope(self):
  r=load('policy_comparison.csv');self.assertEqual(sum(int(x['eligible_journeys']) for x in r if x['platform_id']=='ALL'),160000)
 def test_itt_primary_family(self):
  r=load('causal_policy_itt.csv');p=[x for x in r if x['metric'] in ('booked','net_contribution_inr')];self.assertEqual(len(p),4)
  self.assertTrue(all(x['holm_p_primary_family'] not in ('','None') for x in p))
 def test_itt_ci_direction(self):
  r=load('causal_policy_itt.csv');self.assertTrue(all(float(x['ci95_low'])<float(x['effect'])<float(x['ci95_high']) for x in r))
 def test_cluster_count(self):
  r=load('causal_policy_itt.csv');self.assertEqual({int(x['n_user_clusters']) for x in r},{83918})
 def test_no_invalid_evidence(self):
  self.assertTrue(all(x['evidence_status'].startswith('SIMULATED') for x in load('causal_policy_itt.csv')))
 def test_sensitivity_zero_cost_improves_net(self):
  r=load('subscription_cost_sensitivity.csv');lo=[x for x in r if float(x['subscription_multiplier'])==0 and x['policy']!='baseline'];self.assertTrue(all(float(x['incremental_net_vs_baseline_inr'])>0 for x in lo))
 def test_balance_small(self):
  r=load('pre_treatment_balance.csv');self.assertTrue(all(abs(float(x['standardized_mean_difference']))<.08 for x in r))
 def test_metadata_synthetic(self):
  self.assertEqual(dict(self.cn.execute('select key,value from metadata'))['source_class'],'SIMULATED')
if __name__=='__main__':unittest.main()
