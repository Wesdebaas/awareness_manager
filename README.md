# cognitive_architectures

An awareness manager (AM) that decides what a household robot should observe next. MSc thesis, TU Delft.

Goals need items, and items move. A **belief** is that an item is at a place; an **action** observes every belief at one place.
The AM chooses the action with the highest utility:

| | General | Here |
|---|---|---|
| E | staleness: how outdated a belief's last observation is | 1 − e^(−Δt/μ), Δt since that observation; 1 if never observed |
| μ | persistence: the average time before an item moves | seconds, set per item |
| A | relevance: how strongly the evidence links the item to the place | ConceptNet's votes for the item at the place, and earlier finds there |
| goal weight | how much a goal counts now | 1 if active, less if expected later; summed over the goals that need the item |
| P = Σ E·A·goal weight | priority of an action | summed over the beliefs it observes |
| C | cost of an action | seconds to drive there and observe |
| U = P / C | utility of an action | priority per second |

At the start of the kitchen scenario, breakfast, coffee and dinner are expected and nothing is observed yet, so every E is 1.
ConceptNet relates plates (A = 0.77) and cups (A = 0.41) to tables. `table_1` has the highest P, 1.6, and at 32 s also the
highest U, so it is observed first. After that its E drops and `cupboard_1` follows.

## Layout

- `awareness_ros/`: the system
  - `awareness_node`: the AM
  - `awareness_kb`: the knowledge base (KB)
  - `awareness_msgs`: messages, services and actions
  - `awareness_scenario`: the scenarios, and the nodes that play them
  - `awareness_gazebo`: the robot (mirte) in Gazebo with Nav2
- `awareness_evaluation/`: the evaluation, without ROS nodes
- `workspace.repos`: pinned third-party sources

Earlier versions, as tags: `gazebo-proof-of-concept`, `old-testbed`.

## Setup

Ubuntu 24.04, ROS 2 Jazzy.

```bash
mkdir -p ~/ros2_ws/src && cd ~/ros2_ws/src
git clone git@github.com:Wesdebaas/cognitive_architectures.git
cd ~/ros2_ws
vcs import src < src/cognitive_architectures/workspace.repos

python3 -m venv --system-site-packages venv_cogarchs
source venv_cogarchs/bin/activate
pip install -r src/cognitive_architectures/requirements.txt

rosdep install -r --from-paths src -y --ignore-src --skip-keys \
  "python3-pyoxigraph-pip python3-reasonable-pip python3-oxrdflib-pip python3-opentelemetry-api-pip python3-opentelemetry-sdk-pip"
python3 -m colcon build --symlink-install
source install/setup.bash
```

`--skip-keys` skips the packages that `requirements.txt` installs in the venv, and `opentelemetry-sdk`, which
the KB needs only for tracing.

In every new terminal: `source ~/ros2_ws/venv_cogarchs/bin/activate` and `source ~/ros2_ws/install/setup.bash`.

## Run

From `src/cognitive_architectures`:

```bash
ros2 launch awareness_scenario run.launch.py scenario:=kitchen   # without Gazebo, 10x real time
ros2 launch awareness_gazebo run.launch.py                       # the same scenario in Gazebo
```

The AM prints each decision and what it observed. From the first command, log prefixes removed:

```
expected: breakfast at 90
expected: coffee at 240
expected: dinner at 330
at dock: inspect table_1  P = 1.623  C = 32  U = 0.0507
inspect table_1: cup_1; found, 1 beliefs changed
at table_1: inspect cupboard_1  P = 1.017  C = 34  U = 0.0299
```

Times and C are in seconds of simulation time. Gazebo shows only the robot and the house; the items are not drawn.

## Evaluation

Compares the AM with four ablations of itself, two round robins, which observe places in turn, and an oracle, in `kitchen_30`, a kitchen with 30 places.

