"""Exercise the local viewer API against the real benchmark pipeline."""
from http.client import HTTPConnection
import json
from threading import Thread
import unittest

from benchmarks_v2.benchmark import evaluate
from main import BENCHMARK
from src.models import read_json

from visualization_server import make_server


class VisualizationServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(0)
        cls.worker = Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def request(self, method, route, payload=None, headers=None):
        with_connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            body = json.dumps(payload) if payload is not None else None
            with_connection.request(method, route, body, {"Content-Type": "application/json", **(headers or {})})
            response = with_connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            with_connection.close()

    def test_manifest_and_official_detour(self):
        status, cases = self.request("GET", "/api/cases")
        self.assertEqual(status, 200)
        self.assertEqual(len(cases), 1000)
        status, replay = self.request(
            "POST", "/api/solve", {"case_id": "edge_closure_detour", "mode": "reference"})
        self.assertEqual(status, 200)
        self.assertTrue(replay["metrics"]["complete"])
        self.assertEqual(replay["metrics"]["distance_km"], 4.9)
        self.assertEqual(replay["metrics"]["makespan_minutes"], 8)
        self.assertIn("local_replan", [event["type"] for event in replay["events"]])
        self.assertEqual(replay["solution"]["routes"][0]["stops"][-1]["edge_ids"], ["A_X", "X_C", "C_D"])

    def test_adaptive_returns_real_case_and_verified_route_sheets(self):
        manifest = read_json(BENCHMARK / "manifest.json")["cases"]
        status, cases = self.request("GET", "/api/cases")
        self.assertEqual(status, 200)
        self.assertEqual(cases, manifest)
        row = next(item for item in cases if item["id"] == "hard_morning_s11")
        expected_case = read_json(BENCHMARK / row["file"])
        status, replay = self.request("POST", "/api/solve", {"case_id": row["id"], "mode": "adaptive"})
        self.assertEqual(status, 200)
        self.assertEqual(replay["mode"], "adaptive")
        self.assertEqual(replay["case"], expected_case)
        self.assertTrue(replay["metrics"]["complete"])
        self.assertGreater(replay["metrics"]["global_replan_attempts"], 0)
        self.assertTrue(any(event["type"] == "global_replan" for event in replay["events"]))
        self.assertEqual(replay["optimization"]["attempted"], 200)
        official = evaluate(expected_case, replay["solution"])
        self.assertTrue(official["complete"])
        self.assertAlmostEqual(official["distance_km"], replay["metrics"]["distance_km"])
        self.assertAlmostEqual(official["makespan_minutes"], replay["metrics"]["makespan_minutes"])
        for route in replay["solution"]["routes"]:
            self.assertEqual(replay["routes"][route["truck_id"]]["stops"], route["stops"])

    def test_request_constraints(self):
        payload = {"case_id": "edge_closure_detour", "mode": "greedy"}
        self.assertEqual(self.request("POST", "/api/solve",
                                      payload | {"case_id": "../other"})[0], 400)
        self.assertEqual(self.request("POST", "/api/solve", payload,
                                      {"Origin": "https://example.invalid"})[0], 403)
        self.assertEqual(self.request("POST", "/api/solve", payload | {"mode": "javascript"})[0], 400)
        self.assertEqual(self.request("POST", "/api/solve", {})[0], 400)
        self.assertEqual(self.request("POST", "/api/solve", payload,
                                      {"Content-Type": "text/plain"})[0], 400)
