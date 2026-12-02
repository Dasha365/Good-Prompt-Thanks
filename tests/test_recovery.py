"""Global replanning must recover allocations without losing executed road prefixes."""
from copy import deepcopy
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from benchmarks_v2.benchmark import evaluate
from src.adaptive import reoptimize
from src.models import CaseData, Snapshot, initial_snapshot
from src.routing import Router
from src.scoring import Scorer, score_plan
from src.simulation import simulate


def road(edge, source, target, distance, duration=None):
    minutes = duration if duration is not None else distance
    return {"id": edge, "from": source, "to": target, "distance_km": distance,
            "travel_minutes": dict.fromkeys(("morning", "daytime", "evening", "night"), minutes)}


def recovery_case():
    return {
        "id": "cross_recovery", "version": 2, "distance_model": "weighted_graph",
        "period": "morning", "day_type": "weekday", "deadline_minutes": 10,
        "nodes": [{"id": name} for name in "ABXYDEZ"],
        "stations": [{"id": name.lower(), "node_id": name, "available": available, "target": target}
                     for name, available, target in [("A", 6, 0), ("B", 6, 0), ("D", 0, 6),
                                                    ("E", 0, 6), ("Z", 138, 138)]],
        "trucks": [{"id": truck, "start_node_id": node, "initial_load": 0, "capacity": 10}
                   for truck, node in (("v0", "A"), ("v1", "B"))],
        "edges": [road("A_X", "A", "X", 1), road("B_Y", "B", "Y", 1),
                  road("X_D", "X", "D", 1), road("Y_E", "Y", "E", 1),
                  road("X_E", "X", "E", 2), road("Y_D", "Y", "D", 2)],
        "events": [{"at_minute": 1, "edge_ids": ["X_D", "Y_E"]}],
    }


