"""Prioritized continuous swept-disc reservations on a shared virtual clock."""
from dataclasses import dataclass
import math
import numpy as np


@dataclass
class Segment:
    start: float
    end: float
    a: tuple
    b: tuple
    source: str
    target: str
    service: bool = False

    def point(self, t):
        u = max(0., min(1., (t-self.start)/(self.end-self.start)))
        s = 10*u**3 - 15*u**4 + 6*u**5
        return tuple(x+(y-x)*s for x,y in zip(self.a,self.b))


class Trajectory:
    def __init__(self, route, graph, start, limits, service_indices, service_s, speed_limit):
        self.start = start
        self.home = (graph.nodes[route[0]].x, graph.nodes[route[0]].y)
        self.segments = []
        at = start
        for index,(a,b) in enumerate(zip(route,route[1:]),1):
            na,nb = graph.nodes[a],graph.nodes[b]
            pa,pb = (na.x,na.y),(nb.x,nb.y)
            distance = math.dist(pa,pb)
            v = min(limits['speed'], speed_limit if speed_limit is not None else graph.adj[a][b][1])
            # Quintic smoothstep maxima: 1.875, 10/sqrt(3), 60.
            duration = max(1.875*distance/v, math.sqrt((10/math.sqrt(3))*distance/(.5*limits['acceleration'])), (60*distance/(.5*limits['jerk']))**(1/3))
            self.segments.append(Segment(at,at+duration,pa,pb,a,b))
            at += duration
            if index in service_indices and service_s:
                self.segments.append(Segment(at,at+service_s,pb,pb,b,b,True));at += service_s
        self.end = at

    def at(self,t):
        if t <= self.start:return self.home
        for s in self.segments:
            if t <= s.end:return s.point(t)
        return self.home

    def segment(self,t):
        return next((s for s in self.segments if s.start <= t < s.end),None)

    def samples(self,times):
        points=np.tile(self.home,(len(times),1)).astype(float)
        for s in self.segments:
            mask=(times>=s.start)&(times<=s.end)
            u=np.clip((times[mask]-s.start)/(s.end-s.start),0,1)
            f=10*u**3-15*u**4+6*u**5
            points[mask]=np.asarray(s.a)+f[:,None]*(np.asarray(s.b)-s.a)
        return points


def swept_minimum(a,b):
    """Minimum relative distance on each interval of two polygonal trajectories."""
    r=a-b; delta=np.diff(r,axis=0)
    fraction=np.clip(-np.sum(r[:-1]*delta,axis=1)/np.maximum(np.sum(delta*delta,axis=1),1e-15),0,1)
    return float(np.min(np.linalg.norm(r[:-1]+fraction[:,None]*delta,axis=1)))


class TimedReservations:
    def __init__(self,graph,homes,config):
        self.graph=graph;self.homes=homes;self.config=config;self.plans={}
        self.sample_s=config.get('reservation_sample_s', .1)
        self.radius=config['radius_m']+config.get('tracking_envelope_m', .07)
        self.max_wait=0.

    def reserve(self,robot,route,now,limits,services,service_s,speed_limit=None):
        step=self.config.get('departure_slot_s', .5)
        horizon=self.config.get('planning_horizon_s',900.)
        prototype=Trajectory(route,self.graph,now,limits,services,service_s,speed_limit)
        # A still parked robot cannot be bypassed by delaying departure.
        for other,home in self.homes.items():
            if other==robot or other in self.plans:continue
            for segment in prototype.segments:
                dx,dy=segment.b[0]-segment.a[0],segment.b[1]-segment.a[1]
                length2=dx*dx+dy*dy
                u=max(0.,min(1.,((home[0]-segment.a[0])*dx+(home[1]-segment.a[1])*dy)/max(length2,1e-15)))
                if math.dist(home,(segment.a[0]+u*dx,segment.a[1]+u*dy)) < 2*self.radius:
                    raise ValueError(f'Route obstructed by parked {other}')
        for offset in np.arange(0,horizon+step/2,step):
            plan=Trajectory(route,self.graph,now+float(offset),limits,services,service_s,speed_limit)
            end=max([plan.end]+[p.end for r,p in self.plans.items() if r!=robot])
            # Include horizon endpoints; check motion between samples, not just snapshots.
            times=np.linspace(now,end,max(2,math.ceil((end-now)/self.sample_s)+1))
            candidate=plan.samples(times)
            conflict=False
            for other,home in self.homes.items():
                if other==robot:continue
                existing=self.plans.get(other)
                points=existing.samples(times) if existing else np.tile(home,(len(times),1))
                # Bound quintic chord approximation error by a_max * dt² / 4 for pair.
                chord_error=self.config['acceleration_mps2']*self.sample_s**2/4
                if swept_minimum(candidate,points) < 2*self.radius+chord_error:
                    conflict=True;break
            if not conflict:
                self.plans[robot]=plan;self.max_wait=max(self.max_wait,float(offset));return plan
        raise ValueError(f'No collision-free departure within {horizon:g}s; adjust tasks/layout')
