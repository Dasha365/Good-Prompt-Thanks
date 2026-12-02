"""Improve a feasible route suffix or reconstruct it from the live snapshot."""
from .annealing import balanced_blocks, optimize
from .models import CaseData, Plan, Snapshot
from .routing import Router
from .scoring import Scorer, cost, score_plan

CARGO_SEARCH_LIMIT = 256
ADAPTIVE_ITERATIONS = 96


class RecoveryBuilder:
    """Assign existing cargo before constructing new pickup/drop pairs."""

    def __init__(self, case, snapshot, router, active, must_keep):
        self.case = case
        self.snapshot = snapshot
        self.router = router
        self.active = sorted(active)
        self.must_keep = must_keep
        self.scorer = Scorer(case, snapshot, router)
        self.budget = CARGO_SEARCH_LIMIT
        self.cargo_assigned = False
        self.prefix_repair_failed = False

    def build(self):
        plan = {truck: [] for truck in self.case.trucks}
        balance = self.snapshot.imbalances(self.case)
        for cargo, remaining in self._cargo_plans(plan, balance, self.snapshot.loads.copy()):
            self.cargo_assigned = True
            for time_first in (False, True):
                candidate = self._extend_pairs(cargo, remaining, time_first)
                if candidate is None or not self.scorer.evaluate(candidate).feasible:
                    continue
                repaired = self._fill_required(candidate)
                if repaired is not None:
                    return repaired, None
                self.prefix_repair_failed = True
        if self.budget == 0:
            return None, "Onboard cargo search limit reached"
        if self.prefix_repair_failed:
            return None, "Cannot assign feasible work to every van with an unfinished traversal"
        if self.cargo_assigned:
            return None, "Cannot construct complete pickup/drop routes within the deadline"
        return None, "Cannot deliver all onboard cargo on reachable roads within the deadline"

    def _cargo_plans(self, plan, balance, loads):
        if not any(loads.values()):
            yield {truck: ops.copy() for truck, ops in plan.items()}, balance.copy()
            return
        if self.budget <= 0:
            return
        self.budget -= 1

        # Feasibility of a delivery depends on its destination, not the number
        # unloaded there, as long as that number fits the remaining load.
        by_truck = {}
        deficits = sorted(station for station, amount in balance.items() if amount < 0)
        for truck in self.active:
            if not loads[truck]:
                continue
            ops = tuple(plan[truck])
            choices = []
            for station in deficits:
                maximum = min(loads[truck], -balance[station])
                trial = self.scorer.prefix(truck, (*ops, (station, -maximum)))
                if trial.feasible:
                    choices.append((trial.distance_km, trial.finish_minute, station, maximum))
            by_truck[truck] = sorted(choices)

        truck = min(by_truck, key=lambda truck: (len(by_truck[truck]), truck))
        for _, _, station, maximum in by_truck[truck]:
            for count in range(maximum, 0, -1):
                if self.budget <= 0:
                    return
                plan[truck].append((station, -count))
                balance[station] += count
                loads[truck] -= count
                yield from self._cargo_plans(plan, balance, loads)
                loads[truck] += count
                balance[station] -= count
                plan[truck].pop()

    def _extend_pairs(self, cargo, remaining, time_first):
        plan = {truck: ops.copy() for truck, ops in cargo.items()}
        balance = remaining.copy()
        scorer = Scorer(self.case, self.snapshot, self.router, "time") if time_first else self.scorer
        current = {truck: scorer.route(truck, tuple(plan[truck])) for truck in self.active}
        while any(balance.values()):
            sources = sorted(station for station, amount in balance.items() if amount > 0)
            deficits = sorted(station for station, amount in balance.items() if amount < 0)
            best = None
            for truck in self.active:
                previous = current[truck]
                for source in sources:
                    for destination in deficits:
                        count = min(self.case.trucks[truck]["capacity"],
                                    balance[source], -balance[destination])
                        pair = ((source, count), (destination, -count))
                        trial = scorer.route(truck, (*plan[truck], *pair))
                        if not trial.feasible:
                            continue
                        delta = (trial.distance_km - previous.distance_km) / count
                        order = (trial.finish_minute, delta) if time_first else (delta, trial.finish_minute)
                        key = (*order, truck, source, destination)
                        if best is None or key < best[0]:
                            best = key, truck, pair, trial
            if best is None:
                return None
            _, truck, pair, current[truck] = best
            plan[truck].extend(pair)
            for station, change in pair:
                balance[station] -= change
        return plan

    def _fill_required(self, plan):
        missing = sorted(truck for truck in self.must_keep if not plan[truck])
        if not missing:
            return plan
        recipient = missing[0]
        for donor in self.active:
            if donor == recipient:
                continue
            ops = plan[donor]
            for start, end in balanced_blocks(ops):
                suffix = ops[:start] + ops[end:]
                if donor in self.must_keep and not suffix:
                    continue
                moved = plan | {donor: suffix, recipient: ops[start:end]}
                if self.scorer.evaluate(moved).feasible:
                    repaired = self._fill_required(moved)
                    if repaired is not None:
                        return repaired
        return None


