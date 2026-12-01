"""How well the needed items of breakfast, the goal that starts with nothing known, are found, and where the AM's
lead breaks down: from one base condition, one setting at a time is changed (mu, the number of places, how far the world
follows the votes). Runs every condition, then writes results.csv (a row per job, policy and goal), breakdown_mu.png
and breakdown_house.png to runs/sweep_breakdown and prints the votes as a table; the conditions' folders are deleted
once scored.

ros2 run awareness_evaluation sweep_breakdown [--seeds 10]
--seeds: n seeds from FIRST_SEED.
"""

import argparse
import csv
import shutil
from multiprocessing import Pool
from statistics import mean

import matplotlib
matplotlib.use('Agg')   # files only, no window
import matplotlib.pyplot as plt  # noqa: E402

from .evaluate import GOAL_COLUMNS, condition  # noqa: E402
from .make_house import make_house  # noqa: E402
from .paths import RUNS, SCENARIO  # noqa: E402
from .plot import LABELS, STYLES  # noqa: E402

POLICIES = ['awareness_manager', 'awareness_manager_with_equal_relevance', 'round_robin_possible_places', 'oracle']
PLACEMENT = 'conceptnet'
# Chosen: the main evaluation's condition: kitchen_30 (make_house factors 1 and 1), mu 240, the world placed by votes.
BASE = {'house': (1, 1), 'mu': 240, 'peak': 1}
# Chosen: mu one value per doubling, from an item moving every 2 s, faster than a drive and a look, to about once in two
# hours, far beyond breakfast's 1200 s; every house of 30 to 222 places, in steps of 24, more places where an item can
# be (sweep_places); both wide enough to see whether the AM's lead over round robin ends or turns. Peak from a world
# that puts items where the votes say they are least likely (negative) past the evenly placed world (0) to nearly
# always the kind with the most votes (8).
AXES = {'mu': [2, 4, 8, 15, 30, 60, 120, 240, 480, 960, 1920, 3840, 7680],
        'house': [(factor, 1) for factor in range(1, 10)],
        'peak': [-2, -1, 0, 1, 2, 4, 8]}
TITLES = {'mu': 'mu: mean seconds an item stays where it is', 'house': 'places in the house'}
# Chosen: the goal that starts with nothing known, so it measures finding, not keeping known items up to date.
GOAL = 'breakfast'
# The differences in the bottom row: (policy, minus policy, marker, line style).
DIFFERENCES = [('awareness_manager', 'round_robin_possible_places', 'o', '-'),
               ('awareness_manager', 'awareness_manager_with_equal_relevance', 's', '--')]
# Chosen: seeds 1-10 were used while designing; the reported runs use new ones.
FIRST_SEED = 101
OUT = RUNS.parent / 'sweep_breakdown'
HEAD = ['possible factor', 'no item factor', 'peak'] + GOAL_COLUMNS


def house(factors):
    return SCENARIO if factors == (1, 1) else OUT / 'houses' / f'house_{factors[0]}_{factors[1]}'


def run(job):
    """job: (make_house's factors, mu, peak, seed). Its folder is deleted once scored."""
    factors, mu, peak, seed = job
    out = OUT / f'house_{factors[0]}_{factors[1]}_mu{mu}_peak{peak}_seed{seed}'
    _, goal_rows = condition((house(factors), out, PLACEMENT, mu, seed), policies=POLICIES, peak=peak)
    shutil.rmtree(out)
    return job, goal_rows


def column(name):
    return HEAD.index(name)


def at(rows, setting):
    """{(policy, seed): breakfast row} of the condition with these settings."""
    return {(row[column('policy')], row[column('seed')]): row for row in rows
            if row[column('goal')] == GOAL and (row[0], row[1]) == setting['house']
            and row[column('persistence')] == setting['mu'] and row[column('peak')] == setting['peak']}


