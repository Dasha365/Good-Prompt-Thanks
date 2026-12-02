"""Exercise the local viewer API against the real benchmark pipeline."""
from http.client import HTTPConnection
import json
from threading import Thread
import unittest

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

    def test_request_constraints(self):
        payload = {"case_id": "edge_closure_detour", "mode": "greedy"}
        self.assertEqual(self.request("POST", "/api/solve",
                                      payload | {"case_id": "../other"})[0], 400)
        self.assertEqual(self.request("POST", "/api/solve", payload,
                                      {"Origin": "https://example.invalid"})[0], 403)
