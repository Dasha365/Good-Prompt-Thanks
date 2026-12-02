import tempfile
import unittest
from pathlib import Path
from main import BENCHMARK, solve
from src.models import read_json


class AdaptiveTests(unittest.TestCase):
    def test_residual_reallocation_passes_independent_replay(self):
        path = BENCHMARK / "cases/hard_morning_s11.json"
        with tempfile.TemporaryDirectory() as output:
            target = Path(output)
            metrics = solve(path, target, "adaptive", 200, 42)
            self.assertTrue(metrics["complete"], metrics["reason"])
            self.assertGreater(metrics["global_replans"], 0)
            events = read_json(target / "event_log.json")
            update = next(e for e in events if e["type"] == "global_replan")
            self.assertTrue(any(update["loads"].values()))
            for truck, load in update["loads"].items():
                self.assertEqual(sum(amount for _, amount in update["after"][truck]), -load)
            disabled = solve(path, target / "disabled", "adaptive", 200, 42, use_global=False)
            self.assertEqual(disabled["global_replans"], 0)
