#!/usr/bin/env python3
"""Validate declared source class and critical aggregates in the regenerated gold outputs."""
import csv, json, sqlite3
from pathlib import Path
R=Path(__file__).resolve().parent.parent
with (R/'quality/manifest.json').open() as f:m=json.load(f)
assert m['source_class']=='SIMULATED' and m['fail']==0, m
with (R/'gold/stage_profile.csv').open(newline='') as f:s=list(csv.DictReader(f))
assert sum(int(x['requests']) for x in s)==116788
assert sum(int(x['all_tokens']) for x in s)==251281772
with (R/'gold/payer_ledger.csv').open(newline='') as f:p=list(csv.DictReader(f))
assert sum(int(x['requests']) for x in p)==116788
with sqlite3.connect(R/'gold/start_causal_token_mart.sqlite') as cn:
    assert cn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert cn.execute("SELECT value FROM metadata WHERE key='source_class'").fetchone()[0]=='SIMULATED'
print('OK: gold mart is structurally sound, source-classified and reconciled')
