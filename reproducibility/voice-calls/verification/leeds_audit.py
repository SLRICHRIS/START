#!/usr/bin/env python3
"""Cost attribution on published Leeds City Council spending, August 2022 release.

Run: python leeds_audit.py path/to/2022-08.csv > leeds_results.json
Without a file argument the script retrieves the public snapshot.
No source records, beneficiaries or transaction identifiers appear in the output.
Council spending, © Leeds City Council, 2022. This information is licensed
under the terms of the Open Government Licence v3.0.
https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/
Source: https://datamillnorth.org/dataset/council-spending-2gpp0
Snapshot: ODI Leeds, council-spending-data, cleaned file (URL below).
"""
import csv, hashlib, io, itertools, json, sys, urllib.request
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

URL = ('https://raw.githubusercontent.com/odileeds/council-spending-data/'
       '791774c21f07d5388f88502fe9275abe3e3914a4/leeds/clean/2022-08.csv')
SHA256 = 'd2b2bd6d2bd805c7dcf657b328cf1c304413035d1044ea510d20a70ff5a13b34'

def read_groups(data):
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('Snapshot SHA-256 mismatch. Use the URL in the script, without newline conversion.')
    groups = defaultdict(list)
    ids = set()
    counts = Counter()
    for row in csv.DictReader(io.StringIO(data.decode('utf-8-sig'))):
        key = row['Transaction Number']
        assert key and key not in ids
        ids.add(key)
        counts['published_lines'] += 1
        vendor = row['Beneficiary Name']
        if not vendor or 'redact' in vendor.lower():
            counts['redacted_or_missing_lines'] += 1
            continue
        unit = row['Organisational Unit']
        day = row['Payment Date']
        assert unit and day and row["Purpose"]
        pennies = Decimal(row['Amount']) * 100
        assert pennies == int(pennies)
        groups[day, vendor].append((key, int(pennies), unit, row['Purpose']))
    multi = []
    for rows in groups.values():
        if min(r[1] for r in rows) <= 0:
            category = 'nonpositive'
        elif len(set(r[2] for r in rows)) < 2:
            category = 'single_unit'
        else:
            category = 'positive_multi_unit'
            multi.append(sorted(rows))
        counts[category+'_groups'] += 1
        counts[category+'_lines'] += len(rows)
    return multi, counts

def rivals(group):
    # Treat the published unit labels as the assignment submitted for audit.
    # Each line can belong to any represented unit. Only derived unit totals
    # constrain assignments. No unit line counts or supplier-specific rules.
    n = len(group)
    remaining = Counter()
    for _, amount, unit, _ in group:
        remaining[unit] += amount
    units = sorted(remaining)
    order = sorted(range(n), key=lambda j: -group[j][1])
    # Prune branches by showing that a residual cannot be paid with the
    # remaining amounts, even if those lines were free for a single unit.
    suffix = [None] * (n+1)
    suffix[n] = {0}
    for k in reversed(range(n)):
        val = group[order[k]][1]
        suffix[k] = suffix[k+1] | {s+val for s in suffix[k+1]}
    masks = Counter()
    changed_purpose = Counter()
    # Every feasible assignment also has a matrix of spending by unit and
    # purpose. A second audit certifies the matrix, allowing line swaps that
    # preserve it. Compare the FULL cell totals (no aggregation over units).
    delta = Counter()
    def recurse(k, mask):
        if k == n:
            masks[mask] += 1
            if any(delta.values()):
                changed_purpose[mask] += 1
            return
        j = order[k]
        _, amount, actual_unit, purpose = group[j]
        for u in units:
            if remaining[u] < amount:
                continue
            remaining[u] -= amount
            if all(remaining[t] in suffix[k+1] for t in units):
                delta[u, purpose] += amount
                delta[actual_unit, purpose] -= amount
                recurse(k+1, mask | ((u != actual_unit) << j))
                delta[u, purpose] -= amount
                delta[actual_unit, purpose] += amount
            remaining[u] += amount
    recurse(0, 0)
    assert masks.pop(0) == 1
    return masks, changed_purpose

def plan(rows, masks, method):
    # Each confirmation agrees with the original published label. A rival
    # survives until a checked label contradicts that assignment.
    eligible = [i for i in range(len(rows)) if any(m & (1<<i) for m in masks)]
    if method == 'minimum':
        for cost in range(len(eligible)+1):
            for items in itertools.combinations(eligible, cost):
                bits = sum(1<<i for i in items)
                if all(m & bits for m in masks):
                    return items
        raise AssertionError('No feasible verification plan')
    checks = []
    while masks:
        support = [sum(n for m,n in masks.items() if m & (1<<i)) for i in eligible]
        remaining = [i for i,k in zip(eligible,support) if k]
        if method == 'largest':
            choice = max(remaining, key=lambda i: rows[i][1])
        elif method == 'greedy':
            choice = eligible[support.index(max(support))]
        else:
            raise ValueError(method)
        checks.append(choice)
        masks = {m:n for m,n in masks.items() if not m & (1<<choice)}
    return checks

def summarize(group, masks):
    metrics = Counter(groups=1, lines=len(group), pennies=sum(r[1] for r in group),
                      ambiguous_groups=int(bool(masks)), rivals=sum(masks.values()))
    if masks:
        metrics['lines_in_ambiguous_groups'] = len(group)
        metrics['ambiguous_group_pennies'] = sum(r[1] for r in group)
        metrics['disputed_lines'] = sum(any(m & (1<<i) for m in masks) for i in range(len(group)))
        for method in ('largest','greedy','minimum'):
            checks = plan(group, masks, method)
            assert all(any(m & (1<<i) for i in checks) for m in masks)
            metrics[method] = len(checks)
        for method in ('largest','greedy'):
            assert metrics['minimum'] <= metrics[method]
            metrics[method+'_strictly_worse_groups'] = int(metrics['minimum'] < metrics[method])
    return metrics

def evaluate(group):
    full, claim = rivals(group)
    a = summarize(group, full)
    b = summarize(group, claim)
    assert b['minimum'] <= a['minimum']
    assert b['rivals'] <= a['rivals']
    a['multiple_purposes'] = int(len(set(r[3] for r in group)) > 1)
    for field, value in b.items():
        if field not in ('groups', 'lines', 'pennies'):
            a['purpose_'+field] = value
    a['groups_saving_checks'] = int(b['minimum'] < a['minimum'])
    a['full_minimum_when_purposes_ambiguous'] = a['minimum'] if claim else 0
    a['full_minimum_when_multiple_purposes'] = a['minimum'] if a['multiple_purposes'] else 0
    return a

def main():
    data = Path(sys.argv[1]).read_bytes() if len(sys.argv)>1 else urllib.request.urlopen(URL, timeout=120).read()
    groups, counts = read_groups(data)
    caps = {k: Counter() for k in (8,12,16)}
    stress = {k:Counter() for k in ('unique_amounts','unique_unit_purpose_amount','two_units')}
    for g in groups:
        if len(g) <= max(caps):
            metrics = evaluate(g)
            if len(set(r[1] for r in g)) == len(g):
                stress['unique_amounts'].update(metrics)
            if len(set(r[1:] for r in g)) == len(g):
                stress['unique_unit_purpose_amount'].update(metrics)
            if len(set(r[2] for r in g)) == 2:
                stress['two_units'].update(metrics)
            for cap in caps:
                if len(g) <= cap:
                    caps[cap].update(metrics)
    print(json.dumps({'url': URL,'sha256': SHA256,'screen': counts,'max_lines': caps,'stress_at_16':stress}, indent=2,sort_keys=True))

if __name__ == '__main__':
    main()
