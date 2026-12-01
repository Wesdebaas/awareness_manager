"""The evaluation's figures from results.csv: correct.png, the needed items correct per persistence for the AM, both
round robins and the oracle; states.png, the shares correct, wrong and unknown per policy; since_start.png, the needed
items correct per minute since a goal became active.

ros2 run awareness_evaluation plot [results.csv]
Default: awareness_evaluation/runs/evaluation/results.csv; the figures are written next to it.
"""

import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')   # files only, no window
import matplotlib.pyplot as plt  # noqa: E402

from .draw_moves import PLACEMENTS  # noqa: E402
from .paths import RUNS  # noqa: E402
from .score import MINUTES  # noqa: E402
from .simulate import POLICIES  # noqa: E402

LABELS = {'awareness_manager': 'awareness manager', 'awareness_manager_without_anticipation': 'awareness manager without anticipation',
          'awareness_manager_without_staleness': 'awareness manager without staleness',
          'awareness_manager_with_equal_relevance': 'awareness manager with equal relevance',
          'awareness_manager_without_relevance': 'awareness manager without relevance',
          'round_robin_possible_places': 'round robin over possible places', 'round_robin_all_places': 'round robin over all places',
          'oracle': 'oracle'}
TITLES = {'uniform': 'items placed evenly, ignoring votes', 'conceptnet': 'items placed by ConceptNet votes'}

# Colour, marker, line style per policy. Chosen: Okabe and Ito's colour-blind safe colours, grey once those are used
# up; marker and line style repeat the difference without colour.
STYLES = {'awareness_manager': ('#0072B2', 'o', '-'), 'awareness_manager_without_anticipation': ('#CC79A7', 'D', '-.'),
          'awareness_manager_without_staleness': ('#D55E00', 'P', (0, (3, 1, 1, 1, 1, 1))),
          'awareness_manager_with_equal_relevance': ('#56B4E9', 'X', (0, (6, 2))),
          'awareness_manager_without_relevance': ('#999999', '*', (0, (8, 2, 1, 2))),
          'round_robin_possible_places': ('#E69F00', 's', '--'), 'round_robin_all_places': ('#009E73', '^', ':'),
          'oracle': ('#000000', 'v', (0, (1, 1)))}

# Chosen: the policies compared with round robin; the variants of the AM are compared per part, in a table.
COMPARED = ['awareness_manager', 'round_robin_possible_places', 'round_robin_all_places', 'oracle']

# Fill and hatch per state. Chosen: greys and a hatch, so they never look like a policy's colour and read in print.
STATES = {'correct': ('0.35', ''), 'wrong': ('white', '//'), 'unknown': ('0.8', '')}


def read(file):
    with open(file) as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for column in ('persistence', 'seed'):
            row[column] = int(row[column])
        for column in list(row)[4:]:
            row[column] = float(row[column])
    return rows


def mean(values):
    return sum(values) / len(values)


def legend_below(figure, axis, room):
    """The legend of axis's lines below the panels, so it covers no data; room: the share of the height it takes."""
    figure.legend(*axis.get_legend_handles_labels(), loc='lower center', ncol=3, fontsize='small')
    figure.tight_layout(rect=(0, room, 1, 1))


def correct(rows, file):
    """One panel per placement: per compared policy the mean over seeds as a line, every seed as a dot."""
    figure, axes = plt.subplots(1, len(PLACEMENTS), sharey=True, figsize=(10, 5))
    shifts = [0.06 * (i - (len(COMPARED) - 1) / 2) for i in range(len(COMPARED))]   # dots of the policies side by side
    for axis, placement in zip(axes, PLACEMENTS):
        for shift, policy in zip(shifts, COMPARED):
            colour, marker, line = STYLES[policy]
            runs = [row for row in rows if row['placement'] == placement and row['policy'] == policy]
            persistences = sorted({row['persistence'] for row in runs})
            axis.plot(persistences, [mean([row['correct'] for row in runs if row['persistence'] == p])
                                     for p in persistences],
                      color=colour, marker=marker, linestyle=line, label=LABELS[policy])
            axis.scatter([row['persistence'] * 2 ** shift for row in runs], [row['correct'] for row in runs],
                         color=colour, marker=marker, s=10, alpha=0.4)
        axis.set_xscale('log', base=2)
        axis.set_xticks(persistences, [str(p) for p in persistences])
        axis.minorticks_off()
        axis.set_title(TITLES[placement])
        axis.set_xlabel('persistence μ (s)')
    axes[0].set_ylabel('needed items correct (% of goal time)')
    legend_below(figure, axes[0], 0.12)
    figure.savefig(file, dpi=150)


def states(rows, file):
    """One panel per placement: per policy a bar, the mean shares correct, wrong and unknown over every run."""
    figure, axes = plt.subplots(1, len(PLACEMENTS), sharey=True, figsize=(10, 4))
    for axis, placement in zip(axes, PLACEMENTS):
        left = [0.0] * len(POLICIES)
        for state, (fill, hatch) in STATES.items():
            widths = [mean([row[state] for row in rows if row['placement'] == placement and row['policy'] == policy])
                      for policy in POLICIES]
            axis.barh([LABELS[policy] for policy in POLICIES], widths, left=left,
                      color=fill, hatch=hatch, edgecolor='black', label=state)
            left = [a + w for a, w in zip(left, widths)]
        axis.set_title(TITLES[placement])
        axis.set_xlabel('needed items (% of goal time)')
    axes[0].invert_yaxis()   # the first policy on top
    legend_below(figure, axes[0], 0.1)
    figure.savefig(file, dpi=150)


def since_start(rows, file):
    """One panel per placement: per policy, the mean over every run, per minute since a goal became active."""
    figure, axes = plt.subplots(1, len(PLACEMENTS), sharey=True, figsize=(10, 5))
    for axis, placement in zip(axes, PLACEMENTS):
        for policy in POLICIES:
            colour, marker, line = STYLES[policy]
            runs = [row for row in rows if row['placement'] == placement and row['policy'] == policy]
            axis.plot(range(1, MINUTES + 1), [mean([row[f'minute {m}'] for row in runs]) for m in range(1, MINUTES + 1)],
                      color=colour, marker=marker, markersize=4, linestyle=line, label=LABELS[policy])
        axis.set_xticks([1, 5, 10, 15, 20])
        axis.set_title(TITLES[placement])
        axis.set_xlabel('minute since the goal became active')
    axes[0].set_ylabel('needed items correct (%)')
    legend_below(figure, axes[0], 0.17)
    figure.savefig(file, dpi=150)


def main():
    file = Path(sys.argv[1]) if len(sys.argv) > 1 else RUNS / 'results.csv'
    rows = read(file)
    correct(rows, file.parent / 'correct.png')
    states(rows, file.parent / 'states.png')
    since_start(rows, file.parent / 'since_start.png')
    print(f'correct.png, states.png and since_start.png in {file.parent}')