def reoptimize(case: CaseData, snapshot: Snapshot, remaining: Plan, router: Router,
               *, seed: int = 42, active=None, must_keep=(), diagnostics=None) -> Plan | None:
    """Return a strictly improved or recovered plan, with optional diagnostics."""
    active = set(case.trucks if active is None else active)
    must_keep = set(must_keep)
    diagnostics = {} if diagnostics is None else diagnostics
    diagnostics.update(attempted=True, recovery_needed=False, recovery_succeeded=False)
    previous = score_plan(case, snapshot, remaining, router)
    eligible = (not any(ops for truck, ops in remaining.items() if truck not in active)
                and all(remaining.get(truck) for truck in must_keep))
    recovery = not (previous.feasible and eligible)
    diagnostics.update(previous_feasible=previous.feasible, recovery_needed=recovery,
                       previous_reason=previous.reason)
    if sum(snapshot.imbalances(case).values()) + sum(snapshot.loads.values()) != 0:
        diagnostics.update(status="failed", reason="Snapshot violates scooter conservation")
        return None
    if (not active <= case.trucks.keys() or not must_keep <= active
            or any(load for truck, load in snapshot.loads.items() if truck not in active)):
        diagnostics.update(status="failed", reason="Invalid active vans or cargo on an inactive van")
        return None

    if (any(stock < 0 for stock in snapshot.stock.values())
            or any(not 0 <= load <= case.trucks[truck]["capacity"]
                   for truck, load in snapshot.loads.items())):
        diagnostics.update(status="failed", reason="Snapshot contains invalid stock or van loads")
        return None

    incumbent = remaining
    if recovery:
        incumbent, reason = RecoveryBuilder(case, snapshot, router, active, must_keep).build()
        if incumbent is None:
            diagnostics.update(status="failed", reason=reason)
            return None
        assert score_plan(case, snapshot, incumbent, router).feasible
    candidate = optimize(case, snapshot, incumbent, router, seed=seed, iterations=ADAPTIVE_ITERATIONS,
                         active=active, must_keep=must_keep)
    changed = score_plan(case, snapshot, candidate, router)
    if (not changed.feasible or any(candidate[truck] for truck in case.trucks.keys() - active)
            or any(not candidate[truck] for truck in must_keep)):
        diagnostics.update(status="failed", reason=changed.reason or "Candidate violates active van constraints")
        return None
    if recovery or cost(changed, case.deadline_minutes) < cost(previous, case.deadline_minutes):
        diagnostics.update(status="accepted", reason=None, recovery_succeeded=recovery)
        return candidate
    diagnostics.update(status="skipped", reason="No strict improvement to the feasible suffix")
    return None
