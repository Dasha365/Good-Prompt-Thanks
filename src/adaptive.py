"""Optional residual SA from a feasible suffix after a road closure."""
from .annealing import optimize
from .models import CaseData, Plan, Snapshot
from .routing import Router
from .scoring import cost, score_plan


def reoptimize(case: CaseData, snapshot: Snapshot, remaining: Plan, router: Router,
               *, seed: int = 42, active=None, must_keep=()) -> Plan | None:
    """Accept an improvement on the known graph; infeasible recovery is unavailable."""
    previous = score_plan(case, snapshot, remaining, router)
    if not previous.feasible:
        return None
    candidate = optimize(case, snapshot, remaining, router, seed=seed, iterations=96,
                         active=active, must_keep=must_keep)
    changed = score_plan(case, snapshot, candidate, router)
    if changed.feasible and cost(changed, case.deadline_minutes) < cost(previous, case.deadline_minutes):
        return candidate
    return None
