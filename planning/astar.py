import heapq
def astar(graph,start,goal,blocked=frozenset()):
    start,goal=graph.resolve(start),graph.resolve(goal)
    heap=[(graph.distance(start,goal),0,start)];cost={start:0};parent={}
    while heap:
        _,g,node=heapq.heappop(heap)
        if g!=cost[node]:continue
        if node==goal:
            path=[node]
            while node!=start:node=parent[node];path.append(node)
            return path[::-1]
        for nxt,(length,_) in graph.adj[node].items():
            if nxt in blocked:continue
            ng=g+length
            if ng<cost.get(nxt,float('inf')):
                cost[nxt]=ng;parent[nxt]=node;heapq.heappush(heap,(ng+graph.distance(nxt,goal),ng,nxt))
    raise ValueError(f'No route: {start} -> {goal}')
