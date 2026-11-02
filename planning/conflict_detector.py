"""Canonical directed wait-for cycle detection for atomic coordination diagnostics."""



def wait_cycles(wait_for: dict) -> list[tuple]:
    """Return distinct directed cycles, canonicalized by their smallest rotation.

    Args:
        wait_for: Mapping from robot ID to owner IDs blocking its request.

    Returns:
        Sorted tuples of robot IDs; detection does not release locks or move robots.
    """

    found_cycles = set()

    def visit(node_id: str, path: list[str]) -> None:
        """Walk one directed branch; canonicalize a repeated node as a cycle."""

        if node_id in path:
            cycle = path[path.index(node_id):]
            found_cycles.add(
                min((tuple(cycle[index:] + cycle[:index]) for index in range(len(cycle)))),
            )
            return

        for next_node_id in wait_for.get(node_id, ()):
            visit(next_node_id, path + [node_id])

    for node_id in wait_for:
        visit(node_id, [])

    return sorted(found_cycles)
