"""Serve INNO/FLOW and run the verified ScooterFlow pipeline on localhost."""
from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import urlsplit

from main import BENCHMARK, ROOT, solve
from src.models import read_json

MODES = {"greedy", "sa", "adaptive", "reference"}
RUN_LOCK = Lock()


class ViewerHandler(BaseHTTPRequestHandler):
    """Expose only the bundled viewer, manifest, and an allowlisted solver endpoint."""

    def send_data(self, status, content, media_type):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, data):
        self.send_data(status, json.dumps(data, allow_nan=False).encode(), "application/json")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ("/", "/visualization/vizualizator.html"):
            page = ROOT / "visualization" / "vizualizator.html"
            self.send_data(200, page.read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/cases":
            self.send_json(200, list(self.server.cases.values()))
        else:
            self.send_json(404, {"error": "Page not found"})

    def do_POST(self):
        if self.path != "/api/solve":
            self.send_json(404, {"error": "Page not found"})
            return
        origin = self.headers.get("Origin")
        if origin and origin != f"http://127.0.0.1:{self.server.server_port}":
            self.send_json(403, {"error": "Open the viewer from its localhost address"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096 or self.headers.get_content_type() != "application/json":
                raise ValueError("Expected a JSON request")
            query = json.loads(self.rfile.read(size))
            row = self.server.cases[query["case_id"]]
            mode = query["mode"]
            if mode not in MODES:
                raise ValueError("Unknown algorithm")
        except (ValueError, KeyError, TypeError) as error:
            self.send_json(400, {"error": f"Invalid benchmark request: {error}"})
            return
        if not RUN_LOCK.acquire(blocking=False):
            self.send_json(409, {"error": "Another benchmark is running"})
            return
        try:
            with TemporaryDirectory(prefix="scooterflow-viewer-") as directory:
                output = Path(directory)
                case_path = BENCHMARK / row["file"]
                metrics = solve(case_path, output, mode, iterations=200, seed=42)
                response = {
                    "case": read_json(case_path),
                    "mode": mode,
                    "metrics": metrics,
                    "events": read_json(output / "event_log.json"),
                    "routes": read_json(output / "route_sheets.json"),
                    "solution": read_json(output / "solution.json") if metrics["complete"] else None,
                    "optimization": read_json(output / "optimization_history.json")
                    if (output / "optimization_history.json").exists() else None,
                }
            self.send_json(200, response)
        except (OSError, ValueError) as error:
            self.send_json(500, {"error": str(error)})
        finally:
            RUN_LOCK.release()


def make_server(port):
    """Bind the web viewer exclusively to the loopback interface."""
    server = ThreadingHTTPServer(("127.0.0.1", port), ViewerHandler)
    server.cases = {row["id"]: row for row in read_json(BENCHMARK / "manifest.json")["cases"]}
    return server


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    options = parser.parse_args()
    with make_server(options.port) as server:
        print(f"INNO/FLOW: http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
