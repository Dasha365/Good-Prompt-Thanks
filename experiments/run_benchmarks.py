"""Run manifest scenarios and checkpoint verified rows individually."""
import argparse
import csv
import hashlib
from pathlib import Path
from main import BENCHMARK, ROOT, solve
from src.models import read_json

FIELDS = ("case_id", "difficulty", "period", "mode", "complete", "reason",
          "unmet_target", "distance_km", "makespan_minutes", "runtime_ms",
          "local_replans", "global_replans", "seed", "iterations", "attempted",
          "accepted", "rejected", "invalid_or_unavailable", "initial_cost", "best_cost",
          "improvement_steps")


def run(args) -> None:
    """Append one checkpoint per case, resuming only the same configuration."""
    manifest = read_json(BENCHMARK / "manifest.json")
    rows = [r for r in manifest["cases"]
            if (not args.difficulty or r["difficulty"] in args.difficulty)
            and (not args.case_id or r["id"] in args.case_id)]
    if not rows:
        raise ValueError("No matching manifest entries")
    output = args.output / args.mode
    output.mkdir(parents=True, exist_ok=True)
    table = output / "cases.csv"
    completed = set()
    budget = args.iterations if args.mode in ("sa", "adaptive") else 0
    if table.exists():
        with table.open(newline="", encoding="utf-8") as existing:
            for row in csv.DictReader(existing):
                if (row["mode"], int(row["seed"]), int(row["iterations"])) != (args.mode, args.seed, budget):
                    raise ValueError("Output contains a different experiment configuration")
                completed.add(row["case_id"])
    with table.open("a", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        if stream.tell() == 0:
            writer.writeheader()
        for index, row in enumerate(rows, 1):
            case_id = row["id"]
            if case_id in completed:
                continue
            path = BENCHMARK / row["file"]
            if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                raise ValueError(f"{case_id}: benchmark input differs from manifest")
            metrics = solve(path, output / "cases" / case_id, args.mode, args.iterations,
                            args.seed, detailed=args.details)
            writer.writerow(dict(metrics, case_id=case_id, difficulty=row["difficulty"],
                                 period=row["period"], mode=args.mode, iterations=budget, seed=args.seed))
            stream.flush()
            if index % 25 == 0 or index == len(rows) or len(rows) <= 12:
                print(f"{args.mode} {index}/{len(rows)} {case_id}", flush=True)
    print(f"{args.mode} checkpoint: {table}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("reference", "greedy", "sa", "adaptive"), required=True)
    parser.add_argument("--difficulty", action="append", choices=("easy", "medium", "hard", "edge"))
    parser.add_argument("--case-id", action="append")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--iterations", type=int, default=2000)
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "suite")
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    if args.iterations < 0:
        parser.error("--iterations must be nonnegative")
    run(args)


if __name__ == "__main__":
    main()
