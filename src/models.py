"""Shared contracts; closure events are separate from CaseData."""
from dataclasses import dataclass, field
import json
from pathlib import Path

Operation = tuple[str, int]
Plan = dict[str, list[Operation]]
EPS = 1e-9


@dataclass(frozen=True)
class CaseData:
    id: str
    period: str
    deadline_minutes: float
    nodes: dict[str, dict]
    edges: dict[str, dict]
    stations: dict[str, dict]
    trucks: dict[str, dict]

    @classmethod
    def from_dict(cls, raw: dict) -> "CaseData":
        """Index planner-visible data by original identifier."""
        groups = ({item["id"]: item.copy() for item in raw[key]}
                  for key in ("nodes", "edges", "stations", "trucks"))
        return cls(raw["id"], raw["period"], raw["deadline_minutes"], *groups)


@dataclass(frozen=True)
class Snapshot:
    stock: dict[str, int]
    nodes: dict[str, str]
    loads: dict[str, int]
    ready_at: dict[str, float]
    closed_edges: frozenset[str] = frozenset()

    def imbalances(self, case: CaseData) -> dict[str, int]:
        """Calculate stock minus target at each station."""
        return {s: self.stock[s] - row["target"] for s, row in case.stations.items()}


@dataclass(frozen=True)
class PathResult:
    edge_ids: tuple[str, ...]
    distance_km: float
    travel_minutes: float


@dataclass
class RouteEval:
    feasible: bool
    finish_minute: float = 0
    distance_km: float = 0
    legs: list[PathResult] = field(default_factory=list)
    mode: str = ""
    reason: str | None = None


@dataclass
class PlanEval:
    feasible: bool
    distance_km: float = 0
    makespan_minutes: float = 0
    routes: dict[str, RouteEval] = field(default_factory=dict)
    reason: str | None = None


@dataclass
class SimResult:
    complete: bool
    solution: dict | None
    metrics: dict
    event_log: list[dict]
    reason: str | None = None


def read_json(path: str | Path) -> dict:
    """Load a UTF-8 input or result."""
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_case(path: str | Path) -> tuple[CaseData, list[dict]]:
    """Load static planner data and return closure events separately."""
    raw = read_json(path)
    return CaseData.from_dict(raw), raw["events"]


def initial_snapshot(case: CaseData) -> Snapshot:
    """Build the simultaneous time-zero state."""
    return Snapshot({s: row["available"] for s, row in case.stations.items()},
                    {v: row["start_node_id"] for v, row in case.trucks.items()},
                    {v: row["initial_load"] for v, row in case.trucks.items()},
                    dict.fromkeys(case.trucks, 0.0))
