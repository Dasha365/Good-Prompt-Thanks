# Algorithms

## Formulation

The input graph has directed edges with positive kilometer weights and period-dependent minute weights. Each station starts with stock \(s_i\) and needs target \(t_i\). The signed imbalance is \(s_i-t_i\). Each ordered van plan contains pairs `(station_id, amount)`. A station may only serve pickups up to its surplus or deliveries up to its deficit. After each operation, stock changes by minus the operation amount and van load changes by plus that amount. Each load prefix stays in `[0, capacity]`, each final load is zero, all targets are met, and every van finishes by the deadline.

## A* and uniform-cost search

A* uses a heap, best known lexicographic cost and predecessor edge IDs. The primary cost is distance or time, and the other metric breaks ties. For primary edge weights \(w_e\), use \(c=\min_e w_e/\lVert u-v\rVert\) over edges with nonzero geometric length and \(h(n)=c\lVert n-goal\rVert\). The triangle inequality gives consistency and admissibility. A tiny downward adjustment reduces floating-point rounding risk. Missing coordinates yield zero heuristic, which gives uniform-cost search. The cache includes endpoints, objective and closed edge IDs and belongs to one case instance.

For example, the path A–B–C can cost 2 km and 8 minutes while A–C costs 4 km and 2 minutes. Distance mode returns A–B–C with both of its metrics. Time mode returns A–C. A* guarantees minimum chosen path cost on the current graph under the stated edge assumptions. The per-van automatic policy first forecasts all legs in distance mode and tries all legs in time mode if necessary. Neither A* nor this policy solves the overall van routing problem.

With a consistent heuristic and positive edge weights, the standard heap bound is \(O((V+E)\log(V+E))\) per cache miss, with worst-case space \(O(V+E)\) including stale heap entries.

## Greedy construction

Each step considers all vans, surplus stations and deficit stations. For a transfer of \(q=\min(capacity,surplus,deficit)\), it computes incremental route distance divided by \(q\), then breaks ties by finish time and IDs. A previously selected time policy stays necessary as that route is extended. A distance route that now exceeds the deadline is evaluated again in the automatic policy so the entire route can switch to time paths. When all candidates fail, Greedy retries with earliest completion as the priority and fastest legs. The final plan must pass global feasibility.

For instance, moving 6 scooters 3 km costs 0.5 km per scooter, so that option beats moving 4 scooters 3 km if both are feasible. With \(K\) vans, \(S\) surplus and \(D\) deficit stations, candidate enumeration costs \(O(KSD)\) per trip before path misses and route-wide fallback scoring. A local Greedy choice can make later assignments infeasible.

## Simulated Annealing

The objective is `round(1000 * total_distance_km) + makespan_minutes / (deadline_minutes + 1)`. The time term is smaller than one for a feasible solution, leaving distance rounded to meters as the primary objective. The evaluator reports the original floating-point metrics.

Swap and relocate change the order within a route. Balanced-block relocate and exchange move contiguous blocks with signed sum zero across vans. Equal prefix sums identify balanced blocks. Moving a block preserves total allocation quantities, while full candidate validation enforces order-dependent capacity and deadline. For example, `A+6 C-6 B+4 C-4` can become `A+6 B+4 C-6 C-4`. Its loads are 6, 10, 4 and 0, and a second visit to C can be served without travel.

An initial sample of feasible positive cost changes sets temperature from the median and an 80 percent acceptance target. SA accepts improvements and accepts a positive change \(\Delta\) with probability \(\exp(-\Delta/T)\). Temperature cools geometrically to one percent of its starting value. The best feasible incumbent is kept separately from the current plan. Only the static cost is guaranteed to be at least as good as the initial plan. Balanced-block enumeration is quadratic in the route length in the worst case, and each attempted move also requires feasibility and route evaluation. Router and forecast caches reuse unchanged work.

## Event-driven replay

A heap orders van arrivals by time and truck ID. A sorted closure stream is merged with the heap. Closures within the evaluator's 1e-9 minute tolerance are observed before edge entry. Already started traversals finish. The next node reforecasts all residual legs using only currently known roads and keeps the original load, inventory and completed leg prefix. A van can pass through a station without service until that station is its scheduled stop. Actual edge IDs from each leg go into the official solution.

In the control example v0 picks up six scooters at A and enters A–X at minute 0. X–D closes at minute 1. At minute 2 the van reaches X with its six scooters and replans X–C–D. This preserves the original A–X traversal. Heap processing costs \(O(\log K)\) per traversal, plus rerouting work at closure updates.

### Global adaptive replanning and recovery

Global adaptive replanning evaluates the remaining plan once per affected closure against the current station inventories, van loads and known closures. An in-flight van contributes the destination of its current edge and the actual arrival time. Completed stops and traversals remain fixed. A van with an unfinished traversal keeps a residual stop so its traversed prefix can be serialized. Finished vans receive no new work.

For a feasible suffix that keeps the required stops, the optimizer runs 96 iterations and accepts a strictly lower objective. If the suffix is infeasible or omits a required stop, recovery checks that total station surplus minus deficit plus onboard cargo equals zero, then constructs a new incumbent.

1. Assign the onboard cargo to reachable deficits first. Choose the loaded van with the fewest feasible destinations. Try candidates in deterministic order by distance, completion time and station ID. Try larger drop quantities first and backtrack over destination and quantity within 256 search states. Prefix scoring permits remaining cargo but checks reachability, load bounds and the deadline.
2. With the onboard cargo assigned, append capacity-limited pickup/drop pairs using incremental distance per scooter. Retry construction in earliest-finish order with fastest paths if needed.
3. Move a balanced block of operations to a required van that still lacks a stop, if a fully validated reassignment exists.
4. Validate the entire candidate using the original strict scorer. Apply the same 96-iteration optimizer with the same active vans and required stops. A feasible recovery replaces an invalid incumbent. If construction fails, retain the live suffix, log the reason, and continue the existing local-routing process.

The recovery regression in `tests/test_recovery.py` closes two delivery roads while both vans are in flight. They exchange destinations and keep their six onboard scooters each. The new routes retain the original traversals and pass the official evaluator. Bounded cargo search and greedy pickup/drop construction can miss feasible assignments.

These modules apply the course's Greedy local choice, A* and uniform-cost graph search, and stochastic local search directly. Their guarantees apply to specific subproblems and checks. The experiment measures results of the combined heuristic on the shared scenarios.