```bash
ros2 run awareness_evaluation evaluate                           # 640 runs, about 25 minutes: prints a table, writes results.csv
ros2 run awareness_evaluation plot                               # correct.png, states.png and since_start.png, from results.csv
ros2 run awareness_evaluation sweep_persistence                  # AM and round robin over 22 values of mu, 10 seeds: runs/sweep_persistence
ros2 run awareness_evaluation make_house awareness_evaluation/runs/house_54 2 1  # kitchen_30 with its places where an item can be x 2: 54 places
ros2 run awareness_evaluation sweep_places                       # 4 policies in houses of 30 to 126 places, two series, mu 60/240/1920, 10 seeds: runs/sweep_places
ros2 run awareness_evaluation sweep_breakdown --seeds 30         # breakfast's needed items correct, one setting changed at a time (mu and places plotted, votes^k printed as a table), 4 policies, about 2.5 hours: runs/sweep_breakdown
ros2 run awareness_evaluation score conceptnet_mu960_seed2       # one condition, per policy
ros2 run awareness_evaluation replay conceptnet_mu960_seed2      # step through the AM's run, with RViz
```

Run `evaluate` first; everything is written to `awareness_evaluation/runs/evaluation/`. A condition, such as
`conceptnet_mu960_seed2`, is a placement, a μ and a seed; each is run with every policy.

| | Values |
|---|---|
| placement | where items start and move to. `conceptnet`, items placed by ConceptNet votes: likelier at places with more votes; `uniform`, items placed evenly, ignoring votes: every kind of place related to the item is equally likely |
| μ | 240, 480, 960 or 1920 s |
| seed | 101 to 110, for the random draws (1 to 5 were used while designing) |
| policy | `awareness_manager`; `awareness_manager_without_anticipation`: not told which goals to expect; `awareness_manager_without_staleness`: E = 1 until a belief is observed, 0 after; `awareness_manager_with_equal_relevance`: A = 1 for every belief; `awareness_manager_without_relevance`: A = 1 for every needed item at every place; `round_robin_possible_places`: the possible places, those the AM has a belief about; `round_robin_all_places`: all places; `oracle`: knows where every item is now, looks only where a needed item is not placed correctly |

Measure: while a goal is active, the share of time in which the observations place the items it needs where they really are
(`correct`), elsewhere (`wrong`) or nowhere (`unknown`: not yet observed, or missing where last observed), averaged over
those items. `all items`: `correct` for every item, the whole run.

Second measure: `correct` per minute since a goal became active, and the seconds until all items it needs are correct at once.

![Needed items correct per minute since the goal became active](docs/results/since_start.png)

Mean of the goals, persistences and seeds.

![Needed items correct per mu: the AM and round robin over possible places](docs/results/sweep_persistence.png)

`sweep_persistence`: items placed by votes, 22 values of μ, seeds 1 to 10 (run while designing); a dot per seed, the line through the means.

![Needed items correct per number of places, more places where an item can be](docs/results/sweep_places_possible.png)

![Needed items correct per number of places, more places where no item can be](docs/results/sweep_places_no_item.png)

`sweep_places`: houses from kitchen_30 made with `make_house`, items placed by votes, μ 60 / 240 / 1920, seeds 1 to 10 (run while designing); a dot per seed, the line through the means.

