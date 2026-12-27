"""Warehouse graph in world XY meters; routing weights are Euclidean lengths."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Node:
    """Immutable graph node; x/y are world meters and type identifies parking/junctions."""

    id: str
    x: float
    y: float
    type: str = 'junction'


class Graph:
    """Own routing geometry and canonical atomic resource construction.

    nodes maps IDs to Node records; adj maps source/target IDs to
    (length_m, speed_limit_mps). stations stores alias-to-node mappings and
    zones stores the configured conflict regions. No simulator handles are held.
    """

    def __init__(self, config):
        """Load graph nodes, directional edges, station aliases and zones.

        Args:
            config: Warehouse configuration object with nodes/edges/stations/zones.

        Raises:
            ValueError: For nonfinite node coordinates or nonpositive edge length/speed.
            KeyError: For missing fields or edge endpoints.
        """

        self.nodes = {
            node_id: Node(node_id, node_config['x'], node_config['y'], node_config.get('type', 'junction'))
            for (node_id, node_config) in config['nodes'].items()
        }

        if any(
            type(value) not in (int, float) or not math.isfinite(value)
            for node in self.nodes.values()
            for value in (node.x, node.y)
        ):
            raise ValueError('Node coordinates must be finite')

        self.adj = {node_id: {} for node_id in self.nodes}
        self.stations = config['stations']
        self.zones = config['zones']

        for edge in config['edges']:
            source_node_id, target_node_id = (edge['from'], edge['to'])
            edge_length_m = self.distance(source_node_id, target_node_id)

            if (
                not math.isfinite(edge_length_m)
                or edge_length_m <= 0
                or type(edge['speed_limit_mps']) not in (int, float)
                or not math.isfinite(edge['speed_limit_mps'])
                or edge['speed_limit_mps'] <= 0
            ):
                raise ValueError('Invalid edge')

            self.adj[source_node_id][target_node_id] = (edge_length_m, edge['speed_limit_mps'])

            if edge.get('direction', 'both') == 'both':
                self.adj[target_node_id][source_node_id] = (edge_length_m, edge['speed_limit_mps'])

    def distance(self, a, b):
        """Return Euclidean world-XY distance in meters between two node IDs.

        Args:
            a: Source node ID.
            b: Target node ID.

        Returns:
            Euclidean distance in meters.

        Raises:
            KeyError: If either node ID is absent.
        """

        a, b = (self.nodes[a], self.nodes[b])

        return math.hypot(a.x - b.x, a.y - b.y)

    def resolve(self, name):
        """Resolve a station alias or node name to its canonical node ID.

        Args:
            name: Node ID or station alias.

        Returns:
            Canonical graph node ID.

        Raises:
            ValueError: If the resolved name is not a graph node.
        """

        name = self.stations.get(name, name)

        if name not in self.nodes:
            raise ValueError(f'Unknown node/station: {name}')

        return name

    def resources(self, route):
        """Return the atomic bundle for a route, including its shared zones.

        Args:
            route: Ordered graph node IDs for the entire round trip.

        Returns:
            Frozen canonical resource IDs. Parking nodes are excluded; edges use
            sorted endpoint IDs so opposite directions contend for the same lock.
        """

        result = {f'node:{node_id}' for node_id in route if self.nodes[node_id].type != 'parking'}
        result.update(('edge:' + ':'.join(sorted((a, b))) for a, b in zip(route, route[1:])))
        result.update(
            'zone:' + zone_id
            for (zone_id, zone_config) in self.zones.items()
            if zone_config['node'] in route
        )
        return frozenset(result)
