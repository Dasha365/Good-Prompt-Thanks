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

The `adaptive` mode can reconstruct an infeasible suffix after an affected closure. It allocates onboard cargo first, then rebuilds the remaining pickup/drop trips over open roads. Use `--no-global-replanning` to run `adaptive` with local replanning only. `--show-events` prints forecasts, closures, reroutes and final van state. A failed solve exits with code 1 and saves diagnostic metrics.

## INNO/FLOW visualization

From the project directory, start the local viewer:

```sh
python visualization_server.py
```

Open [the viewer on localhost](http://127.0.0.1:8765/). Choose one official scenario in **ScooterFlow benchmark** and click **Run ScooterFlow**. Python builds the initial Greedy plan, optimizes it with Simulated Annealing, routes with A*, and executes it through the Adaptive simulator with local and global replanning. The independent evaluator validates completed solutions. The browser displays the actual Python results and plays back the timestamped traversal sheets and event log. The four quick picks include the closure control and 8-, 24- and 64-node examples. The full manifest contains 1,000 selectable cases.

The Innopolis buildings and streets form the base map. Cases with 8, 24 and 64 nodes use the supplied `map_layouts.json` positions and its reference map image. Five-node control cases keep their original map layout. Node IDs keep the same locations across cases of the same size. Only edges present in the selected JSON are drawn. A two-way street shares one visual line. The layouts illustrate synthetic benchmark roads over the actual city basemap. The benchmark uses its original directed edges, distances, deadlines and closure events.

- Drag to pan. Scroll, pinch or double-click to zoom toward the cursor or gesture center.
- Swipe sideways with two fingers on a trackpad to rotate in 2D and 3D. A physical twist also rotates on devices whose browsers expose a native rotation gesture.
- In 3D, right-drag vertically or hold Shift while swiping up/down with two fingers to tilt. Ctrl + left-drag combines rotation and tilt in 3D, and rotates in 2D.
- Use **2D**, **3D orbit**, or the fit icon to change the view and refit the current benchmark.
- Select a rover and click **Follow selected** to keep it centered. Dragging or zooming exits follow mode.

The reference map is shown immediately while the viewer loads available OpenStreetMap geometry in the background. The viewer starts with an empty benchmark selection. Choose a rover to inspect its stops, directed edge IDs and traversal times. The final metrics and optimization chart come from the Python run. The activity feed reports recovery only if the simulator recorded it. The [benchmark replay viewer](visualization/benchmark_replay.html) can still load exported JSON files manually.

Frontend source is under `visualization/innoflow`. Run `python visualization/innoflow/build.py` after changing its modules to rebuild the bundled HTML. Camera limits, sensitivity, damping and animation duration are in `visualization/innoflow/src/camera.js`.

## Closure demonstration

```sh
python -m experiments.demo
python main.py solve --case benchmarks_v2/cases/edge_closure_detour.json --mode reference --show-events --output results/demo
```

The first command starts the vans, injects a closure during transit, then saves a standalone case and validated solution under `results/live_demo`. It finishes in 8 minutes with 3.4 km of travel. The second runs the official two-van reference stop plan and finishes in 8 minutes with 4.9 km of travel. Open the [benchmark replay viewer](visualization/benchmark_replay.html) and load a Case JSON, its `solution.json`, and optionally its `reroutes.json`. Saved event logs contain the simulator's own decisions and actual movements.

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
python -m experiments.run_benchmarks --mode adaptive --iterations 200 --seed 42 --output results/recovery_suite
python -m experiments.compare
python -m experiments.compare --input results/recovery_suite
```

Each mode checkpoints `results/suite/<mode>/cases.csv` and saves per-case verified solutions and metrics. The runner resumes by case ID for the same configuration. Use a new `--output` directory for a fresh measurement, `--difficulty edge` for the official controls, repeat `--case-id` to select scenarios, or add `--details` to save step-by-step logs. Pass the same directory to `experiments.compare --input` when using a custom output root. Reference means archived Reference Greedy stop assignments executed by ScooterFlow's fastest-path router and simulator with explicit paths. The original archive's automatic-routing CSV remains in the archive.

## Architecture and limitations

`src/models.py` defines shared contracts. `routing.py` computes paths, `scoring.py` validates known-graph forecasts, `greedy.py` builds feasible initial plans, and `annealing.py` and `adaptive.py` improve them. `simulation.py` executes routes and `exporter.py` writes and independently validates results. See [Algorithms](ALGORITHMS.md), [implementation notes](IMPLEMENTATION_NOTES.md), and [review packages](TEAM_RESPONSIBILITIES.md).

The route policy tries a shortest-distance plan and then a fastest-time plan for each van. It can miss feasible mixed-objective routes. Greedy can reach a dead end, and SA can converge to a local optimum. Closure events can invalidate a previously feasible route. Adaptive recovery is bounded and may fail to construct a feasible starting suffix for the residual optimizer. Waiting and interactive manual controls are outside the current implementation.

Project materials include the team technical specification and hybrid analysis, the Innopolis University Introduction to AI Week 14 lecture slides and uniform rules, and the original benchmark v2 bundle and HTML visualizer.