![Breakfast's needed items correct per mu](docs/results/breakdown_mu.png)

![Breakfast's needed items correct per number of places](docs/results/breakdown_house.png)

`sweep_breakdown`: breakfast, the goal that starts with nothing known; from kitchen_30, μ 240, items placed by votes, one setting changed at a time, seeds 101 to 130; a dot per seed, the line through the means.

Needed items correct (%) per goal in `kitchen_30`, μ 240, items placed by votes, seeds 101 to 110 (`runs/evaluation/goals.csv`);
over the goals: wrong, unknown, correct in the first minute of a goal:

| | breakfast | lunch | dinner | wrong | unknown | minute 1 |
|---|---|---|---|---|---|---|
| awareness manager | 71.3 | 75.1 | 76.1 | 12.9 | 12.9 | 53.6 |
| without anticipation | 67.4 | 76.7 | 76.2 | 12.6 | 14.0 | 47.7 |
| without staleness | 26.9 | 20.0 | 13.7 | 70.8 | 9.0 | 15.9 |
| with equal relevance | 68.7 | 78.2 | 75.6 | 14.4 | 11.5 | 57.1 |
| without relevance | 48.8 | 65.2 | 61.5 | 21.5 | 20.0 | 41.5 |
| round robin over possible places | 53.9 | 67.9 | 66.5 | 23.6 | 13.7 | 46.3 |
| round robin over all places | 51.4 | 67.8 | 63.6 | 24.9 | 14.1 | 45.6 |
| oracle | 87.3 | 92.3 | 93.7 | 7.7 | 1.2 | 71.7 |

How far the world follows the votes: an item's kind is drawn with weight votes^k (k 1 = in proportion, the base
condition). AM minus round robin over possible places (RR) and AM minus with equal relevance (EQ), points, per goal
(seeds of 30 where the AM is higher), `kitchen_30`, μ 240, `runs/sweep_breakdown/results.csv`:

| k | RR breakfast | RR lunch | RR dinner | EQ breakfast | EQ lunch | EQ dinner |
|---|---|---|---|---|---|---|
| -2 | +10.6 (28) | +6.8 (22) | +9.3 (27) | -6.4 (4) | +0.8 (19) | +0.4 (18) |
| -1 | +12.9 (28) | +4.1 (22) | +9.6 (27) | -7.0 (4) | -0.8 (16) | -1.5 (11) |
| 0 | +11.6 (28) | +3.8 (19) | +8.8 (27) | -3.2 (12) | -1.5 (14) | -2.1 (8) |
| 1 | +12.9 (30) | +10.3 (28) | +12.4 (28) | +1.5 (17) | -1.6 (13) | -0.9 (15) |
| 2 | +15.7 (29) | +12.2 (27) | +13.4 (29) | +1.0 (15) | -0.6 (14) | -0.2 (14) |
| 4 | +15.3 (30) | +13.0 (30) | +18.0 (30) | +2.5 (19) | -0.6 (11) | +1.3 (19) |
| 8 | +16.4 (29) | +18.9 (30) | +18.2 (30) | +1.8 (20) | +1.3 (21) | +0.8 (20) |

![The replay window and RViz](docs/architecture/replay_window_rviz.png)

The replay: the spoon has just moved to `table_1`, but the robot last observed it at `table_3`: `wrong`. Left: the items, and
why the robot chose `cupboard_8`. Right: where the items really are (orange, below a place) and where the observations place
them (blue, above), with the robot and its way to the chosen place.

## Architecture

![The ROS nodes](docs/architecture/1-ROS-nodes.png)

**ROS nodes.** The scenario tells the AM what exists (`assert_knowledge`), which goals to expect and when (`expect_goal`), and
which goal is active (`set_active_goal`). The executor is a stand-in, or in Gazebo drives with Nav2. Targets are places. Not
drawn: the answers of the scenario's services, the KB queries, and the clock.

![Inside the AM](docs/architecture/2-Inside-the-AM.png)

**Inside the AM.** What comes in is stored in the KB, and read back when needed. Not drawn: the preloaded files, the
parameters, the current time, and what is only recorded with a decision.

### Start-up

```mermaid
sequenceDiagram
    autonumber
    participant S as Scenario node
    participant AM as AM node
    participant KB as KB

    Note over S,KB: Before the scenario starts
    KB->>KB: load preload files
    AM->>AM: read parameters and places.csv

    Note over S,KB: The scenario's knowledge
    S->>AM: assert goals (goals.ttl)
    AM->>KB: insert goals
    S->>AM: assert places and items (instances.ttl)
    AM->>KB: insert places and items

    Note over S,KB: What follows from it (after every assertion)
    AM->>KB: read goals, places, items, words, action types
    AM->>AM: derive actions
    AM->>AM: derive beliefs, relevance A from ConceptNet
    AM->>KB: replace beliefs

    Note over S,KB: The goals to expect
    S->>AM: expect each goal at its arrival time
    AM->>KB: insert expected goals
```

<details>
<summary>The steps and their code</summary>

| Step | What happens | Where |
|---|---|---|
| 1 | The KB loads what every scenario shares: SOMA's classes, their ConceptNet words, and the action types. | `preload_files` in `triplestar.yaml` |
| 2 | The AM reads its parameters (`parameters.yaml`), the robot's speed and start position (`robot.yaml`), and where the places are (`places.csv`), for the travel times. | `build.awareness_manager`, `AwarenessNode.__init__` |
| 3, 4 | The goals and the items they need. Each assertion is also recorded in the graph `am:observations`, with the items it introduces. | `ScenarioNode.call_assert_knowledge`, `Knowledge.assert_knowledge` |
| 5, 6 | The places, the items with their classes, and their persistence μ (`am:persistence`). | same as 3, 4 |
| 7 | Steps 7 to 10 run when the AM starts, after every assertion, and after every find. Drawn once: before step 6 they give no actions and no beliefs, as there are no places yet and the items have no class. | `Knowledge.reload`, `Relevance.beliefs` |
| 8 | One action per action type and place it applies to, e.g. inspect table_1. Kept in the AM, not in the KB. | `Knowledge.actions_observing` |
| 9 | One belief per needed item and place ConceptNet links it to. A comes from ConceptNet's votes, read from a file. | `Relevance.beliefs` |
| 10 | The beliefs replace the previous ones in the graph `am:derived`. | `Relevance.update` |
| 11, 12 | When each goal will arrive, one call per arrival. After this the scenario's timetable sets the active goal, which is stored in the KB too. | `ScenarioNode.tick`, `Goals.expect` |

In the kitchen scenario 4 actions and 10 beliefs follow.

</details>

### Runtime

```mermaid
flowchart TD
    start(["robot is free"]) --> calc["E, P, C, U per action"]
    calc --> any{"reachable action with<br/>P ≥ idle_threshold?"}
    any -- no --> wait["wait 1 s"]
    any -- yes --> act["carry out the one<br/>with the highest U"]
    act --> ok{"succeeded?"}
    ok -- yes --> store["store the observation"]
    store --> missed{"item missing where<br/>last observed?"}
    missed -- yes --> reset["its older observations<br/>elsewhere don't count:<br/>E = 1 there"]
    missed -- no --> found{"item newly<br/>found here?"}
    reset --> found
    found -- yes --> derive["derive beliefs again:<br/>higher A, or a new belief"]
    wait --> next(["next decision"])
    ok -- no --> next
    found -- no --> next
    derive --> next
```

## Scenarios

A folder in `awareness_ros/awareness_scenario` (`kitchen`, `household`), or `awareness_evaluation/kitchen_30`:

| File | Contents |
|---|---|
| `goals.ttl` | the goals and the items they need |
| `instances.ttl` | the places, and the items with their classes and persistence |
| `places.csv` | where the places are |
| `robot.yaml` | the robot's speed and start position |
| `run.yaml` | length of the run, and the knowledge files to assert |
| `day/world.ttl`, `day/world_events.csv` | where the items really are, and their moves; unknown to the AM |
| `day/goal_events.csv`, `day/knowledge_events.csv` | when goals start, and when new knowledge is told |

## Sources

[SOMA](https://github.com/ease-crc/soma) 2.1.0 (classes), [ConceptNet](https://conceptnet.io) 5.7.0 (where things are found),
[triplestar_kb](https://github.com/kas-lab/triplestar_kb) (the KB).
