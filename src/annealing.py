"""Seeded simulated annealing over signed station operations."""
from math import exp, log
from random import Random
from statistics import median
from .models import CaseData, Plan, Snapshot
from .routing import Router
from .scoring import Scorer, cost


def balanced_blocks(route: list) -> list[tuple[int, int]]:
    """Enumerate nonempty half-open contiguous blocks with signed sum zero."""
    starts = {0: [0]}
    total = 0
    blocks = []
    for end, (_, amount) in enumerate(route, 1):
        total += amount
        same = starts.setdefault(total, [])
        blocks.extend((start, end) for start in same)
        same.append(end)
    return blocks


def mutate(plan: Plan, rng: Random, active=None) -> Plan | None:
    """Propose one of four moves, preserving all station quantities."""
    eligible = sorted(plan if active is None else active)
    kind = rng.randrange(4)
    if kind < 2:
        routes = [truck for truck in eligible if len(plan[truck]) >= 2]
        if not routes:
            return None
        truck = rng.choice(routes)
        route = plan[truck].copy()
        first, second = rng.sample(range(len(route)), 2)
        if kind == 0:
            route[first], route[second] = route[second], route[first]
        else:
            route.insert(second, route.pop(first))
        return plan | {truck: route}
    blocks = {truck: balanced_blocks(plan[truck]) for truck in eligible}
    donors = [truck for truck in eligible if blocks[truck]]
    recipients = eligible if kind == 2 else donors
    if not donors or len(recipients) < 2:
        return None
    source = rng.choice(donors)
    dest = rng.choice([truck for truck in recipients if truck != source])
    start, end = rng.choice(blocks[source])
    if kind == 2:
        left = right = rng.randrange(len(plan[dest]) + 1)
    else:
        left, right = rng.choice(blocks[dest])
    return plan | {
        source: plan[source][:start] + plan[dest][left:right] + plan[source][end:],
        dest: plan[dest][:left] + plan[source][start:end] + plan[dest][right:],
    }


def optimize(case: CaseData, snapshot: Snapshot, plan: Plan, router: Router,
             *, seed: int = 42, iterations: int = 2000, history: dict | None = None,
             active=None, must_keep=()) -> Plan:
    """Retain the best feasible candidate under an unchanged snapshot."""
    if iterations < 0:
        raise ValueError("Iterations must be nonnegative")
    rng = Random(seed)
    scorer = Scorer(case, snapshot, router)
    current = {v: list(plan.get(v, [])) for v in case.trucks}
    initial = scorer.evaluate(plan)
    if not initial.feasible:
        raise ValueError(f"SA requires a feasible plan: {initial.reason}")
    best = current
    current_cost = best_cost = cost(initial, case.deadline_minutes)

    def evaluate(candidate):
        if candidate is None or any(not candidate[v] for v in must_keep):
            return float("inf")
        return cost(scorer.evaluate(candidate), case.deadline_minutes)

    positive = []
    for _ in range(min(32, iterations)):
        delta = evaluate(mutate(current, rng, active)) - current_cost
        if 0 < delta < float("inf"):
            positive.append(delta)
    temperature = median(positive) / -log(0.8) if positive else 1.0
    cooling = 0.01 ** (1 / max(1, iterations - 1))
    accepted = infeasible = 0
    convergence = [[0, best_cost]]
    start_cost = best_cost
    for step in range(1, iterations + 1):
        candidate = mutate(current, rng, active)
        value = evaluate(candidate)
        if value == float("inf"):
            infeasible += 1
        else:
            delta = value - current_cost
            if delta <= 0 or rng.random() < exp(-delta / temperature):
                accepted += 1
                current, current_cost = candidate, value
                if current_cost < best_cost:
                    best, best_cost = current, current_cost
                    convergence.append([step, best_cost])
        temperature *= cooling
    if history is not None:
        history.update(attempted=iterations, accepted=accepted,
                       rejected=iterations - accepted, invalid_or_unavailable=infeasible,
                       initial_cost=start_cost, best_cost=best_cost, convergence=convergence)
    return {truck: ops.copy() for truck, ops in best.items()}
