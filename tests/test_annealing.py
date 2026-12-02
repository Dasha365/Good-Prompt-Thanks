import unittest
from collections import Counter
from copy import deepcopy
from random import Random
from src.annealing import balanced_blocks, mutate, optimize
from src.models import initial_snapshot
from src.routing import Router
from src.scoring import cost, score_plan
from tests.fixtures import control, corridor


class AnnealingTests(unittest.TestCase):
    def test_flexible_routes_and_best_retention(self):
        case = corridor()
        plan = {"v0": [("a", 6), ("c", -6), ("b", 4), ("c", -4)]}
        saved = deepcopy(plan)
        snap, router = initial_snapshot(case), Router(case)
        history = {}
        best = optimize(case, snap, plan, router, seed=42, iterations=400, history=history)
        self.assertEqual(best, optimize(case, snap, plan, router, seed=42, iterations=400))
        self.assertEqual(plan, saved)
        self.assertTrue(score_plan(case, snap, best, router).feasible)
        self.assertEqual(best["v0"][:2], [("a", 6), ("b", 4)])
        self.assertLess(cost(score_plan(case, snap, best, router), case.deadline_minutes),
                        cost(score_plan(case, snap, plan, router), case.deadline_minutes))
        self.assertEqual(history["accepted"] + history["rejected"], 400)

    def test_mutations_preserve_quantities(self):
        plan = {"v0": [("a", 6), ("c", -6)], "v1": [("b", 4), ("c", -4)]}
        rng = Random(42)
        operations = Counter(op for ops in plan.values() for op in ops)
        self.assertEqual(balanced_blocks(plan["v0"]), [(0, 2)])
        for _ in range(100):
            candidate = mutate(plan, rng)
            self.assertEqual(Counter(op for ops in candidate.values() for op in ops), operations)

    def test_empty_plan(self):
        case, _ = control("edge_balanced")
        plan = {v: [] for v in case.trucks}
        self.assertEqual(optimize(case, initial_snapshot(case), plan, Router(case), iterations=10), plan)
