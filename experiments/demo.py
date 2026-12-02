"""Inject an unexpected closure after a van has actually entered its first road."""
import argparse
from heapq import heappop
from pathlib import Path
from main import BENCHMARK, ROOT, reference_plan
from src.exporter import export, write_json
from src.models import CaseData, read_json
from src.routing import Router
from src.simulation import Replay


def demo(output: Path) -> dict:
    """Replay a standalone case, injecting X_D after the first departures."""
    source = "edge_single_transfer"
    raw = read_json(BENCHMARK / "cases" / f"{source}.json")
    raw["id"] = "demo_unexpected_closure"
    case = CaseData.from_dict(raw)
    plan = reference_plan(BENCHMARK / "results" / "solutions" / f"{source}.greedy.json")
    replay = Replay(case, plan, Router(case), "time", False)
    while replay.queue and replay.queue[0][0] == 0:
        minute, truck = heappop(replay.queue)
        replay.advance(minute, truck)
    if not replay.vans["v0"].edge:
        raise RuntimeError("The demo van must be in transit before injection")

    # The event enters the simulation here, after the first edge was committed.
    event = {"at_minute": 1, "edge_ids": ["X_D", "D_X"]}
    replay.close(event)
    while replay.queue:
        minute, truck = heappop(replay.queue)
        replay.advance(minute, truck)
    raw["events"] = [event]
    replay_case = output / "case.json"
    write_json(replay_case, raw)
    return export(output, replay_case, plan, replay.result())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "live_demo")
    args = parser.parse_args()
    metrics = demo(args.output)
    for event in read_json(args.output / "event_log.json"):
        if event["type"] in ("initial_paths", "road_closure", "local_replan", "van_complete"):
            print(event)
    print(f"complete={metrics['complete']} distance={metrics['distance_km']:.2f} km "
          f"makespan={metrics['makespan_minutes']:.2f} min")
    raise SystemExit(0 if metrics["complete"] else 1)


if __name__ == "__main__":
    main()
