"""How many places a house has against needed items correct, in two series from kitchen_30: more places where an item can
be, and more places where no item can be. The AM, the AM with equal relevance and both round robins, items placed by
votes, three values of mu. Builds the houses with make_house, runs every condition, then writes results.csv,
sweep_places_possible.png and sweep_places_no_item.png to runs/sweep_places; the conditions' folders are deleted once
scored.

ros2 run awareness_evaluation sweep_places [--sizes 5] [--seeds 10]
--sizes: the first n houses of each series; --seeds: seeds 1 to n.
"""

import argparse
import csv
import shutil
from multiprocessing import Pool
from statistics import mean

import matplotlib
matplotlib.use('Agg')   # files only, no window
import matplotlib.pyplot as plt  # noqa: E402

from .evaluate import COLUMNS, condition  # noqa: E402
from .make_house import make_house  # noqa: E402
from .paths import RUNS  # noqa: E402
from .plot import LABELS, STYLES  # noqa: E402

POLICIES = ['awareness_manager', 'awareness_manager_with_equal_relevance', 'round_robin_possible_places',
            'round_robin_all_places']
PLACEMENT = 'conceptnet'
# Chosen: as in the vote sweep, items moving about every minute, the main evaluation's 240 s, about once per goal.
MUS = [60, 240, 1920]
# make_house's factors (places where an item can be, places where no item can be). Chosen: the same totals in both
# series, 30, 54, 78, 102 and 126 places, from kitchen_30 to about four times its size.
SERIES = {'possible': [(1, 1), (2, 1), (3, 1), (4, 1), (5, 1)],
          'no_item': [(1, 1), (1, 5), (1, 9), (1, 13), (1, 17)]}
TITLES = {'possible': 'more places where an item can be', 'no_item': 'more places where no item can be'}
# The differences in the bottom row: (policy, minus policy, marker, line style).
DIFFERENCES = [('awareness_manager', 'round_robin_possible_places', 'o', '-'),
               ('awareness_manager', 'awareness_manager_with_equal_relevance', 's', '--')]
OUT = RUNS.parent / 'sweep_places'
HOUSES = OUT / 'houses'


def house(factors):
    return HOUSES / f'house_{factors[0]}_{factors[1]}'


def run(job):
    """job: (make_house's factors, mu, seed). Its folder is deleted once scored."""
    factors, mu, seed = job
    out = OUT / f'{house(factors).name}_mu{mu}_seed{seed}'
    rows, _ = condition((house(factors), out, PLACEMENT, mu, seed), policies=POLICIES)
    shutil.rmtree(out)
    return job, rows


def plot(rows, series, file):
    """Per mu a column. Top: correct per number of places, a line per policy through the means and a dot per seed.
    Bottom: the differences, per seed and through the means."""
    figure, axes = plt.subplots(2, len(MUS), sharex=True, figsize=(4 * len(MUS), 6), height_ratios=[2, 1], squeeze=False)
    for axis in axes[1][1:]:
        axis.sharey(axes[1][0])
    # (possible factor, no-item factor, mu, policy, seed) -> correct; places per house
    correct = {(row[0], row[1], row[3], row[5], row[4]): row[6] for row in rows}
    places = {(row[0], row[1]): row[-2] for row in rows}
    seeds = sorted({row[4] for row in rows})
    x = [places[factors] for factors in series]
    for column, mu in enumerate(MUS):
        top, bottom = axes[0][column], axes[1][column]
        for policy in POLICIES:
            colour, marker, line = STYLES[policy]
            for factors, n in zip(series, x):
                top.plot([n] * len(seeds), [correct[(*factors, mu, policy, s)] for s in seeds], marker, color=colour,
                         alpha=0.3, markersize=3)
            top.plot(x, [mean(correct[(*factors, mu, policy, s)] for s in seeds) for factors in series], color=colour,
                     marker=marker, linestyle=line, label=LABELS[policy])
        for first, second, marker, line in DIFFERENCES:
            differences = [[correct[(*factors, mu, first, s)] - correct[(*factors, mu, second, s)] for s in seeds]
                           for factors in series]
            for n, d in zip(x, differences):
                bottom.plot([n] * len(d), d, marker, color='black', alpha=0.3, markersize=3)
            bottom.plot(x, [mean(d) for d in differences], color='black', marker=marker, linestyle=line,
                        label=f'{LABELS[first]} minus {LABELS[second]}')
        bottom.axhline(0, color='black', linewidth=0.8)
        top.set_title(f'mu {mu} s')
        bottom.set_xticks(x)
        bottom.set_xlabel('places in the house')
    axes[0][0].set_ylabel('needed items correct (%)')
    axes[1][0].set_ylabel('difference (points)')
    top_handles = axes[0][0].get_legend_handles_labels()
    bottom_handles = axes[1][0].get_legend_handles_labels()
    figure.legend(top_handles[0] + bottom_handles[0], top_handles[1] + bottom_handles[1], loc='lower center', ncol=3,
                  fontsize='small')
    figure.suptitle(f'{TITLES[file.stem.removeprefix("sweep_places_")]}; items placed by votes', fontsize='small')
    figure.tight_layout(rect=(0, 0.09, 1, 1))   # room for the legend below
    figure.savefig(file, dpi=150)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sizes', type=int, default=5)
    parser.add_argument('--seeds', type=int, default=10)
    args = parser.parse_args()
    series = {name: houses[:args.sizes] for name, houses in SERIES.items()}
    houses = sorted({factors for houses in series.values() for factors in houses})
    for factors in houses:
        counts = make_house(house(factors), *factors)
        print(f'{house(factors).name}: {sum(counts.values())} places')
    jobs = [(factors, mu, seed) for factors in houses for mu in MUS for seed in range(1, args.seeds + 1)]
    print(f'mu: {MUS}\n{len(jobs)} conditions x {len(POLICIES)} policies')
    rows = []
    with Pool() as pool:
        for done, ((factors, mu, seed), condition_rows) in enumerate(pool.imap_unordered(run, jobs), 1):
            rows += [list(factors) + row for row in condition_rows]
            print(f'{done}/{len(jobs)} {house(factors).name} mu {mu} seed {seed}', flush=True)
    rows.sort(key=lambda row: (row[0], row[1], row[3], row[4], row[5]))
    with open(OUT / 'results.csv', 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['possible factor', 'no item factor'] + COLUMNS)
        writer.writerows(rows)
    for name, houses in series.items():
        plot(rows, houses, OUT / f'sweep_places_{name}.png')
    print(f'{OUT / "results.csv"}, ' + ', '.join(str(OUT / f'sweep_places_{name}.png') for name in series))
