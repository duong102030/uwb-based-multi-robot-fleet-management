from dataclasses import dataclass
import math
@dataclass(frozen=True)
class Node:
    id: str
    x: float
    y: float
    type: str = 'junction'
class Graph:
    def __init__(self, config):
        self.nodes = {k: Node(k,v['x'],v['y'],v.get('type','junction')) for k,v in config['nodes'].items()}
        self.adj = {k:{} for k in self.nodes}
        self.stations = config['stations'];self.zones=config['zones']
        for e in config['edges']:
            a,b=e['from'],e['to'];d=self.distance(a,b)
            if d<=0 or e['speed_limit_mps']<=0:raise ValueError('Invalid edge')
            self.adj[a][b]=(d,e['speed_limit_mps'])
            if e.get('direction','both')=='both':self.adj[b][a]=(d,e['speed_limit_mps'])
    def distance(self,a,b):
        a,b=self.nodes[a],self.nodes[b];return math.hypot(a.x-b.x,a.y-b.y)
    def resolve(self,name):
        name=self.stations.get(name,name)
        if name not in self.nodes:raise ValueError(f'Unknown node/station: {name}')
        return name
    def resources(self,route):
        result={f'node:{n}' for n in route if self.nodes[n].type!='parking'}
        result.update('edge:'+':'.join(sorted((a,b))) for a,b in zip(route,route[1:]))
        result.update('zone:'+z for z,v in self.zones.items() if v['node'] in route)
        return frozenset(result)
