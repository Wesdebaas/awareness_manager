"""The result of a run: the share of item-seconds in which the robot's looks say where an item really is.

ros2 run awareness_evaluation score <condition, folder or events file> ...
A condition (e.g. conceptnet_mu960_seed2) or folder scores every policy's run in it.
"""

import sys

from .paths import condition
from .simulate import POLICIES
from .steps import read, steps

STATES = ['correct', 'wrong', 'unknown']

# Minutes after a goal becomes active that since_start looks at. Chosen: 20, how long a goal in kitchen_30 is active.
MINUTES = 20


def state(step, item):
    """correct: the looks say where the item is; wrong: they say another place; unknown: they say nothing."""
    says = step['says'].get(item)
    return 'unknown' if says is None else 'correct' if says == step['really'].get(item) else 'wrong'


def seconds(run, needed_only):
    """{goal: {state: item-seconds}}. needed_only: the items the active goal needs, while a goal is active; otherwise
    every item, the whole run, under 'day'. A step lasts until the next one."""
    totals = {}
    for step, following in zip(run, run[1:]):
        if needed_only and step['goal'] is None:
            continue
        key, items = (step['goal'], step['needs']) if needed_only else ('day', step['really'].keys() | step['says'].keys())
        counts = totals.setdefault(key, dict.fromkeys(STATES, 0))
        for item in items:
            counts[state(step, item)] += following['t'] - step['t']
    return totals


def result(events):
    """{goal: share correct, ..., 'correct' / 'wrong' / 'unknown': the day's shares, 'all items': share correct}, in
    percent, of the needed items while a goal is active and of all items over the whole run."""
    run = steps(events)
    needed = seconds(run, needed_only=True)
    day = {which: sum(counts[which] for counts in needed.values()) for which in STATES}
    share = {goal: percent(counts) for goal, counts in needed.items()}
    share.update({which: percent(day, which) for which in STATES})
    share['all items'] = percent(seconds(run, needed_only=False)['day'])
    return share


def since_start(events):
    """{goal: (percent correct per minute since it became active, seconds until every item it needs is correct at once or
    None if that never happens, seconds it was active)}."""
    run = steps(events)
    goals = {}   # per goal: [(from, until, share of the needed items correct)]
    for step, following in zip(run, run[1:]):
        if not step['needs']:
            continue
        if step['happened'] == f"goal: {step['goal']}":
            assert step['goal'] not in goals, f"{step['goal']} becomes active twice in one run"
            goals[step['goal']] = []
        share = sum(state(step, item) == 'correct' for item in step['needs']) / len(step['needs'])
        goals[step['goal']].append((step['t'], following['t'], share))
    result = {}
    for goal, parts in goals.items():
        start = parts[0][0]
        minutes = [100 / 60 * sum(share * max(0, min(until, start + m + 60) - max(since, start + m))
                                  for since, until, share in parts) for m in range(0, MINUTES * 60, 60)]
        found = next((since - start for since, until, share in parts if share == 1 and until > since), None)
        result[goal] = (minutes, found, parts[-1][1] - start)
    return result


def looks(events):
    """{goal: (looks while it is active, those that see an item it needs)}."""
    counts = {}
    for step in steps(events):
        if step['goal'] is None or not step['happened'].startswith('looks at'):
            continue
        sees = any(step['seen'].get(item) == (step['robot'], step['t']) for item in step['needs'])
        total, seeing = counts.get(step['goal'], (0, 0))
        counts[step['goal']] = (total + 1, seeing + sees)
    return counts


def wrong_spells(events):
    """{goal: (moves while it is active that make an item it needs go from correct to wrong, mean seconds until that item
    is no longer wrong)}. A spell lasts at most until the run ends."""
    run = steps(events)
    spells = {}
    for i, (before, step) in enumerate(zip(run, run[1:]), 1):
        for item in step['needs']:
            if state(before, item) == 'correct' and state(step, item) == 'wrong':
                end = next((later['t'] for later in run[i:] if state(later, item) != 'wrong'), run[-1]['t'])
                spells.setdefault(step['goal'], []).append(end - step['t'])
    return {goal: (len(lengths), sum(lengths) / len(lengths)) for goal, lengths in spells.items()}


def percent(counts, which='correct'):
    return 100 * counts[which] / sum(counts.values())


def table(files):
    rows = []
    for file in files:
        events = read(file)
        rows.append((events[0]['policy'], result(events)))
    columns = list(rows[0][1])
    print(f'{"policy":>36s}' + ''.join(f'{cell:>12s}' for cell in columns))
    for policy, share in rows:
        print(f'{policy:>36s}' + ''.join(f'{share[column]:11.1f}%' for column in columns))


def main():
    """One table per condition or folder; events files next to each other share one."""
    tables = []
    for name in sys.argv[1:]:
        path = condition(name)
        if path.is_dir():
            tables.append((path.name, [path / f'{policy}.events.jsonl' for policy in POLICIES]))
        elif tables and tables[-1][0] is None:
            tables[-1][1].append(path)
        else:
            tables.append((None, [path]))
    print('needed items: per goal, then the day correct / wrong / unknown; all items: the day correct')
    for title, files in tables:
        print(f'\n{title}' if title else '')
        table(files)
