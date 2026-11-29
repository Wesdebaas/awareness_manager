"""A bigger house from kitchen_30: the same goals, items and run settings, more places. The places where an item can be
(those ConceptNet links an item to) are multiplied by one factor, the places where no item can be by another; all of
them on a grid. Writes the house folder; draw_moves then draws its world.

ros2 run awareness_evaluation make_house <out folder> <factor possible> <factor no item>
Factors 1 and 1 give kitchen_30's 30 places, on the grid.
"""

import math
import random
import shutil
import sys
from pathlib import Path

import yaml

from .draw_moves import AM, possible_places, query
from .paths import SCENARIO

# Metres between neighbouring places. Chosen: 1, about kitchen_30's 0.7-0.8 m plus room to turn.
SPACING = 1.0
# The grid is shuffled once with this seed, so a house of a given size always has the same layout. Chosen: 0.
LAYOUT_SEED = 0


def kinds(scenario):
    """{kind: number of places} of the scenario, by name, and the kinds an item can be at."""
    with open(scenario / 'run.yaml') as f:
        knowledge = yaml.safe_load(f)['knowledge']
    counts = {}
    for place, kind in query(scenario, knowledge,
                             f'SELECT ?a ?b WHERE {{ ?a a <{AM}Place> , ?b . FILTER(?b != <{AM}Place>) }}'):
        counts[kind] = counts.get(kind, 0) + 1
    possible = {kind for item in possible_places(scenario, knowledge).values() for kind in item}
    return dict(sorted(counts.items())), possible


def make_house(out, possible_factor, no_item_factor, scenario=SCENARIO):
    """Writes the house to out. Returns {kind: number of places}."""
    counts, possible = kinds(scenario)
    counts = {kind: n * (possible_factor if kind in possible else no_item_factor) for kind, n in counts.items()}
    names = [(f'{kind.lower()}_{i}', kind) for kind, n in counts.items() for i in range(1, n + 1)]
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(scenario, out)

    side = math.ceil(math.sqrt(len(names)))
    spots = [(SPACING * (x + 0.5), SPACING * (y + 0.5)) for x in range(side) for y in range(side)]
    random.Random(LAYOUT_SEED).shuffle(spots)
    with open(out / 'places.csv', 'w') as f:
        f.write('place,x,y,yaw\ndock,0.0,0.0,0.0\n')
        for (name, _), (x, y) in zip(names, spots):
            f.write(f'{name},{x},{y},0.0\n')

    instances = (out / 'instances.ttl').read_text()
    head, tail = instances[:instances.index('# The places')], instances[instances.index('# The items the goals need'):]
    places = (f'# The places where the robot can look: {len(names)} places on a {side} x {side} grid, {SPACING} m apart, '
              f'shuffled with seed {LAYOUT_SEED}.\n# Made by make_house from {scenario.name}: its places where an item '
              f'can be x {possible_factor}, the others x {no_item_factor}.\n')
    places += ''.join(f'am:{name} a am:Place , SOMA:{kind} .\n' for name, kind in names)
    (out / 'instances.ttl').write_text(head + places + '\n' + tail)
    for old in ('world.ttl', 'world_events.csv'):   # kitchen_30's world; draw_moves draws this house's own
        (out / 'day' / old).unlink(missing_ok=True)
    return counts


def main():
    out, possible_factor, no_item_factor = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    counts = make_house(out, possible_factor, no_item_factor)
    print(f'{sum(counts.values())} places in {out}: ' + ', '.join(f'{n} {kind}' for kind, n in counts.items()))
