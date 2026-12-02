"""Small synthetic fixtures for isolated algorithm checks."""
from main import BENCHMARK
from src.models import CaseData, load_case


def control(name="edge_closure_detour"):
    return load_case(BENCHMARK / "cases" / f"{name}.json")


def corridor(deadline=100):
    edges = [("AB", "A", "B", 1, 4), ("BC", "B", "C", 1, 4),
             ("AC", "A", "C", 4, 2), ("CB", "C", "B", 1, 4)]
    raw = dict(id="corridor", deadline_minutes=deadline, period="morning",
               nodes=[dict(id=node, x_km=i, y_km=0) for i, node in enumerate("ABC")],
               edges=[{"id": e, "from": a, "to": b, "distance_km": d, "travel_minutes": {"morning": t}}
                      for e, a, b, d, t in edges],
               trucks=[dict(id="v0", start_node_id="A", capacity=10, initial_load=0)],
               stations=[dict(id=s.lower(), node_id=s, available=a, target=t)
                         for s, a, t in [("A", 6, 0), ("B", 4, 0), ("C", 0, 10)]])
    return CaseData.from_dict(raw)
