"""Build atomic pickup/drop trips with a deadline-aware Greedy priority."""
from .models import CaseData, EPS, Plan, Snapshot
from .routing import Router
from .scoring import Scorer


def _construct(case, snapshot, router, time_first):
    policy = "time" if time_first else "auto"
    scorer = Scorer(case, snapshot, router, policy)
    plan = {truck: [] for truck in sorted(case.trucks)}
    balance = snapshot.imbalances(case)
    sources = sorted(s for s in balance if balance[s] > 0)
    destinations = sorted(s for s in balance if balance[s] < 0)
    forecasts = {truck: scorer.route(truck, ()) for truck in plan}
    if any(not route.feasible for route in forecasts.values()):
        return None
    nodes = snapshot.nodes.copy()
    station_nodes = {s: row["node_id"] for s, row in case.stations.items()}
    path = router.find_path
    closed = snapshot.closed_edges
    deadline = case.deadline_minutes + EPS
    while sources and destinations:
        winner = None
        for truck, ops in plan.items():
            previous = forecasts[truck]
            for source in sources:
                for dest in destinations:
                    count = min(case.trucks[truck]["capacity"], balance[source], -balance[dest])
                    pair = ((source, count), (dest, -count))
                    # An appended pair cannot make a rejected shortest prefix feasible.
                    first = path(nodes[truck], station_nodes[source], closed, previous.mode)
                    second = path(station_nodes[source], station_nodes[dest], closed, previous.mode)
                    if first is None or second is None:
                        continue
                    finish = previous.finish_minute + first.travel_minutes + second.travel_minutes
                    delta = first.distance_km + second.distance_km
                    if finish > deadline:
                        if previous.mode == "time":
                            continue
                        trial = scorer.route(truck, (*ops, *pair))
                        if not trial.feasible:
                            continue
                        finish = trial.finish_minute
                        delta = trial.distance_km - previous.distance_km
                    priority = (finish, delta / count) if time_first else (delta / count, finish)
                    key = (*priority, truck, source, dest)
                    if winner is None or key < winner[0]:
                        winner = key, truck, source, dest, pair, count
        if winner is None:
            return None
        _, truck, source, dest, pair, count = winner
        plan[truck].extend(pair)
        forecasts[truck] = scorer.route(truck, tuple(plan[truck]))
        nodes[truck] = station_nodes[dest]
        balance[source] -= count
        balance[dest] += count
        if not balance[source]:
            sources.remove(source)
        if not balance[dest]:
            destinations.remove(dest)
    return plan


def build_initial_plan(case: CaseData, snapshot: Snapshot, router: Router) -> Plan | None:
    """Return a fully feasible initial plan or signal heuristic failure."""
    if any(snapshot.loads.values()) or sum(snapshot.imbalances(case).values()):
        return None
    validator = Scorer(case, snapshot, router)
    for time_first in (False, True):
        plan = _construct(case, snapshot, router, time_first)
        if plan is not None and validator.evaluate(plan).feasible:
            return plan
    return None
