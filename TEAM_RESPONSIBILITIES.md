# Proposed ownership and defense preparation

These packages define review responsibilities for the team.

| Package | Files and main interfaces | Responsibilities and dependencies | Tests and defense questions |
|---|---|---|---|
| 1. Data, integration and experiments | `models.py`, `main.py`, `experiments/run_benchmarks.py`, `experiments/compare.py`, `load_case`, `initial_snapshot`, `solve` | Own shared contracts, CLI, case checksums, checkpoints and comparison. Integrate every module and the official evaluator through the exporter. | `test_experiments.py` and end-to-end controls. Why compare on common successes? Which inputs may each module see? |
| 2. A* and routing | `routing.py`, `Router.find_path` | Own graph search, period weights, lexicographic ties and the cache. Depends on case and path contracts. | `test_routing.py`. Why is the heuristic admissible? How do missing coordinates and closures affect search? |
| 3. Greedy and adaptive planning | `greedy.py`, `adaptive.py`, `build_initial_plan`, `reoptimize` | Own atomic trip selection, fallback and optional suffix optimization. Depends on scoring, routing and SA. | `test_greedy.py`, `test_adaptive.py`. When can Greedy fail? How is in-flight cargo preserved? |
| 4. SA and feasibility | `annealing.py`, `scoring.py`, `Scorer`, `optimize`, `cost` | Own route and plan constraints, the objective, four mutations and annealing. Depends on routing, snapshots and shared operation representation. | `test_scoring.py`, `test_annealing.py`. Why validate after a balanced exchange? How do temperature and cooling affect acceptance? |
| 5. Simulation and export | `simulation.py`, `exporter.py`, `experiments/demo.py`, `visualization/`, `simulate`, `Replay`, `export` | Own concurrent execution, state preservation, reroute traces, strict solution and replay verification. Depends on routing, scoring, adaptive planning and the official evaluator. | `test_simulation.py` plus the live demo. What happens when closure and edge entry coincide? How does an executed detour become an explicit leg? |
