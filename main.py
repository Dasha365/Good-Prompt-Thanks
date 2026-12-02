"""ScooterFlow command-line pipeline."""
import argparse
from pathlib import Path
from time import perf_counter
from src.annealing import optimize
from src.exporter import export, validate
from src.greedy import build_initial_plan
from src.models import initial_snapshot, load_case, read_json
from src.routing import Router
from src.simulation import simulate

ROOT = Path(__file__).resolve().parent
BENCHMARK = ROOT / "benchmarks_v2"


def reference_plan(path: Path) -> dict:
    """Read archived Reference Greedy stop assignments for comparison."""
    return {row["truck_id"]: [(s["station_id"], s.get("pickup", 0) - s.get("drop", 0))
                              for s in row["stops"]]
            for row in read_json(path)["routes"]}


def solve(case_path: Path, output: Path, mode="greedy", iterations=2000, seed=42,
          *, detailed=True, show_events=False, use_global=True) -> dict:
    """Build, simulate, export and independently validate a single case."""
    start = perf_counter()
    case, closures = load_case(case_path)
    snapshot = initial_snapshot(case)
    router = Router(case)
    history = None
    if mode == "reference":
        plan = reference_plan(BENCHMARK / "results" / "solutions" / f"{case.id}.greedy.json")
    else:
        plan = build_initial_plan(case, snapshot, router)
        if plan is not None and mode in ("sa", "adaptive"):
            history = {}
            plan = optimize(case, snapshot, plan, router, seed=seed, iterations=iterations,
                            history=history)
    result = simulate(case, closures, plan or {}, router,
                      adaptive=mode == "adaptive" and use_global,
                      policy="time" if mode == "reference" else "auto", seed=seed)
    if plan is None:
        result.reason = result.metrics["reason"] = "construction_failed: " + str(result.reason)
    metrics = export(output, case_path, plan or {}, result, history, detailed=detailed)
    metrics["runtime_ms"] = 1000 * (perf_counter() - start)
    if history is not None:
        metrics.update({key: value for key, value in history.items() if key != "convergence"})
        metrics["improvement_steps"] = len(history["convergence"]) - 1
    if show_events:
        for event in result.event_log:
            if event["type"] in ("initial_paths", "road_closure", "local_replan", "van_complete"):
                print(event)
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("solve")
    run.add_argument("--case", type=Path, required=True)
    run.add_argument("--mode", choices=("greedy", "sa", "adaptive", "reference"), default="greedy")
    run.add_argument("--iterations", type=int, default=2000)
    run.add_argument("--seed", type=int, default=42)
    run.add_argument("--output", type=Path, default=ROOT / "results" / "solve")
    run.add_argument("--show-events", action="store_true")
    run.add_argument("--global-replanning", action=argparse.BooleanOptionalAction, default=True)
    check = commands.add_parser("validate")
    check.add_argument("--case", type=Path, required=True)
    check.add_argument("--solution", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "validate":
            metrics = validate(args.case, args.solution)
        else:
            metrics = solve(args.case, args.output, args.mode, args.iterations, args.seed,
                            show_events=args.show_events, use_global=args.global_replanning)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"Error: {error}\n")
    print(f"complete={metrics['complete']}  distance={metrics['distance_km']:.4f} km  "
          f"makespan={metrics['makespan_minutes']:.4f} min  unmet={metrics['unmet_target']}")
    if metrics.get("reason"):
        print(metrics["reason"])
    raise SystemExit(0 if metrics["complete"] else 1)


if __name__ == "__main__":
    main()
