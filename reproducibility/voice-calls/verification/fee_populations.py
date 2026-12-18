"""Replay the 20 additional START populations with the same USD 50 threshold.

python -B fee_populations.py /path/to/START_Voice_Replication > fee_populations.csv
Python 3.10+ on Linux. Runs the original simulation engine and packing routines.
Amounts are in cents. Each policy is simulated over the same 120,000 orders
within a population. All confirmations are assumed accurate and consistent.
"""

from bisect import bisect_left
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import accumulate
from pathlib import Path
import sys

THRESHOLD = 5000


def draw_count(total, target):
    """Smallest number of independent, fee-proportional draws with replacement
    meeting the 1% upper bound on accepting a fixed false claim.

    If true F minus U is below the threshold, true F must be at most target-1,
    because U cannot exceed its entire field balance. Use exact integer powers.
    """
    numerator, denominator, draws = 1, 1, 0
    while 100 * numerator > denominator:
        numerator *= target - 1
        denominator *= total
        draws += 1
    return draws


def run(job):
    root, row = job
    sys.path.insert(0, str(root))
    from simulate import Journey
    import generate as sim
    from extension.large import pack, validate

    sim.SEED = int(row['seed'])
    bills = {'F': [], 'U': []}
    for team_id, start, size, _ in sim.indices():
        settings = sim.team(team_id)
        for i in range(start, start + size):
            ctx = sim.context(i, settings)
            for arm, bill in bills.items():
                case = Journey(ctx, arm)
                case.run()
                for visit in case.visits:
                    if visit[1] != 'booking' or not visit[11]:
                        continue
                    # Round voice and carrier charges separately, half up.
                    fee = (125*visit[11]+500)//1000 + (1400*visit[12]+500)//1000
                    bill.append((int(visit[0] > 1), fee))
    out = {'seed': sim.SEED}
    for arm, lines in bills.items():
        fees = [fee for callback, fee in lines if callback]
        _, lower, upper = validate(lines, pack(lines))
        assert lower == upper == len(fees)
        for key, value in [('calls', len(lines)), ('callbacks', len(fees)),
                           ('field_cents', sum(fees)), ('disjoint', lower)]:
            field = arm + '_' + key
            assert value == int(row[field]), (sim.SEED, field, value, row[field])
            out[field] = value

    # Prefixes stay in generated order (order ID), or largest fee first.
    f = [fee for callback, fee in bills['F'] if callback]
    invoice = list(accumulate(f, initial=0))
    ranked = list(accumulate(sorted(f, reverse=True), initial=0))
    total, u = ranked[-1], out['U_field_cents']
    assert bisect_left(ranked, u + 1) == int(row['sufficient_checks'])
    target = u + THRESHOLD
    out.update(gap_cents=total-u, threshold_cents=THRESHOLD, feasible=int(total >= target),
               exact_checks=None, order_id_checks=None, min_missing_cents=None,
               proportional_draws_1pct=None)
    if total >= target:
        j, k = bisect_left(ranked, target), bisect_left(invoice, target)
        assert ranked[j-1] < target <= ranked[j] and invoice[k-1] < target <= invoice[k]
        assert j <= k <= len(f)
        out.update(exact_checks=j, order_id_checks=k, min_missing_cents=total-target+1,
                   proportional_draws_1pct=draw_count(total, target))
    return out


def main():
    if len(sys.argv) != 2 or not __debug__:
        raise SystemExit('Usage: python -B fee_populations.py /path/to/START_Voice_Replication')
    root = Path(sys.argv[1]).resolve()
    with (root/'robustness'/'cohorts.csv').open(newline='') as file:
        base, *rows = csv.DictReader(file)
    assert int(base['seed']) == 20261215
    assert [int(r['seed']) for r in rows] == list(range(89801, 89821))
    with ProcessPoolExecutor(max_workers=3) as workers:
        for i, result in enumerate(workers.map(run, [(root, r) for r in rows])):
            if i == 0:
                writer = csv.DictWriter(sys.stdout, fieldnames=list(result), lineterminator='\n')
                writer.writeheader()
            writer.writerow(result)
            sys.stdout.flush()


if __name__ == '__main__':
    main()
