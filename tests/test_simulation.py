import tempfile
import unittest
from pathlib import Path
from main import BENCHMARK, reference_plan, solve
from src.models import read_json
from src.routing import Router
from src.simulation import simulate
from tests.fixtures import control


class SimulationTests(unittest.TestCase):
    def test_nine_official_controls(self):
        rows = [r for r in read_json(BENCHMARK / "manifest.json")["cases"] if r["difficulty"] == "edge"]
        self.assertEqual(len(rows), 9)
        with tempfile.TemporaryDirectory() as output:
            for row in rows:
                for mode in ("reference", "greedy", "sa", "adaptive"):
                    with self.subTest(case=row["id"], mode=mode):
                        destination = Path(output) / row["id"] / mode
                        metrics = solve(BENCHMARK / row["file"], destination, mode, iterations=30)
                        self.assertTrue(metrics["complete"], metrics["reason"])
                        for route in read_json(destination / "solution.json")["routes"]:
                            for stop in route["stops"]:
                                self.assertIsInstance(stop["edge_ids"], list)

    def test_detour_and_parallel_executions(self):
        case, closures = control()
        plan = reference_plan(BENCHMARK / "results/solutions/edge_closure_detour.greedy.json")
        result = simulate(case, closures, plan, Router(case), policy="time")
        self.assertTrue(result.complete)
        self.assertEqual(result.metrics["makespan_minutes"], 8)
        self.assertAlmostEqual(result.metrics["distance_km"], 4.9)
        departures = [e for e in result.event_log if e["type"] == "edge_departure"]
        self.assertEqual([(e["at_minute"], e["truck_id"]) for e in departures[:2]],
                         [(0, "v0"), (0, "v1")])
        reroute, = [e for e in result.event_log if e["type"] == "local_replan"]
        self.assertEqual((reroute["at_minute"], reroute["load"], reroute["old_edge_ids"],
                          reroute["new_edge_ids"]), (2, 6, ["X_D"], ["X_C", "C_D"]))
        self.assertEqual(result.solution["routes"][0]["stops"][-1]["edge_ids"],
                         ["A_X", "X_C", "C_D"])

    def test_closure_at_entry_epsilon_and_while_in_flight(self):
        case, _ = control()
        plan = reference_plan(BENCHMARK / "results/solutions/edge_closure_detour.greedy.json")
        for minute, uses_direct in ((2, False), (2 + 5e-10, False), (2.1, True)):
            with self.subTest(minute=minute):
                events = [{"at_minute": minute, "edge_ids": ["X_D"]}]
                result = simulate(case, events, plan, Router(case), policy="time")
                self.assertTrue(result.complete)
                path = result.solution["routes"][0]["stops"][-1]["edge_ids"]
                self.assertEqual("X_D" in path, uses_direct)

    def test_unreachable_after_closure_preserves_stock_and_load(self):
        case, _ = control()
        plan = reference_plan(BENCHMARK / "results/solutions/edge_closure_detour.greedy.json")
        events = [{"at_minute": 1, "edge_ids": [e for e, row in case.edges.items() if row["to"] == "D"]}]
        result = simulate(case, events, plan, Router(case), policy="time")
        self.assertFalse(result.complete)
        self.assertIsNone(result.solution)
        self.assertEqual(result.metrics["final_loads"]["v0"], 6)
        self.assertEqual(result.metrics["final_stock"]["a"], 0)
