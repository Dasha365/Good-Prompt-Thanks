"""Parallel chronological replay with local routing on closure updates."""
from dataclasses import dataclass, field
from heapq import heappop, heappush
from time import perf_counter
from .models import CaseData, EPS, Plan, RouteEval, SimResult, Snapshot, initial_snapshot
from .routing import Router
from .scoring import score_plan, score_route


@dataclass
class VanState:
    node: str
    load: int
    distance: float = 0
    ready: float = 0
    stop_index: int = 0
    leg_index: int = 0
    edge: str | None = None
    departed: float = 0
    forecast: RouteEval | None = None
    forecast_start: int = 0
    changed: bool = False
    done: bool = False
    leg_prefix: list[str] = field(default_factory=list)
    stops: list[dict] = field(default_factory=list)
    traversals: list[dict] = field(default_factory=list)

    def remaining_paths(self) -> list[list[str]]:
        """Return as-yet-unentered edges for each residual stop."""
        if self.forecast is None:
            return []
        legs = self.forecast.legs[self.stop_index - self.forecast_start:]
        return [list(leg.edge_ids[self.leg_index if i == 0 else 0:])
                for i, leg in enumerate(legs)]


class Replay:
    def __init__(self, case, plan, router, policy, adaptive, seed=42):
        self.case, self.router, self.policy = case, router, policy
        self.adaptive = adaptive
        self.seed = seed
        self.global_replans = 0
        self.global_replan_attempts = 0
        self.recovery_attempts = 0
        self.recovery_successes = 0
        self.plan = {v: list(ops) for v, ops in plan.items()}
        snapshot = initial_snapshot(case)
        self.stock = snapshot.stock
        self.vans = {v: VanState(snapshot.nodes[v], snapshot.loads[v]) for v in case.trucks}
        self.closed = frozenset()
        self.log = []
        self.queue = []
        self.replans = 0
        self.errors = []
        self.initial = score_plan(case, snapshot, plan, router, policy)
        if not self.initial.feasible:
            self.errors.append(self.initial.reason)
            return
        for truck, state in self.vans.items():
            state.forecast = self.initial.routes[truck]
            self.record("initial_paths", 0.0, truck_id=truck, node=state.node,
                        paths=state.remaining_paths(), load=state.load,
                        mode=state.forecast.mode)
            heappush(self.queue, (0.0, truck))

    def record(self, kind, minute, **fields):
        self.log.append(dict(type=kind, at_minute=minute, **fields))

    def close(self, event):
        minute = event["at_minute"]
        newly_closed = frozenset(event["edge_ids"]) - self.closed
        self.closed |= newly_closed
        self.record("road_closure", minute, closed_edge_ids=sorted(newly_closed),
                    scheduled_minute=event.get("scheduled_minute", minute))
        if not newly_closed:
            return
        affected = False
        for state in self.vans.values():
            if not state.done:
                state.changed = True
                affected |= any(newly_closed.intersection(path)
                                for path in state.remaining_paths())
        if affected and self.adaptive and self.policy == "auto":
            self.global_update(minute)

    def global_update(self, minute):
        from .adaptive import reoptimize

        active = {truck for _, truck in self.queue}
        if not active:
            return
        nodes = {v: self.case.edges[s.edge]["to"] if s.edge else s.node
                 for v, s in self.vans.items()}
        ready = {v: s.ready for v, s in self.vans.items()}
        snap = Snapshot(self.stock.copy(), nodes, {v: s.load for v, s in self.vans.items()},
                        ready, self.closed)
        before = {v: self.plan.get(v, [])[s.stop_index:] for v, s in self.vans.items()}
        # Idle vans cannot restart later: the evaluator has no waiting field.
        must_keep = {v for v in active if self.vans[v].edge or self.vans[v].leg_prefix}
        diagnostics = {}
        started = perf_counter()
        after = reoptimize(self.case, snap, before, self.router,
                           seed=self.seed, active=active, must_keep=must_keep,
                           diagnostics=diagnostics)
        elapsed_ms = (perf_counter() - started) * 1000
        self.global_replan_attempts += 1
        self.recovery_attempts += int(diagnostics["recovery_needed"])
        self.recovery_successes += int(diagnostics["recovery_succeeded"])
        details = dict(before=before, after=after, loads=snap.loads, ready_at=ready, nodes=nodes,
                       stock=snap.stock, closed_edges=sorted(snap.closed_edges),
                       active=sorted(active), must_keep=sorted(must_keep),
                       in_transit={v: s.edge for v, s in self.vans.items() if s.edge},
                       leg_prefixes={v: s.leg_prefix.copy() for v, s in self.vans.items()},
                       planning_ms=elapsed_ms, **diagnostics)
        if after is None:
            event = "global_replan_" + diagnostics["status"]
            self.record(event, minute, **details)
            return
        for truck in active:
            state = self.vans[truck]
            ops = self.plan.setdefault(truck, [])
            ops[state.stop_index:] = after[truck]
        self.global_replans += 1
        self.record("global_replan", minute, **details)

    def refresh(self, truck, state, minute):
        old = state.remaining_paths()
        snapshot = Snapshot(self.stock, {truck: state.node}, {truck: state.load},
                            {truck: minute}, self.closed)
        ops = self.plan.get(truck, [])[state.stop_index:]
        forecast = score_route(self.case, snapshot, truck, ops, self.router, self.policy)
        state.forecast = forecast
        state.forecast_start = state.stop_index
        state.leg_index = 0
        state.changed = False
        new = state.remaining_paths()
        affected = sorted(self.closed.intersection(edge for leg in old for edge in leg))
        if old != new or affected or not forecast.feasible:
            self.replans += 1
            self.record("local_replan", minute, truck_id=truck, node=state.node,
                        station_id=ops[0][0] if ops else None, load=state.load,
                        closed_edge_ids=affected, old_paths=old, new_paths=new,
                        old_edge_ids=old[0] if old else [],
                        new_edge_ids=new[0] if new else [], reason=forecast.reason)
        if not forecast.feasible:
            self.fail(truck, state, minute, forecast.reason)
        return forecast.feasible

    def fail(self, truck, state, minute, reason):
        self.errors.append(reason)
        state.done = True
        self.record("van_failed", minute, truck_id=truck, node=state.node,
                    load=state.load, reason=reason)

    def advance(self, minute, truck):
        state = self.vans[truck]
        state.ready = minute
        if state.edge is not None:
            state.node = self.case.edges[state.edge]["to"]
            self.record("edge_arrival", minute, truck_id=truck, edge_id=state.edge,
                        node=state.node, load=state.load)
            state.edge = None
        if state.changed and not self.refresh(truck, state, minute):
            return
        operations = self.plan.get(truck, [])
        while state.stop_index < len(operations):
            station, amount = operations[state.stop_index]
            leg = state.forecast.legs[state.stop_index - state.forecast_start]
            if state.leg_index < len(leg.edge_ids):
                self.depart(minute, truck, state, leg.edge_ids[state.leg_index])
                return
            if not self.serve(minute, truck, state, station, amount):
                return
        state.done = True
        self.record("van_complete", minute, truck_id=truck, node=state.node,
                    load=state.load, distance_km=state.distance)

    def depart(self, minute, truck, state, eid):
        edge = self.case.edges[eid]
        distance, duration = self.router.weights[eid]
        arrival = minute + duration
        if eid in self.closed or edge["from"] != state.node or arrival > self.case.deadline_minutes + EPS:
            self.fail(truck, state, minute, f"{truck}: invalid traversal of {eid}")
            return
        state.edge, state.departed, state.ready = eid, minute, arrival
        state.distance += distance
        state.leg_index += 1
        state.leg_prefix.append(eid)
        traversal = dict(edge_id=eid, depart_minute=minute, arrive_minute=arrival,
                         source=state.node, target=edge["to"], load=state.load)
        state.traversals.append(traversal)
        self.record("edge_departure", minute, truck_id=truck, **traversal)
        heappush(self.queue, (arrival, truck))

    def serve(self, minute, truck, state, station, amount):
        record = self.case.stations[station]
        balance = self.stock[station] - record["target"]
        load = state.load + amount
        if (state.node != record["node_id"]
                or not 0 <= load <= self.case.trucks[truck]["capacity"]
                or not min(0, balance) <= amount <= max(0, balance)):
            self.fail(truck, state, minute, f"{truck}: invalid operation at {station}")
            return False
        state.load = load
        self.stock[station] -= amount
        key = "pickup" if amount > 0 else "drop"
        state.stops.append(dict(station_id=station, edge_ids=state.leg_prefix, **{key: abs(amount)}))
        state.leg_prefix = []
        state.leg_index = 0
        state.stop_index += 1
        self.record("pickup" if amount > 0 else "drop_off", minute, truck_id=truck,
                    station_id=station, node=state.node, amount=amount,
                    load=state.load, stock=self.stock[station])
        return True

    def result(self):
        missing = {s: row["target"] - self.stock[s] for s, row in self.case.stations.items()}
        loads = {t: v.load for t, v in self.vans.items()}
        complete = (not self.errors and not any(missing.values()) and not any(loads.values())
                    and all(v.stop_index == len(self.plan.get(t, [])) for t, v in self.vans.items()))
        reason = None if complete else ("; ".join(self.errors) or "Incomplete redistribution")
        solution = {"routes": [{"truck_id": t, "stops": v.stops}
                               for t, v in self.vans.items()]} if complete else None
        sheets = {t: dict(stops=v.stops, traversals=v.traversals, finish_minute=v.ready,
                          distance_km=v.distance, final_load=v.load,
                          remaining_operations=self.plan.get(t, [])[v.stop_index:])
                  for t, v in self.vans.items()}
        metrics = dict(complete=complete, distance_km=sum(v.distance for v in self.vans.values()),
                       makespan_minutes=max((v.ready for v in self.vans.values()), default=0),
                       unmet_target=sum(max(0, n) for n in missing.values()),
                       final_stock=self.stock, final_loads=loads, local_replans=self.replans,
                       global_replans=self.global_replans, global_replan_attempts=self.global_replan_attempts,
                       recovery_attempts=self.recovery_attempts, recovery_successes=self.recovery_successes,
                       recovery_failures=self.recovery_attempts-self.recovery_successes,
                       reason=reason, route_sheets=sheets)
        return SimResult(complete, solution, metrics, self.log, reason)


def simulate(case: CaseData, events: list[dict], plan: Plan, router: Router,
             *, adaptive: bool = False, policy: str = "auto", seed: int = 42) -> SimResult:
    """Merge scheduled closures with queue arrivals, giving closures the EPS tie."""
    replay = Replay(case, plan, router, policy, adaptive, seed)
    ordered = iter(sorted(events, key=lambda event: event["at_minute"]))
    closure = next(ordered, None)
    while replay.queue:
        minute, truck = replay.queue[0]
        if closure is not None and closure["at_minute"] <= minute + EPS:
            # The evaluator observes closures within EPS at the pending arrival.
            if closure["at_minute"] > minute:
                closure = dict(closure, at_minute=minute, scheduled_minute=closure["at_minute"])
            replay.close(closure)
            closure = next(ordered, None)
        else:
            heappop(replay.queue)
            replay.advance(minute, truck)
    return replay.result()
