import csv,hashlib,json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent

class ProjectContractChecks(unittest.TestCase):
    def test_input_snapshot_hashes_unchanged(self):
        manifest=json.loads((ROOT/'quality/manifest.json').read_text())
        actual={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'inputs').iterdir() if p.is_file()}
        self.assertEqual(actual,manifest['data_sha256'])
    def test_no_claim_of_real_records(self):
        with (ROOT/'gold/stage_profile.csv').open() as f:
            self.assertEqual({r['evidence_status'] for r in csv.DictReader(f)},{'SIMULATED'})
    def test_sources_and_readme_present(self):
        for name in ['README.md','CONTRIBUTING.md','app.py','.github/workflows/quality.yml','docs/CAUSAL_PROTOCOL.md','sql/analysis_queries.sql']:
            self.assertTrue((ROOT/name).is_file(),name)
    def test_external_payer_evidence_not_created(self):
        with (ROOT/'gold/payer_ledger.csv').open() as f:
            payers={r['payer_class'] for r in csv.DictReader(f)}
        self.assertEqual(payers,{'enterprise_metered','vendor_bundle','partner_sponsored'})
    def test_artifact_free_requirements(self):
        s=(ROOT/'requirements-core.txt').read_text()
        self.assertNotIn('artifact_tool',s)

if __name__=='__main__':unittest.main()
