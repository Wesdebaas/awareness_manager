"""Every condition of the evaluation: per placement, persistence and seed, a copy of the scenario with its own world,
run by every policy and scored. Prints the means, writes every run's scores to results.csv and every goal's to goals.csv.
A run's events.jsonl is deleted once scored; simulating its condition again writes the same file.

ros2 run awareness_evaluation evaluate [scenario folder] [output folder]
Defaults: awareness_evaluation/kitchen_30 and awareness_evaluation/runs/evaluation.
"""

import csv
import re
import shutil
import sys
from multiprocessing import Pool
from pathlib import Path

import yaml

from .draw_moves import AM, PLACEMENTS, query, write_world
from .paths import RUNS, SCENARIO
from .score import MINUTES, STATES, looks, percent, result, seconds, since_start, wrong_spells
from .simulate import POLICIES, run
from .steps import read, steps

# Mean seconds an item stays where it is, set as every item's am:persistence. Chosen: halving and doubling around
# 480 s, from about one move per round robin round (244 s over 24 places) to one per eight rounds.
PERSISTENCES = [240, 480, 960, 1920]

# Chosen: 30, as in sweep_breakdown: the margin of a difference shrinks with the square root of the number of seeds,
# and 30 gives margins of about 0.5 to 2 points in this kitchen. Seeds below 101 were used while designing.
SEEDS = list(range(101, 131))

SHARES = ['correct', 'wrong', 'unknown', 'all items']
MINUTE_COLUMNS = [f'minute {m + 1}' for m in range(MINUTES)]
# New columns go at the end: plot reads every column after policy as a number.
COLUMNS = ['placement', 'persistence', 'seed', 'policy'] + SHARES + ['all found'] + MINUTE_COLUMNS \
    + ['places', 'am persistence']
GOAL_COLUMNS = ['placement', 'places', 'persistence', 'am persistence', 'seed', 'policy', 'goal'] + STATES \
    + ['all found', 'looks', 'looks that see a needed item', 'moves that make it wrong',
       'seconds until no longer wrong'] + MINUTE_COLUMNS


def condition(job, policies=POLICIES, peak=1):
    """Makes the condition's scenario copy, draws its world (peak: see draw_moves), runs the policies. Returns (one row
    per policy, one row per policy and goal)."""
    scenario, out, placement, persistence, seed = job
    folder = out / f'{placement}_mu{persistence}_seed{seed}'
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(scenario, folder)
    with open(folder / 'run.yaml') as f:
        knowledge = yaml.safe_load(f)['knowledge']
    changed = 0
    for name in knowledge:
        turtle, n = re.subn(r'am:persistence\s+[\d.]+', f'am:persistence {persistence}', (folder / name).read_text())
        (folder / name).write_text(turtle)
        changed += n
    assert changed, f'no am:persistence in {knowledge}'
    write_world(folder, seed, placement, peak)
    places = len({place for place, _ in query(folder, knowledge,
                  f'SELECT ?a ?b WHERE {{ ?a a <{AM}Place> , ?b . FILTER(?b != <{AM}Place>) }}')})
    # The persistence the AM is told; equal to the world's in every condition so far.
    am_persistence = persistence
    rows, goal_rows = [], []
    for policy in policies:
        events = folder / f'{policy}.events.jsonl'
        with open(events, 'w') as f:
            run(folder / 'day', f, policy)
        events_read = read(events)
        events.unlink()
        share = result(events_read)
        goals = since_start(events_read)
        needed = seconds(steps(events_read), needed_only=True)
        seen, spells = looks(events_read), wrong_spells(events_read)
        # Means over the goals; a goal whose items are never all correct at once counts its whole length.
        minutes = [sum(minute) / len(goals) for minute in zip(*(m for m, _, _ in goals.values()))]
        found = sum(length if f is None else f for _, f, length in goals.values()) / len(goals)
        rows.append([placement, persistence, seed, policy] + [round(share[column], 1) for column in SHARES]
                    + [round(found)] + [round(minute, 1) for minute in minutes] + [places, am_persistence])
        for goal, (goal_minutes, goal_found, _) in goals.items():
            moves, wrong_for = spells.get(goal, (0, None))
            goal_rows.append([placement, places, persistence, am_persistence, seed, policy, goal]
                             + [round(percent(needed[goal], which), 1) for which in STATES]
                             + [None if goal_found is None else round(goal_found)] + list(seen.get(goal, (0, 0)))
                             + [moves, None if wrong_for is None else round(wrong_for, 1)]
                             + [round(minute, 1) for minute in goal_minutes])
    return rows, goal_rows


def main():
    scenario = Path(sys.argv[1]) if len(sys.argv) > 1 else SCENARIO
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else RUNS
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(scenario, out, placement, persistence, seed)
            for placement in PLACEMENTS for persistence in PERSISTENCES for seed in SEEDS]
    with Pool() as pool:
        done = pool.map(condition, jobs)
    rows = [row for rows, _ in done for row in rows]
    for name, columns, table in (('results.csv', COLUMNS, rows),
                                 ('goals.csv', GOAL_COLUMNS, [row for _, goal_rows in done for row in goal_rows])):
        with open(out / name, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            writer.writerows(table)

    def mean(column, placement, policy, persistence=None):
        values = [row[COLUMNS.index(column)] for row in rows
                  if row[0] == placement and row[3] == policy and persistence in (None, row[1])]
        return sum(values) / len(values)

    print(f'{"":>28s}' + ''.join(f'{policy:>36s}' for policy in POLICIES))
    for placement in PLACEMENTS:
        print(f'{placement}\nneeded items correct (%)')
        for persistence in PERSISTENCES:
            print(f'{"mu = " + str(persistence):>28s}'
                  + ''.join(f'{mean("correct", placement, policy, persistence):36.1f}' for policy in POLICIES))
        print(f'{"first 5 min of a goal (%)":>28s}' + ''.join(
            f'{sum(mean(f"minute {m}", placement, policy) for m in range(1, 6)) / 5:36.1f}' for policy in POLICIES))
        print(f'{"until all are found (s)":>28s}'
              + ''.join(f'{mean("all found", placement, policy):36.0f}' for policy in POLICIES))
    print(f'every run: {out / "results.csv"}, every goal: {out / "goals.csv"}')
