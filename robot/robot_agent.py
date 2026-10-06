from planning.astar import astar
from fleet.robot_registry import RobotStatus
from robot.navigation import Navigation
class RobotAgent:
    def __init__(self,robot,home,graph,config):
        self.status=RobotStatus(robot,home);self.graph=graph;self.config=config;self.nav=Navigation(config)
        self.task=None;self.route=[];self.index=0;self.token=None;self.request_id=None;self.last_request=-1.;self.release_sent=-1.;self.service_until=None;self.services={};self.wait_s=0.;self.start_s=0.
    @property
    def id(self):return self.status.robot_id
    def assign(self,task,now):
        route=[self.status.home];services={}
        for stop in task['stops']:
            part=astar(self.graph,route[-1],stop);route.extend(part[1:]);services[len(route)-1]=True
        route.extend(astar(self.graph,route[-1],self.status.home)[1:])
        self.task=task;self.route=route;self.services=services;self.index=1;self.token=None
        self.request_id=f"{self.id}:{task['id']}";self.status.task_id=task['id'];self.status.state='REQUESTING';self.start_s=now;self.wait_s=0.;self.last_request=-1.;self.release_sent=-1.;self.service_until=None
    def grant(self,request,token):
        if self.request_id!=request or self.status.state not in ('REQUESTING','WAITING'):return
        self.token=token;self.status.state='NAVIGATING'
    def command(self,pose,now,dt,service_s):
        if not self.task or self.status.state in ('WAITING','REQUESTING','COMPLETED','FAULT'):return self.nav.stop()
        if self.service_until is not None:
            if now<self.service_until:self.status.state='SERVICING';return self.nav.stop()
            self.service_until=None;self.status.state='NAVIGATING'
        if self.index>=len(self.route):self.status.state='COMPLETED';return self.nav.stop()
        node=self.graph.nodes[self.route[self.index]];previous=self.route[self.index-1]
        speed=self.graph.adj[previous][node.id][1]
        cmd,arrived=self.nav.command(pose,(node.x,node.y),dt,speed)
        if arrived:
            if self.index in self.services:self.service_until=now+service_s;self.status.state='SERVICING'
            self.index+=1
        return cmd
