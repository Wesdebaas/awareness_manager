"""The oracle, the upper bound on choosing what to observe: it knows where every item is now and learns of a move when
it happens, never before. It looks only where an item the active goal needs is not where its looks say, nearest first;
when there is none, for the next goal; otherwise it waits."""


class Oracle:

    def __init__(self, am, record, world, arrivals):
        """am: the AM after its knowledge is asserted; its actions, cost, active goal and the goals' items are used.
        world: the simulated world, read for where items are now. arrivals: [(t, goal)], when each goal arrives."""
        self.am = am
        self.cost = am.decision.cost
        self.record = record
        self.world = world
        self.arrivals = arrivals
        self.needs = {}   # goal -> the items it needs
        self.says = {}    # item -> where the looks say it is
        self.waiting = False

    def items(self, goal):
        if goal not in self.needs:
            self.needs[goal] = sorted(self.am.knowledge.items(goal))
        return self.needs[goal]

    def decide(self, t, position):
        """The nearest look at an item of the active, else the next goal that the looks do not place correctly; ties by
        name. None to wait."""
        active = self.am.goals.active
        following = next((goal for arrival, goal in self.arrivals if arrival > t), None)
        chosen = None
        for goal in (active, following):
            if goal is None:
                continue
            places = {self.world.where[item] for item in self.items(goal)
                      if item in self.world.where and self.says.get(item) != self.world.where[item]}
            options = [action for action in self.am.knowledge.actions if action[1] in places]
            if options:
                chosen = min(options, key=lambda action: (self.cost(action, position), action))
                break
        if chosen is not None or not self.waiting:   # a wait is recorded once, when it starts
            self.record('decision', t, chosen_action=chosen[0] if chosen else '',
                        chosen_target=chosen[1] if chosen else '', options=[], goal_weights=[], stalenesses=[])
        self.waiting = chosen is None
        return chosen

    def observe(self, action, values, t):
        """A look: what was said for its place no longer holds; what it saw does."""
        target = action[1]
        self.says = {item: place for item, place in self.says.items() if place != target}
        self.says.update({item: target for item, seen in values.items() if seen})