def plot_axis(rows, name, file):
    """One setting changed. Top: breakfast's needed items correct, a line per policy through the means and
    a dot per seed. Bottom: the differences, per seed and through the means."""
    values = AXES[name]
    conditions = [at(rows, {**BASE, name: value}) for value in values]
    correct = column('correct')
    seeds = sorted({seed for _, seed in conditions[0]})
    x = values if name == 'mu' else [c[(POLICIES[0], seeds[0])][column('places')] for c in conditions]
    figure, (top, bottom) = plt.subplots(2, 1, sharex=True, figsize=(7, 6), height_ratios=[2, 1])
    for policy in POLICIES:
        colour, marker, line = STYLES[policy]
        for n, c in zip(x, conditions):
            top.plot([n] * len(seeds), [c[(policy, s)][correct] for s in seeds], marker, color=colour, alpha=0.3,
                     markersize=3)
        top.plot(x, [mean(c[(policy, s)][correct] for s in seeds) for c in conditions], color=colour, marker=marker,
                 linestyle=line, label=LABELS[policy])
    for first, second, marker, line in DIFFERENCES:
        differences = [[c[(first, s)][correct] - c[(second, s)][correct] for s in seeds] for c in conditions]
        for n, d in zip(x, differences):
            bottom.plot([n] * len(d), d, marker, color='black', alpha=0.3, markersize=3)
        bottom.plot(x, [mean(d) for d in differences], color='black', marker=marker, linestyle=line,
                    label=f'{LABELS[first]} minus {LABELS[second]}')
    bottom.axhline(0, color='black', linewidth=0.8)
    for axis in (top, bottom):
        axis.axvline(x[values.index(BASE[name])], color='black', linestyle=':', linewidth=0.8)
    if name == 'mu':
        bottom.set_xscale('log', base=2)
    bottom.set_xticks(x, [str(n) for n in x])
    bottom.set_xlabel(TITLES[name])
    top.set_ylabel(f'{GOAL}: needed items correct (%)')
    bottom.set_ylabel('difference (points)\n(above 0: AM better)')
    top.legend(fontsize='small')
    bottom.legend(fontsize='small')
    base = {'house': 'kitchen_30', 'mu': f'mu {BASE["mu"]} s', 'peak': f'items placed by votes (k {BASE["peak"]})'}
    top.set_title(', '.join(text for key, text in base.items() if key != name)
                  + f', {len(seeds)} seeds; dotted: the base condition', fontsize='small')
    figure.tight_layout()
    figure.savefig(file, dpi=150)


def table_peak(rows):
    """Per k: breakfast's needed items correct per policy and the differences (seeds where the first is higher)."""
    correct = column('correct')
    print(f'k: {GOAL} needed items correct (%), ' + ' / '.join(POLICIES)
          + ''.join(f'; {first} minus {second}' for first, second, _, _ in DIFFERENCES))
    for k in AXES['peak']:
        c = at(rows, {**BASE, 'peak': k})
        seeds = sorted({seed for _, seed in c})
        differences = [[c[(first, s)][correct] - c[(second, s)][correct] for s in seeds]
                       for first, second, _, _ in DIFFERENCES]
        print(f'{k:>3}  ' + ' / '.join(f'{mean(c[(p, s)][correct] for s in seeds):.1f}' for p in POLICIES)
              + ''.join(f'  {mean(d):+.1f} ({sum(v > 0 for v in d)}/{len(d)})' for d in differences))


def figures(rows):
    for name in ('mu', 'house'):
        plot_axis(rows, name, OUT / f'breakdown_{name}.png')
        print(OUT / f'breakdown_{name}.png')
    table_peak(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seeds', type=int, default=10)
    args = parser.parse_args()
    settings = sorted({(s['house'], s['mu'], s['peak'])
                       for name, values in AXES.items() for s in ({**BASE, name: value} for value in values)})
    for factors in sorted({factors for factors, _, _ in settings} - {(1, 1)}):
        counts = make_house(house(factors), *factors)
        print(f'{house(factors).name}: {sum(counts.values())} places')
    jobs = [(*setting, seed) for setting in settings for seed in range(FIRST_SEED, FIRST_SEED + args.seeds)]
    print(f'{len(settings)} conditions x {args.seeds} seeds = {len(jobs)} jobs x {len(POLICIES)} policies')
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    with Pool() as pool:
        for done, ((factors, mu, peak, seed), goal_rows) in enumerate(pool.imap_unordered(run, jobs), 1):
            rows += [[*factors, peak] + row for row in goal_rows]
            print(f'{done}/{len(jobs)} house_{factors[0]}_{factors[1]} mu {mu} k {peak} seed {seed}', flush=True)
    rows.sort(key=lambda row: [str(value) for value in row[:column('goal') + 1]])
    with open(OUT / 'results.csv', 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(HEAD)
        writer.writerows(rows)
    print(OUT / 'results.csv')
    figures(rows)
