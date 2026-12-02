import unittest
from dataclasses import replace
from src.greedy import build_initial_plan
from src.models import initial_snapshot
from src.routing import Router
from src.scoring import score_plan
from tests.fixtures import control, corridor


class GreedyTests(unittest.TestCase):
    def test_control_allocations(self):
        for name in ("edge_balanced", "edge_single_transfer", "edge_parallel_vans",
                     "edge_capacity_multiple_trips"):
            with self.subTest(case=name):
                case, _ = control(name)
                snapshot, router = initial_snapshot(case), Router(case)
                plan = build_initial_plan(case, snapshot, router)
                self.assertIsNotNone(plan)
                self.assertTrue(score_plan(case, snapshot, plan, router).feasible)
                if name == "edge_balanced":
                    self.assertFalse(any(plan.values()))
                if name == "edge_capacity_multiple_trips":
                    self.assertTrue(any(abs(imbalance) > 10 for imbalance in snapshot.imbalances(case).values()))
                    stops = [station for ops in plan.values() for station, _ in ops]
                    self.assertGreater(len(stops), len(set(stops)))
                if name == "edge_parallel_vans":
                    self.assertEqual(sum(bool(ops) for ops in plan.values()), 2)

    def test_single_van_makes_multiple_trips(self):
        case, _ = control("edge_capacity_multiple_trips")
        case = replace(case, trucks={"v0": case.trucks["v0"]})
        plan = build_initial_plan(case, initial_snapshot(case), Router(case))
        self.assertEqual(plan["v0"], [("a", 10), ("d", -10)] * 2)

    def test_no_partial_success(self):
        case = corridor()
        empty_graph = replace(case, edges={})
        for impossible in (replace(case, deadline_minutes=1), empty_graph):
            self.assertIsNone(build_initial_plan(impossible, initial_snapshot(impossible), Router(impossible)))
