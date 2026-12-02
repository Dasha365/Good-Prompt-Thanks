"""Feasibility and distance-first forecasts under known road conditions."""
from functools import lru_cache, partial
from .models import CaseData, EPS, Operation, Plan, PlanEval, RouteEval, Snapshot
from .routing import Router


class Scorer:
    """Reuse unchanged route forecasts within one planning snapshot."""
    def __init__(self, case: CaseData, snapshot: Snapshot, router: Router, policy="auto"):
        self.case, self.snapshot, self.router = case, snapshot, router
        self.modes = ("distance", "time") if policy == "auto" else (policy,)
        if any(mode not in ("distance", "time") for mode in self.modes):
            raise ValueError(f"Unknown routing policy {policy}")
        self.route = lru_cache(maxsize=4096)(self._route)
        self.prefix = lru_cache(maxsize=4096)(partial(self._route, require_empty=False))

    def _route(self, truck: str, ops: tuple[Operation, ...], *, require_empty=True) -> RouteEval:
        """Check a route, or a staged prefix that may leave cargo on board."""
        case, snapshot = self.case, self.snapshot
        if truck not in case.trucks:
            return RouteEval(False, reason=f"Unknown truck {truck}")
        capacity = case.trucks[truck]["capacity"]
        load = snapshot.loads[truck]
        if not 0 <= load <= capacity:
            return RouteEval(False, reason=f"{truck}: invalid initial load")
        for station, amount in ops:
            if station not in case.stations or type(amount) is not int or not amount:
                return RouteEval(False, reason=f"{truck}: invalid station or quantity")
            load += amount
            if not 0 <= load <= capacity:
                return RouteEval(False, reason=f"{truck}: load outside capacity")
        if require_empty and load:
            return RouteEval(False, reason=f"{truck}: nonempty final load")
        for mode in self.modes:
            node, minute = snapshot.nodes[truck], snapshot.ready_at[truck]
            legs = []
            for station, _ in ops:
                target = case.stations[station]["node_id"]
                path = self.router.find_path(node, target, snapshot.closed_edges, mode)
                if path is None:
                    break
                legs.append(path)
                minute += path.travel_minutes
                node = target
            else:
                if minute <= case.deadline_minutes + EPS:
                    return RouteEval(True, minute, sum(p.distance_km for p in legs), legs, mode)
        return RouteEval(False, reason=f"{truck}: unreachable route or deadline exceeded")

    def evaluate(self, plan: Plan) -> PlanEval:
        """Validate all station quantities and all van routes."""
        if plan.keys() - self.case.trucks.keys():
            return PlanEval(False, reason="Unknown truck")
        if any(stock < 0 for stock in self.snapshot.stock.values()):
            return PlanEval(False, reason="Negative station inventory")
        remaining = self.snapshot.imbalances(self.case)
        routes = {}
        for truck in self.case.trucks:
            ops = plan.get(truck, [])
            for station, amount in ops:
                if station not in remaining or type(amount) is not int or not amount:
                    return PlanEval(False, reason=f"{truck}: invalid station or quantity")
                balance = remaining[station]
                if not min(0, balance) <= amount <= max(0, balance):
                    return PlanEval(False, reason=f"{station}: operation exceeds imbalance")
                remaining[station] -= amount
            route = self.route(truck, tuple(ops))
            if not route.feasible:
                return PlanEval(False, reason=route.reason)
            routes[truck] = route
        if any(remaining.values()):
            return PlanEval(False, reason="Remaining station imbalance")
        return PlanEval(True, sum(r.distance_km for r in routes.values()),
                        max((r.finish_minute for r in routes.values()), default=0), routes)


def score_route(case: CaseData, snapshot: Snapshot, truck_id: str,
                ops: list[Operation], router: Router, policy: str = "auto") -> RouteEval:
    """Forecast one complete van route."""
    return Scorer(case, snapshot, router, policy).route(truck_id, tuple(ops))


def score_plan(case: CaseData, snapshot: Snapshot, plan: Plan,
               router: Router, policy: str = "auto") -> PlanEval:
    """Forecast the complete plan on the snapshot's graph."""
    return Scorer(case, snapshot, router, policy).evaluate(plan)


def cost(evaluation: PlanEval, horizon: float) -> float:
    """Give integer meters priority over completion time."""
    if not evaluation.feasible:
        return float("inf")
    return round(1000 * evaluation.distance_km) + evaluation.makespan_minutes / (horizon + 1)
