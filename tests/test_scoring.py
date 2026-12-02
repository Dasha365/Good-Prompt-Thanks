import unittest
from dataclasses import replace
from src.models import initial_snapshot
from src.routing import Router
from src.scoring import Scorer, score_plan, score_route
from tests.fixtures import corridor


class ScoringTests(unittest.TestCase):
    def test_load_station_quantity_and_deadline_rejections(self):
        case = corridor()
        snapshot, router = initial_snapshot(case), Router(case)
        invalid = [[("c", -1)], [("a", 11)], [("other", 1)], [("a", 0)],
                   [("a", True)], [("a", 1.0)], [("a", 6)], [("a", 1), ("c", -1)]]
        for operations in invalid:
            with self.subTest(operations=operations):
                self.assertFalse(score_plan(case, snapshot, {"v0": operations}, router).feasible)
        ops = [("a", 6), ("b", 4), ("c", -10)]
        self.assertFalse(score_route(case, replace(snapshot, closed_edges=frozenset(case.edges)),
                                     "v0", ops, router).feasible)
        self.assertFalse(score_route(replace(case, deadline_minutes=1), snapshot,
                                     "v0", ops, router).feasible)

    def test_numeric_type_cannot_alias_cached_valid_plan(self):
        case = corridor()
        scorer = Scorer(case, initial_snapshot(case), Router(case))
        valid = [("a", 6), ("b", 4), ("c", -10)]
        self.assertTrue(scorer.evaluate({"v0": valid}).feasible)
        self.assertFalse(scorer.evaluate({"v0": [("a", 6.0), *valid[1:]]}).feasible)

    def test_residual_load_and_route_wide_time_fallback(self):
        case = corridor(deadline=5)
        snapshot = replace(initial_snapshot(case), stock={"a": 0, "b": 0, "c": 0},
                           loads={"v0": 10}, ready_at={"v0": 1})
        router = Router(case)
        plan = {"v0": [("c", -10)]}
        result = score_plan(case, snapshot, plan, router)
        self.assertTrue(result.feasible)
        self.assertEqual(result.routes["v0"].mode, "time")
        self.assertEqual(result.makespan_minutes, 3)
        self.assertEqual(snapshot.loads, {"v0": 10})
        self.assertFalse(score_plan(case, snapshot, plan, router, "distance").feasible)
