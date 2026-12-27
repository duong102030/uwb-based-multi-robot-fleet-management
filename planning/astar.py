"""A* routing by world-XY Euclidean length; independent of simulator APIs."""

import heapq

from planning.graph import Graph


def astar(graph: Graph, start: str, goal: str, blocked: frozenset = frozenset()) -> list[str]:
    """Find a shortest directed route using the Euclidean admissible heuristic.

    Args:
        graph: Warehouse graph; edge costs are lengths in meters.
        start: Node ID or station alias.
        goal: Node ID or station alias.
        blocked: Node IDs excluded when expanding successors.

    Returns:
        Node IDs including both endpoints, or [start] when endpoints coincide.

    Raises:
        ValueError: If an endpoint is unknown or no route can be found.
    """

    start, goal = graph.resolve(start), graph.resolve(goal)
    frontier = [(graph.distance(start, goal), 0, start)]
    costs = {start: 0}
    parents = {}

    while frontier:
        _, route_cost_m, node_id = heapq.heappop(frontier)

        # A cheaper relaxation may leave an obsolete heap entry; do not expand that stale path.
        if route_cost_m != costs[node_id]:
            continue

        if node_id == goal:
            path = [node_id]

            while node_id != start:
                node_id = parents[node_id]
                path.append(node_id)

            return path[::-1]

        for next_node_id, (edge_length_m, _) in graph.adj[node_id].items():
            if next_node_id in blocked:
                continue

            next_cost_m = route_cost_m + edge_length_m

            if next_cost_m < costs.get(next_node_id, float('inf')):
                costs[next_node_id] = next_cost_m
                parents[next_node_id] = node_id
                heapq.heappush(
                    frontier,
                    (next_cost_m + graph.distance(next_node_id, goal), next_cost_m, next_node_id),
                )

    raise ValueError(f'No route: {start} -> {goal}')
