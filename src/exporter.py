"""Write the strict replay and validate it with the unchanged evaluator."""
import json
from math import isclose
from pathlib import Path
from benchmarks_v2.benchmark import evaluate
from .models import Plan, SimResult, read_json

METRIC_TOLERANCE = 1e-8


def write_json(path: Path, data) -> None:
    """Replace a result only after its full JSON has been written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def validate(case_path: Path, solution_path: Path, metrics: dict | None = None) -> dict:
    """Replay strict paths independently and require completion and metric agreement."""
    raw, solution = read_json(case_path), read_json(solution_path)
    for route in solution.get("routes", []):
        if any("edge_ids" not in stop for stop in route["stops"]):
            raise ValueError("Every stop must provide explicit edge_ids")
    official = evaluate(raw, solution)
    targets = {s["id"]: s["target"] for s in raw["stations"]}
    if (not official["complete"] or official["unmet_target"]
            or official["final_stock"] != targets or any(r["load"] for r in official["routes"])):
        raise ValueError("Official evaluator found incomplete redistribution")
    if metrics is not None:
        for key in ("distance_km", "makespan_minutes"):
            if not isclose(official[key], metrics[key], rel_tol=0, abs_tol=METRIC_TOLERANCE):
                raise ValueError(f"Official {key} {official[key]} differs from simulation {metrics[key]}")
    return official


def export(output: Path, case_path: Path, plan: Plan, result: SimResult,
           history: dict | None = None, *, detailed: bool = True) -> dict:
    """Save executed paths and return independently verified metrics."""
    metrics = {key: value for key, value in result.metrics.items() if key != "route_sheets"}
    solution_path = output / "solution.json"
    if result.complete:
        write_json(solution_path, result.solution)
        try:
            validate(case_path, solution_path, metrics)
        except (ValueError, KeyError, TypeError) as error:
            solution_path.replace(output / "rejected_solution.json")
            metrics.update(complete=False, reason=f"Validation failed: {error}")
    else:
        solution_path.unlink(missing_ok=True)
    if detailed:
        write_json(output / "allocation_plan.json", plan)
        write_json(output / "route_sheets.json", result.metrics["route_sheets"])
        write_json(output / "event_log.json", result.event_log)
        reroutes = [{k: e[k] for k in ("at_minute", "truck_id", "station_id",
                                       "closed_edge_ids", "old_edge_ids", "new_edge_ids")}
                    | {"node_id": e["node"]} for e in result.event_log if e["type"] == "local_replan"]
        write_json(output / "reroutes.json", {"reroutes": reroutes})
        if history is not None:
            write_json(output / "optimization_history.json", history)
        else:
            (output / "optimization_history.json").unlink(missing_ok=True)
    write_json(output / "metrics.json", metrics)
    return metrics
