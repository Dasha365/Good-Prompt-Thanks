"""Summarize complete cases and compare only jointly successful scenarios."""
import argparse
import csv
from pathlib import Path
from statistics import mean, median
from main import ROOT
from src.exporter import write_json


def load_table(path):
    with path.open(newline="", encoding="utf-8") as source:
        return {r["case_id"]: r for r in csv.DictReader(source)}


def summarize(rows):
    complete = [r for r in rows if r["complete"] == "True"]
    result = dict(evaluated=len(rows), complete=len(complete),
                  completion_rate=len(complete) / len(rows) if rows else None,
                  local_replans=sum(int(r["local_replans"]) for r in rows),
                  global_replans=sum(int(r["global_replans"]) for r in rows))
    for name in ("distance_km", "makespan_minutes", "runtime_ms",
                 "initial_cost", "best_cost", "attempted", "accepted", "rejected",
                 "improvement_steps"):
        population = complete if name in ("distance_km", "makespan_minutes") else rows
        numbers = [float(r[name]) for r in population if r[name]]
        if numbers:
            result[name] = dict(mean=mean(numbers), median=median(numbers), total=sum(numbers))
    return result


def compare(directory):
    """Report each configuration and an intersection comparison against reference."""
    tables = {p.parent.name: load_table(p) for p in sorted(directory.glob("*/cases.csv"))}
    if not tables:
        raise ValueError("No benchmark tables found")
    common = set.intersection(*({i for i, row in table.items() if row["complete"] == "True"}
                                for table in tables.values()))
    report = {"common_success_count": len(common), "modes": {}}
    for mode, table in tables.items():
        rows = list(table.values())
        paired = [table[i] for i in sorted(common)]
        result = dict(overall=summarize(rows), common=summarize(paired), by_difficulty={
            difficulty: summarize([r for r in rows if r["difficulty"] == difficulty])
            for difficulty in sorted({r["difficulty"] for r in rows})
        })
        if common and "reference" in tables:
            baseline = sum(float(tables["reference"][i]["distance_km"]) for i in sorted(common))
            current = sum(float(r["distance_km"]) for r in paired)
            result["distance_improvement_percent"] = 100 * (baseline - current) / baseline if baseline else None
            percentages = [(b - float(table[i]["distance_km"])) * 100 / b
                           for i in sorted(common)
                           if (b := float(tables["reference"][i]["distance_km"])) > 0]
            result["mean_nonzero_case_improvement_percent"] = mean(percentages) if percentages else None
        report["modes"][mode] = result
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "results" / "suite")
    args = parser.parse_args()
    report = compare(args.input)
    write_json(args.input / "summary.json", report)
    print(f"Common successful cases: {report['common_success_count']}")
    for mode, values in report["modes"].items():
        overall = values["overall"]
        print(f"{mode}: {overall['complete']}/{overall['evaluated']} complete")


if __name__ == "__main__":
    main()
