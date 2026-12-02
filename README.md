# ScooterFlow

ScooterFlow moves scooters between city stations using an independently implemented distance-first Greedy planner, Simulated Annealing, and A* routing. The simulator runs vans in parallel and replans from the next accessible graph vertex when roads close. Every successful solution is replayed by the unchanged benchmark evaluator.

## Run locally

From the `ScooterFlow` directory, use Python 3.10 or later. The solver and tests require only the standard library. The official benchmark archive is already unpacked.

```sh
python main.py solve --case benchmarks_v2/cases/easy_morning_s11.json --mode greedy --output results/easy
python main.py solve --case benchmarks_v2/cases/hard_morning_s11.json --mode sa --iterations 2000 --seed 42 --output results/hard
python main.py solve --case benchmarks_v2/cases/hard_morning_s11.json --mode adaptive --iterations 200 --seed 42 --output results/adaptive_example
python main.py validate --case benchmarks_v2/cases/hard_morning_s11.json --solution results/hard/solution.json
python -m unittest discover -s tests -v
python -m unittest discover -s benchmarks_v2 -v
```

Use `--no-global-replanning` to run `adaptive` with local replanning only. `--show-events` prints forecasts, closures, reroutes and final van state. A failed solve exits with code 1 and saves diagnostic metrics.

## Closure demonstration

```sh
python -m experiments.demo
python main.py solve --case benchmarks_v2/cases/edge_closure_detour.json --mode reference --show-events --output results/demo
```

The first command starts the vans, injects a closure during transit, then saves a standalone case and validated solution under `results/live_demo`. It finishes in 8 minutes with 3.4 km of travel. The second runs the official two-van reference stop plan and finishes in 8 minutes with 4.9 km of travel. Open `visualization/vizualizator.html` and load a Case JSON, its `solution.json`, and optionally its `reroutes.json`. Saved event logs contain the simulator's own decisions and actual movements.

## Inputs and outputs

Case JSON lists directed roads, nodes, period-specific travel times, station inventories and targets, trucks, the deadline, and closure events. The loader passes closures separately to the simulator. The planner uses ordered lists of signed station operations for each van. A positive integer picks up scooters and a negative integer drops them off.

- `solution.json` contains truck routes and stops with explicit actual `edge_ids`, including empty lists.
- `allocation_plan.json` contains the initial assignment before dynamic replanning.
- `route_sheets.json` contains realized stops, traversals, times and remaining operations.
- `event_log.json` records planned paths, departures, arrivals, station changes, closures and reroutes.
- `reroutes.json` supplies the original visualizer's optional reroute markers.
- `metrics.json` contains verified distance, makespan, final stock and loads, replanning counts and failures.
- `optimization_history.json` contains initial and best static costs, mutation counts and incumbent changes when SA was run.

## Experiments

```sh
python -m experiments.run_benchmarks --mode reference --iterations 200 --seed 42
python -m experiments.run_benchmarks --mode greedy --iterations 200 --seed 42
python -m experiments.run_benchmarks --mode sa --iterations 200 --seed 42
python -m experiments.run_benchmarks --mode adaptive --iterations 200 --seed 42
python -m experiments.compare
```

Each mode checkpoints `results/suite/<mode>/cases.csv` and saves per-case verified solutions and metrics. The runner resumes by case ID for the same configuration. Use a new `--output` directory for a fresh measurement, `--difficulty edge` for the official controls, repeat `--case-id` to select scenarios, or add `--details` to save step-by-step logs. Pass the same directory to `experiments.compare --input` when using a custom output root. Reference means archived Reference Greedy stop assignments executed by ScooterFlow's fastest-path router and simulator with explicit paths. The original archive's automatic-routing CSV remains in the archive.

## Architecture and limitations

`src/models.py` defines shared contracts. `routing.py` computes paths, `scoring.py` validates known-graph forecasts, `greedy.py` builds feasible initial plans, and `annealing.py` and `adaptive.py` improve them. `simulation.py` executes routes and `exporter.py` writes and independently validates results. See [Algorithms](ALGORITHMS.md), [implementation notes](IMPLEMENTATION_NOTES.md), and [review packages](TEAM_RESPONSIBILITIES.md).

The route policy tries a shortest-distance plan and then a fastest-time plan for each van. It can miss feasible mixed-objective routes. Greedy can reach a dead end, and SA can converge to a local optimum. Closure events can invalidate a previously feasible route. The optional residual optimizer requires a feasible starting suffix. Waiting and interactive manual controls are outside the current implementation.

Project materials include the team technical specification and hybrid analysis, the Innopolis University Introduction to AI Week 14 lecture slides and uniform rules, and the original benchmark v2 bundle and HTML visualizer.
