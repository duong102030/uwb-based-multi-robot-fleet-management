def wait_cycles(wait_for):
    """Return canonical directed cycles in the wait-for graph."""
    found=set()
    def visit(node,path):
        if node in path:
            cycle=path[path.index(node):];found.add(min(tuple(cycle[i:]+cycle[:i]) for i in range(len(cycle))));return
        for nxt in wait_for.get(node,()):visit(nxt,path+[node])
    for node in wait_for:visit(node,[])
    return sorted(found)