class AdaptiveRecoveryTests(TestCase):
    def setUp(self):
        self.raw = recovery_case()
        self.case = CaseData.from_dict(self.raw)
        self.old = {"v0": [("d", -6)], "v1": [("e", -6)]}
        self.initial = {"v0": [("a", 6), *self.old["v0"]], "v1": [("b", 6), *self.old["v1"]]}
        self.snapshot = Snapshot({"a": 0, "b": 0, "d": 0, "e": 0, "z": 138},
                                 {"v0": "X", "v1": "Y"}, {"v0": 6, "v1": 6},
                                 {"v0": 1, "v1": 1}, frozenset({"X_D", "Y_E"}))

    def test_cross_recovery_retains_traversals_and_passes_official_evaluator(self):
        case=self.case
        router=Router(case)
        snapshot=self.snapshot
        self.assertFalse(score_plan(case, snapshot, self.old, router).feasible)
        result = simulate(case, self.raw["events"], self.initial, router, adaptive=True)
        self.assertTrue(result.complete, result.reason)
        update, = [e for e in result.event_log if e["type"] == "global_replan"]
        self.assertTrue(update["attempted"])
        self.assertTrue(update["recovery_needed"])
        self.assertTrue(update["recovery_succeeded"])
        self.assertEqual(update["active"], ["v0", "v1"])
        self.assertEqual(update["after"], {"v0": [("e", -6)], "v1": [("d", -6)]})
        self.assertEqual(update["leg_prefixes"], {"v0": ["A_X"], "v1": ["B_Y"]})
        self.assertEqual(update["loads"], snapshot.loads)
        self.assertEqual(update["nodes"], snapshot.nodes)
        self.assertEqual(update["ready_at"], snapshot.ready_at)
        self.assertGreaterEqual(update["planning_ms"], 0)

        routes = {route["truck_id"]: route["stops"] for route in result.solution["routes"]}
        self.assertEqual(routes["v0"], [{"station_id": "a", "pickup": 6, "edge_ids": []},
                                         {"station_id": "e", "drop": 6, "edge_ids": ["A_X", "X_E"]}])
        self.assertEqual(routes["v1"], [{"station_id": "b", "pickup": 6, "edge_ids": []},
                                         {"station_id": "d", "drop": 6, "edge_ids": ["B_Y", "Y_D"]}])
        official = evaluate(self.raw, result.solution)
        self.assertTrue(official["complete"])
        self.assertEqual(official["final_stock"], {s["id"]: s["target"] for s in self.raw["stations"]})
        self.assertEqual([route["load"] for route in official["routes"]], [0, 0])
        self.assertEqual(official["distance_km"], 6)
        self.assertEqual(official["makespan_minutes"], 3)
        self.assertEqual(result.metrics["distance_km"], official["distance_km"])
        self.assertEqual(result.metrics["makespan_minutes"], official["makespan_minutes"])

    def test_one_loaded_van_delivers_to_multiple_deficits(self):
        self.raw["edges"].append(road("D_E", "D", "E", 1))
        case = CaseData.from_dict(self.raw)
        snapshot = replace(self.snapshot, stock=self.snapshot.stock | {"d": 3, "e": 3},
                           loads={"v0": 6, "v1": 0}, closed_edges=frozenset())
        scorer = Scorer(case, snapshot, Router(case))
        self.assertTrue(scorer.prefix("v0", (("d", -3),)).feasible)
        self.assertFalse(scorer.route("v0", (("d", -3),)).feasible)
        recovered = reoptimize(case, snapshot, {}, Router(case), active={"v0"})
        self.assertEqual(recovered, {"v0": [("d", -3), ("e", -3)], "v1": []})

    def test_constrained_delivery_and_deterministic_unmodified_inputs(self):
        snapshot = replace(self.snapshot, closed_edges=frozenset({"Y_E"}))
        before_snapshot, before_old = deepcopy(snapshot), deepcopy(self.old)
        results = [reoptimize(self.case, snapshot, self.old, Router(self.case), seed=12)
                   for _ in range(2)]
        self.assertEqual(results, [{"v0": [("e", -6)], "v1": [("d", -6)]}] * 2)
        self.assertEqual(snapshot, before_snapshot)
        self.assertEqual(self.old, before_old)

    def test_backtracks_when_cheapest_drop_strands_cargo(self):
        snapshot = replace(self.snapshot, stock=self.snapshot.stock | {"d": 2},
                           loads={"v0": 6, "v1": 4}, closed_edges=frozenset())
        recovered = reoptimize(self.case, snapshot, {}, Router(self.case))
        self.assertEqual(recovered, {"v0": [("e", -6)], "v1": [("d", -4)]})

    def test_completed_van_does_not_restart(self):
        self.raw["edges"].extend([road("Z_A", "Z", "A", .1), road("Z_D", "Z", "D", .1)])
        self.raw["trucks"].append({"id": "v2", "start_node_id": "Z", "initial_load": 0, "capacity": 10})
        case = CaseData.from_dict(self.raw)
        result = simulate(case, self.raw["events"], self.initial, Router(case), adaptive=True)
        self.assertTrue(result.complete, result.reason)
        update, = [e for e in result.event_log if e["type"] == "global_replan"]
        self.assertEqual(update["active"], ["v0", "v1"])
        self.assertEqual(update["after"]["v2"], [])
        self.assertEqual(result.solution["routes"][2]["stops"], [])

    def test_failed_or_late_recovery_does_not_call_sa(self):
        for case, snapshot in [
            (self.case, replace(self.snapshot, closed_edges=frozenset(self.case.edges))),
            (replace(self.case, deadline_minutes=2), self.snapshot),
        ]:
            with self.subTest(case=case.deadline_minutes), patch("src.adaptive.optimize") as optimize:
                diagnostics = {}
                recovered = reoptimize(case, snapshot, self.old, Router(case), diagnostics=diagnostics)
                self.assertIsNone(recovered)
                optimize.assert_not_called()
                self.assertTrue(diagnostics["recovery_needed"])
                self.assertEqual(diagnostics["status"], "failed")
                self.assertIn("deadline", diagnostics["reason"])

    def test_failed_replay_logs_snapshot_without_mutating_live_suffix(self):
        self.raw["events"][0]["edge_ids"].extend(["X_E", "Y_D"])
        result = simulate(self.case, self.raw["events"], self.initial, Router(self.case), adaptive=True)
        self.assertFalse(result.complete)
        self.assertIsNone(result.solution)
        fail, = [e for e in result.event_log if e["type"] == "global_replan_failed"]
        self.assertEqual(fail["before"], self.old)
        self.assertIsNone(fail["after"])
        self.assertEqual(fail["stock"], self.snapshot.stock)
        self.assertEqual(result.metrics["final_loads"], self.snapshot.loads)
        self.assertEqual(result.metrics["recovery_failures"], 1)
        self.assertEqual(result.metrics["global_replans"], 0)

    def test_required_van_is_assigned_a_balanced_block(self):
        self.raw["edges"].append(road("X_B", "X", "B", 1))
        self.raw["edges"].append(road("B_A", "B", "A", 1))
        old = {"v0": [("a", 6), ("d", -6), ("b", 6), ("e", -6)], "v1": []}
        # Allow v0 to finish the second pickup after its first delivery.
        self.raw["edges"].append(road("D_B", "D", "B", 2))
        case = CaseData.from_dict(self.raw)
        initial = initial_snapshot(case)
        initial = replace(initial, nodes=initial.nodes | {"v1": "A"}, ready_at=initial.ready_at | {"v1": 3})
        router = Router(case)
        self.assertTrue(score_plan(case, initial, old, router).feasible)
        info = {}
        result = reoptimize(case, initial, old, router, must_keep={"v1"}, diagnostics=info)
        self.assertTrue(info["recovery_succeeded"])
        self.assertTrue(result["v1"])
        self.assertTrue(score_plan(case, initial, result, router).feasible)

    def test_required_van_with_no_feasible_work_reports_failure(self):
        snapshot = replace(self.snapshot, stock={"a": 6, "b": 0, "d": 6, "e": 0, "z": 138},
                           nodes={"v0": "A", "v1": "Z"}, loads={"v0": 0, "v1": 0})
        old = {"v0": [("a", 6), ("e", -6)], "v1": []}
        router = Router(self.case)
        self.assertTrue(score_plan(self.case, snapshot, old, router).feasible)
        info = {}
        self.assertIsNone(reoptimize(self.case, snapshot, old, router,
                                     must_keep={"v1"}, diagnostics=info))
        self.assertIn("unfinished traversal", info["reason"])

    def test_invalid_conservation_reports_failure(self):
        snapshot = replace(self.snapshot, loads={"v0": 5, "v1": 6})
        info = {}
        self.assertIsNone(reoptimize(self.case, snapshot, self.old, Router(self.case), diagnostics=info))
        self.assertIn("conservation", info["reason"])
