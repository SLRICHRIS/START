"""Independent subset-sum assignment enumeration and exact hitting set cross-check.

Run python leeds_crosscheck.py 2022-08.csv or omit argument to download.
Verifies all eligible groups through 16 lines. Standard library only.
"""
import sys, urllib.request
from pathlib import Path
from collections import Counter
from functools import lru_cache
from leeds_audit import URL, read_groups, rivals, plan

def enumerate_units(rows):
    # Assign a disjoint subset of transaction indices to each unit in turn,
    # retaining only subsets summing to its target. No prefix pruning here.
    units = sorted(set(r[2] for r in rows))
    targets = {unit: sum(r[1] for r in rows if r[2]==unit) for unit in units}
    subsets = {u: [] for u in units}
    n = len(rows)
    for mask in range(1, (1<<n)-1):
        amount = sum(rows[i][1] for i in range(n) if (mask >> i) & 1)
        for u in units:
            if amount == targets[u]:
                subsets[u].append(mask)
    def assign(unused, remaining):
        if len(remaining)==1:
            yield [(unused, remaining[0])]
            return
        u = remaining[0]
        for subset in subsets[u]:
            if (unused & subset) == subset:
                for rest in assign(unused ^ subset, remaining[1:]):
                    yield [(subset, u)] + rest
    def describe(labels):
        costs = Counter()
        for row,u in zip(rows,labels):
            costs[row[3], u] += row[1]
        return dict(costs)
    published = [r[2] for r in rows]
    purpose_reference = describe(published)
    unit_rivals, purpose_rivals = Counter(),Counter()
    for parts in assign((1<<n)-1, sorted(units,key=lambda u:len(subsets[u]))):
        labels = [next(u for s,u in parts if (s >> i) & 1) for i in range(n)]
        diff = sum((int(a!=b) << i) for i,(a,b) in enumerate(zip(labels,published)))
        if diff:
            unit_rivals[diff] += 1
            if describe(labels)!=purpose_reference:
                purpose_rivals[diff] += 1
    return unit_rivals, purpose_rivals

def min_cost(masks):
    # A shortest plan hits the first remaining rival on some disputed line.
    @lru_cache(None)
    def solve(conflicts):
        if not conflicts:
            return 0
        fewest = min(conflicts,key=int.bit_count)
        return 1 + min(solve(tuple(k for k in conflicts if not k & (1<<j)))
                       for j in range(fewest.bit_length()) if fewest & (1<<j))
    return solve(tuple(masks))

def main():
    data = Path(sys.argv[1]).read_bytes() if len(sys.argv)>1 else urllib.request.urlopen(URL, timeout=120).read()
    groups, counts = read_groups(data)
    eligible = [g for g in groups if len(g)<=16]
    totals = [0,0]
    for group in eligible:
        checked = enumerate_units(group)
        assert checked==rivals(group)
        for i,masks in enumerate(checked):
            exact = min_cost(masks)
            assert exact==len(plan(group,masks,'minimum'))
            totals[i] += exact
    assert (len(eligible),totals)==(478,[67,32])
    print('Verified assignment masks and exact minima in all',len(eligible),'groups.', *totals)

if __name__=='__main__':
    main()
