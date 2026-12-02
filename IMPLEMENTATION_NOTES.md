# Implementation notes and measured results

## Decisions

- The team specification defines the public interfaces. The unchanged benchmark evaluator governs executable timing. Every departure sees closures scheduled on or before its time plus `1e-9` minutes. A closure within that tolerance may be logged at the effective minute and retain its original scheduled time.
- The exporter compares the evaluator's distance and makespan against simulation with an absolute tolerance of `1e-8` in the corresponding units. Successful outputs require exact target inventories, empty vans, zero remaining deficit and explicit paths. The evaluator's reroute counter measures automatic routing. ScooterFlow reports its own reroutes from its event log.
- The archived Reference Greedy stop assignments run through ScooterFlow's own fastest-path routing and event replay. This is the explicit-path reference in the results below. The supplied automatic-routing baseline remains in `benchmarks_v2/results/baseline.csv`. No official inputs, evaluator source or visualizer source were edited.
- The automatic route policy applies to each van's full remaining route. On a closure, all unfinished vans recheck their policy at their next accessible vertex. A local reroute is counted for changed, affected or infeasible residual paths.
- Global replanning uses the existing 96-iteration budget on a feasible suffix or on a newly constructed recovery plan. Recovery uses actual stocks, onboard loads, absolute availability times and known closures. It excludes completed vans and preserves a next stop for vans with an unfinished traversal. Failed and skipped attempts log the reason, snapshot and wall-clock planning time. The solve switch can disable global replanning.
- SA uses the four core operators. Split and merge are omitted. The demonstration injects a closure into a running replay with a deterministic script. Interactive manual injection is omitted. The benchmark HTML viewer is available as `visualization/benchmark_replay.html`, with its original guide. The INNO/FLOW viewer offers both its bundled city demo and playback from the Python pipeline when served on localhost. Benchmark positions are a synthetic overlay on the Innopolis base map. Playback uses Python traversal sheets and closure events without re-routing in the browser.
- Only a successful, independently validated replay is published as `solution.json`. Batch tables record failures and remaining deficit, and summary distance and makespan exclude unfinished cases.

## Experiment configuration

The pilot ran nine official controls and one easy, medium and hard morning case in all four modes. At 200 SA iterations, the three representative SA cases took about 15, 38 and 138 ms end to end on this machine. The full suite used that practical iteration budget, seed 42, and all 1,000 manifest entries. The standalone CLI default remains 2,000 iterations. Batch timing is elapsed process time for one case, including planning, simulation, output and independent validation, excluding CSV writing and process startup.

## Full-suite results

Each configuration independently completed all 1,000 cases, including all 331 easy, 330 medium, 330 hard and nine control cases. All statistics below use the same common successful subset of 1,000 cases. Mean and median values are separated by a slash.

| Mode | Complete | Distance km, mean / median | Makespan min, mean / median | Runtime ms, mean / median | Sum of case runtimes | Local / global replans |
|---|---:|---:|---:|---:|---:|---:|
| Reference Greedy + own time router | 1,000 | 101.24 / 70.33 | 65.71 / 58.11 | 12.61 / 8.94 | 12.61 s | 1,898 / 0 |
| Greedy | 1,000 | 65.94 / 50.24 | 65.00 / 55.14 | 46.22 / 14.42 | 46.22 s | 1,179 / 0 |
| Greedy + SA | 1,000 | 62.53 / 46.30 | 64.48 / 55.68 | 64.33 / 28.77 | 64.33 s | 1,102 / 0 |
| Adaptive | 1,000 | 61.43 / 45.37 | 63.98 / 57.36 | 76.28 / 36.13 | 76.28 s | 1,500 / 350 |

Total distance fell by 34.87% for Greedy, 38.24% for Greedy + SA, and 39.32% for Adaptive against the explicit-path reference. The reference baseline also differs in path objective, so this comparison measures whole-pipeline performance. SA and Greedy share the same routing policy and event simulation. Distance percentage for a zero-distance baseline is undefined and omitted from per-case percentage averages. SA improved its static objective in 664 cases, with an average of 2.82 incumbent improvements over 200 attempted mutations per case. CSV rows retain mutation and incumbent statistics. See [summary.json](results/suite/summary.json) for full precision and per-difficulty results.

## Recovery verification

The two-van synthetic regression closed both planned delivery edges at minute 1. The original suffix scored infeasible. Each active van kept its six onboard scooters, and recovery exchanged the destinations. The official evaluator accepted `A_X → X_E` and `B_Y → Y_D`, with all final targets reached and empty vans. The observed total distance was 6 km and makespan was 3 minutes.

The new Adaptive run used 200 initial iterations and seed 42. All 1,000 cases passed the official evaluator, with zero unmet targets. It covered 331 easy, 330 medium, 330 hard and 9 controls. There were 1,500 local replans and 861 global attempts, of which 350 accepted a strict improvement. No official case required recovery. Every solution JSON matched the archived Adaptive run byte for byte.

| Mean distance | Median distance | Mean makespan | Median makespan | Mean runtime | Total measured case runtime |
|---:|---:|---:|---:|---:|---:|
| 61.43433 km | 45.365 km | 63.98469 min | 57.355 min | 45.05 ms | 45.05 s |

The new measurements are in [recovery-suite summary](results/recovery_suite/summary.json) and [per-case CSV](results/recovery_suite/adaptive/cases.csv). The official inputs and prior suite outputs were preserved.

## Verification

- Project tests passed 31/31 and the unchanged official suite passed 12/12, with zero skipped. Ten new recovery tests cover branching, infeasible and late delivery, prefix scoring, mandatory stops, preservation of live inputs, inactive vans and the official cross-reallocation replay.
- The official reference stop plan for `edge_closure_detour` finishes in 8 minutes at 4.9 km and matches the unchanged evaluator.
- The standalone runtime-injection demonstration finishes in 8 minutes at 3.4 km. It injects the event into an already running replay, then saves a case copy for independent validation.
- All 4,000 saved solutions were replayed with the unmodified HTML visualizer's JavaScript evaluator in Node.js. Metrics matched the stored simulation within the same tolerance. Browser rendering itself was outside this check.
- The benchmark reports characterize this corpus and configuration only. Greedy can fail on feasible inputs, SA has no global optimality guarantee, and a closure can render a previously feasible route infeasible.
