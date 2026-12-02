"""Independent lexicographic A* over the currently open directed graph."""
from functools import lru_cache
from heapq import heappop, heappush
from math import dist, inf, isfinite
from .models import CaseData, PathResult


class Router:
    def __init__(self, case: CaseData):
        self.adjacency = {n: [] for n in case.nodes}
        self.weights = {}
        self.points = {n: (row.get("x_km"), row.get("y_km"))
                       for n, row in case.nodes.items()}
        geometric = all(all(isinstance(x, (int, float)) and isfinite(x) for x in p)
                        for p in self.points.values())
        bounds = [[], []]
        for eid, edge in sorted(case.edges.items()):
            start, end = edge["from"], edge["to"]
            weights = edge["distance_km"], edge["travel_minutes"][case.period]
            self.weights[eid] = weights
            self.adjacency[start].append((end, eid))
            length = dist(self.points[start], self.points[end]) if geometric else 0
            if length:
                for index in range(2):
                    bounds[index].append(weights[index] / length)
        self.coefficients = [min(values, default=0) * (1 - 1e-12) for values in bounds]
        self._cached = lru_cache(maxsize=16384)(self._search)

    def find_path(self, start: str, goal: str, closed_edges: frozenset[str],
                  objective: str = "distance") -> PathResult | None:
        """Return the chosen path with both distance and time."""
        return self._cached(start, goal, frozenset(closed_edges), objective)

    def _search(self, start, goal, closed, objective):
        primary = {"distance": 0, "time": 1}[objective]
        if start not in self.adjacency or goal not in self.adjacency:
            return None
        coefficient = self.coefficients[primary]

        def heuristic(node):
            return coefficient * dist(self.points[node], self.points[goal]) if coefficient else 0

        queue = [(heuristic(start), 0.0, 0.0, start)]
        best = {start: (0.0, 0.0)}
        parent = {}
        while queue:
            _, secondary, first, node = heappop(queue)
            if (first, secondary) != best[node]:
                continue
            if node == goal:
                ids = []
                while node != start:
                    node, edge = parent[node]
                    ids.append(edge)
                ids.reverse()
                return PathResult(tuple(ids), sum(self.weights[e][0] for e in ids),
                                  sum(self.weights[e][1] for e in ids))
            for neighbor, edge in self.adjacency[node]:
                if edge in closed:
                    continue
                weights = self.weights[edge]
                candidate = first + weights[primary], secondary + weights[1 - primary]
                if candidate < best.get(neighbor, (inf, inf)):
                    best[neighbor] = candidate
                    parent[neighbor] = node, edge
                    heappush(queue, (candidate[0] + heuristic(neighbor),
                                     candidate[1], candidate[0], neighbor))
        return None
