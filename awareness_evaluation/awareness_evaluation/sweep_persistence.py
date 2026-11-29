"""How long items stay where they are (mu) against needed items correct: the AM and round robin over possible places, items
placed by votes. Runs every condition, then writes results.csv and sweep_persistence.png to runs/sweep_persistence;
the conditions' folders are deleted once scored.

ros2 run awareness_evaluation sweep_persistence [--steps 22] [--seeds 10]
--steps: how many values of mu from MU_MIN to MU_MAX, each the same factor above the one before; --seeds: seeds 1 to n.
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
from .paths import RUNS, SCENARIO  # noqa: E402
from .plot import LABELS, STYLES  # noqa: E402

POLICIES = ['awareness_manager', 'round_robin_possible_places']
PLACEMENT = 'conceptnet'
# Chosen: from an item moving about every 8 s, faster than a drive and a look, to one move in three hours, far beyond
# the 1200 s of a goal; 22 steps put two values in every doubling: 8, 11, 15, 21, 30 ... 7680, 10861.
MU_MIN, MU_MAX = 7.5, 7680 * 2 ** 0.5
OUT = RUNS.parent / 'sweep_persistence'


def run(job):
    """One condition; its folder is deleted once scored, as only results.csv is kept. The same job makes it again."""
    rows, _ = condition(job, policies=POLICIES)
    scenario, out, placement, mu, seed = job
    shutil.rmtree(out / f'{placement}_mu{mu}_seed{seed}')
    return job, rows


def plot(rows, mus, file):
    """Top: correct per mu, a line through the means per policy and a dot per seed. Bottom: AM minus round robin."""
    figure, (top, bottom) = plt.subplots(2, 1, sharex=True, figsize=(7, 6), height_ratios=[2, 1])
    correct = {(row[3], row[1], row[2]): row[4] for row in rows}   # (policy, mu, seed) -> correct
    seeds = sorted({row[2] for row in rows})
    for policy in POLICIES:
        colour, marker, line = STYLES[policy]
        for mu in mus:
            top.plot([mu] * len(seeds), [correct[(policy, mu, s)] for s in seeds], marker, color=colour, alpha=0.3,
                     markersize=3)
        top.plot(mus, [mean(correct[(policy, mu, s)] for s in seeds) for mu in mus], color=colour, marker=marker,
                 linestyle=line, label=LABELS[policy])
    first, second = POLICIES
    for mu in mus:
        bottom.plot([mu] * len(seeds), [correct[(first, mu, s)] - correct[(second, mu, s)] for s in seeds], 'o',
                    color='black', alpha=0.3, markersize=3)
    bottom.plot(mus, [mean(correct[(first, mu, s)] - correct[(second, mu, s)] for s in seeds) for mu in mus],
                color='black', marker='o')
    bottom.axhline(0, color='black', linewidth=0.8)
    bottom.set_xscale('log', base=2)
    ticks = mus if len(mus) <= 8 else mus[::2]
    bottom.set_xticks(ticks, [str(mu) for mu in ticks])
    bottom.set_xlabel('mu: mean seconds an item stays where it is')
    top.set_ylabel('needed items correct (%)')
    bottom.set_ylabel('difference (points)')
    top.legend()
    bottom.set_title(f'{LABELS[first]} minus {LABELS[second]}', fontsize='small')
    figure.tight_layout()
    figure.savefig(file, dpi=150)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--steps', type=int, default=22)
    parser.add_argument('--seeds', type=int, default=10)
    args = parser.parse_args()
    mus = sorted({round(MU_MIN * (MU_MAX / MU_MIN) ** (i / (args.steps - 1))) for i in range(args.steps)})
    jobs = [(SCENARIO, OUT, PLACEMENT, mu, seed) for mu in mus for seed in range(1, args.seeds + 1)]
    OUT.mkdir(parents=True, exist_ok=True)
    print(f'mu: {mus}\n{len(jobs)} conditions x {len(POLICIES)} policies')
    rows = []
    with Pool() as pool:
        for done, ((_, _, _, mu, seed), condition_rows) in enumerate(pool.imap_unordered(run, jobs), 1):
            rows += condition_rows
            print(f'{done}/{len(jobs)} mu {mu} seed {seed}', flush=True)
    rows.sort(key=lambda row: (row[1], row[2], row[3]))
    with open(OUT / 'results.csv', 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    plot(rows, mus, OUT / 'sweep_persistence.png')
    print(f'{OUT / "results.csv"}, {OUT / "sweep_persistence.png"}')
