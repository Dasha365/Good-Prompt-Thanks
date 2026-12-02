import unittest
from src.routing import Router
from tests.fixtures import control, corridor


class RoutingTests(unittest.TestCase):
    def test_distance_time_direction_and_exact_metrics(self):
        router = Router(corridor())
        self.assertGreater(router.coefficients[0], 0)
        short = router.find_path("A", "C", frozenset())
        fast = router.find_path("A", "C", frozenset(), "time")
        self.assertEqual((short.edge_ids, short.distance_km, short.travel_minutes),
                         (("AB", "BC"), 2, 8))
        self.assertEqual((fast.edge_ids, fast.distance_km, fast.travel_minutes), (("AC",), 4, 2))
        self.assertIsNone(router.find_path("C", "A", frozenset()))
        self.assertEqual(router.find_path("A", "A", frozenset()).edge_ids, ())

    def test_missing_coordinates_and_cache_with_closures(self):
        case, _ = control()
        router = Router(case)
        self.assertEqual(router.coefficients, [0, 0])
        open_path = router.find_path("X", "D", frozenset(), "time")
        closed = router.find_path("X", "D", frozenset({"X_D"}), "time")
        self.assertEqual(open_path.edge_ids, ("X_D",))
        self.assertEqual(closed.edge_ids, ("X_C", "C_D"))
        self.assertIs(router.find_path("X", "D", frozenset(), "time"), open_path)

    def test_period_changes_the_fastest_path(self):
        from dataclasses import replace
        case, _ = control()
        evening = Router(replace(case, period="evening"))
        self.assertEqual(evening.find_path("X", "D", frozenset(), "time").edge_ids, ("X_C", "C_D"))

    def test_secondary_time_breaks_equal_distance(self):
        case = corridor()
        case.edges["AC"]["distance_km"] = 2
        self.assertEqual(Router(case).find_path("A", "C", frozenset()).edge_ids, ("AC",))
