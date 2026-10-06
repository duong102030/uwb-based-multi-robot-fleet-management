import math
from dataclasses import asdict
from fleet.task_scheduler import TaskScheduler
from fleet.traffic_manager import TrafficManager
from robot.robot_agent import RobotAgent
from robot.safety_controller import SafetyController
from localization.ground_truth import GroundTruth
from localization.uwb_simulator import UWBSimulator
from communication.transport import Transport
class FleetManager:
    def __init__(self,graph,world,config,scenario,logger):
        self.graph=graph;self.world=world;self.c=config;self.s=scenario;self.log=logger;self.now=0.
        self.bus=Transport(scenario['transport'],scenario['seed'])
        self.traffic=TrafficManager(self.emit,config['heartbeat_timeout_s'])
        self.scheduler=TaskScheduler(scenario['tasks']);self.agents={};self.localization={};self.poses={};self.completed=[];self.fault_injected=False;self.fault_since={};self.entered=set();self.last_hb={}
        self.safety=SafetyController(config)
        for i in range(1,scenario['robots']+1):
            rid=f'AMR_{i:02}';self.agents[rid]=RobotAgent(rid,f'Home_{i:02}',graph,config)
            loc=scenario['localization']
            self.localization[rid]=GroundTruth() if loc['mode']=='L0' else UWBSimulator(loc,world['anchors'],config['tag_height_m'],scenario['seed']+i)
    def emit(self,kind,robot,**payload):
        self.log.event(self.now,kind,robot,**payload)
        if kind in ('RESERVE_GRANT','RESERVE_WAIT'):self.bus.send(kind,robot,self.now,**payload)
        if kind=='HEARTBEAT_TIMEOUT':
            agent=self.agents[robot];agent.status.state='FAULT';agent.status.safety_stop='HEARTBEAT_TIMEOUT';agent.nav.stop()
    def clear_to_release(self,agent):
        p=self.poses[agent.id];h=self.graph.nodes[agent.status.home]
        if not p.valid or self.now-p.measured_s>self.c['localization_timeout_s']:return False
        if math.hypot(p.x-h.x,p.y-h.y)>self.c['arrival_tolerance_m']+p.uncertainty_m:return False
        # Entire robot plus uncertainty must be clear of all shared nodes.
        margin=self.c['radius_m']+self.c['safety_margin_m']+p.uncertainty_m
        return all(math.hypot(p.x-n.x,p.y-n.y)>margin for n in self.graph.nodes.values() if n.type!='parking')
    def handle_messages(self):
        for m in self.bus.receive(self.now):
            a=self.agents.get(m.robot_id)
            if not a:continue
            p=m.payload
            if m.type=='HEARTBEAT':
                if m.timestamp_sim_s>self.traffic.last_heartbeat.get(a.id,-1):
                    self.traffic.last_heartbeat[a.id]=m.timestamp_sim_s;a.status.heartbeat_s=m.timestamp_sim_s
            elif m.type=='RESERVE_REQUEST':self.traffic.request(a.id,p['request_id'],p['resources'],self.now)
            elif m.type=='RESERVE_GRANT':a.grant(p['request_id'],p['token'])
            elif m.type=='RESERVE_WAIT':
                if a.task and a.request_id==p['request_id'] and a.status.state in ('REQUESTING','WAITING'):a.status.state='WAITING'
            elif m.type=='RELEASE':
                if self.traffic.release(a.id,p['token'],a.status.state=='COMPLETED' and self.clear_to_release(a)):self.finish(a)
    def finish(self,a):
        item={'task_id':a.task['id'],'robot_id':a.id,'assigned_s':a.start_s,'completed_s':self.now,'duration_s':self.now-a.start_s,'waiting_s':a.wait_s}
        self.completed.append(item);self.log.event(self.now,'TASK_COMPLETED',a.id,**item)
        a.task=None;a.token=None;a.status.task_id=None;a.status.state='IDLE'
    def tick(self,adapter,truth,now):
        self.now=now;dt=self.c['dt_s']
        self.poses={r:self.localization[r].update(p,now) for r,p in truth.items()}
        hb_fault=self.s.get('heartbeat_fault')
        if hb_fault and not self.fault_injected:
            r=hb_fault['robot'];p=truth[r];z=self.world['zones'][hb_fault['when_in_zone']]
            if abs(p[0]-z['x'])<.6 and abs(p[1]-z['y'])<.6:
                self.fault_injected=True;self.log.event(now,'INJECT_HEARTBEAT_LOSS',r)
        for r,a in self.agents.items():
            if not (hb_fault and self.fault_injected and r==hb_fault['robot']) and now-self.last_hb.get(r,-1)>=.1-1e-8:
                self.bus.send('HEARTBEAT',r,now);self.last_hb[r]=now
            if a.task is None and a.status.state=='IDLE':
                task=self.scheduler.take(r)
                if task:
                    a.assign(task,now);self.log.event(now,'TASK_ASSIGN',r,task=task,route=a.route)
            if a.task and a.status.state in ('REQUESTING','WAITING'):
                a.wait_s+=dt;a.status.state='WAITING'
                if now-a.last_request>=.2-1e-8:
                    self.bus.send('RESERVE_REQUEST',r,now,request_id=a.request_id,resources=sorted(self.graph.resources(a.route)));a.last_request=now
        self.traffic.disabled=set()
        # Announced maintenance/obstacle area: reserve neither entry nor exit into it.
        if adapter.obstacle:
            o=adapter.obstacle
            for e in self.world['edges']:
                n1,n2=[self.graph.nodes[e[k]] for k in ('from','to')]
                dx,dy=n2.x-n1.x,n2.y-n1.y
                t=max(0,min(1,((o['x']-n1.x)*dx+(o['y']-n1.y)*dy)/(dx*dx+dy*dy)))
                if math.hypot(o['x']-(n1.x+t*dx),o['y']-(n1.y+t*dy)) < self.c['radius_m']+o['radius_m']+self.c['safety_margin_m']:
                    self.traffic.disabled.add('edge:'+':'.join(sorted((e['from'],e['to']))))
        self.handle_messages();self.traffic.update(now);self.handle_messages()
        commands={}
        for r,a in self.agents.items():
            p=self.poses[r]
            if a.status.state=='COMPLETED':
                if now-a.release_sent>=.2-1e-8:
                    self.bus.send('RELEASE',r,now,token=a.token);a.release_sent=now
                commands[r]=a.nav.stop();continue
            if not a.task or a.status.state in ('WAITING','REQUESTING','FAULT'):
                commands[r]=a.nav.stop();continue
            # Do not advance waypoints from invalid localization.
            if not p.valid or now-p.measured_s>self.c['localization_timeout_s']:
                cmd=a.nav.stop();reason='LOCALIZATION_STALE'
            else:
                cmd=a.command(p,now,dt,self.s['service_s'])
                reason=self.safety.check(p,now,cmd,adapter.sensing(r,cmd),self.traffic.table.valid(r,a.token))
            if reason!=a.status.safety_stop:
                self.log.event(now,'SAFETY_STOP' if reason else 'SAFETY_RESUME',r,reason=reason);a.status.safety_stop=reason
            if reason:
                commands[r]=a.nav.stop()
                if reason=='LOCALIZATION_STALE':
                    self.fault_since.setdefault(r,now)
                    if now-self.fault_since[r]>self.c['localization_timeout_s']:
                        a.status.state='FAULT';self.traffic.table.block(r);self.log.event(now,'FAULT_REPORT',r,reason=reason)
            else:
                self.fault_since.pop(r,None);commands[r]=cmd
            if a.token and p.valid:
                for z,v in self.world['zones'].items():
                    margin=self.c['radius_m']+p.uncertainty_m
                    inside=abs(p.x-v['x'])<v['half_size']+margin and abs(p.y-v['y'])<v['half_size']+margin
                    key=(r,z,a.token)
                    if inside and key not in self.entered:
                        if self.traffic.table.enter(r,a.token,'zone:'+z):
                            self.entered.add(key);self.log.event(now,'ENTER',r,resource='zone:'+z,token=a.token)
                    if not inside and key in self.entered:
                        self.entered.remove(key)
                        reservation=self.traffic.table.resources.get('zone:'+z)
                        if reservation and reservation.owner==r and reservation.token==a.token and reservation.state=='OCCUPIED':
                            reservation.state='RESERVED'
                            self.log.event(now,'EXIT',r,resource='zone:'+z,token=a.token)
                    if inside and not a.status.safety_stop and a.status.state=='NAVIGATING':a.status.state='CROSSING'
                    elif not inside and a.status.state=='CROSSING':a.status.state='NAVIGATING'
        zones={z:asdict(v) for z in self.world['zones'] if (v:=self.traffic.table.resources.get('zone:'+z))}
        status={r:f"{a.status.state} | {a.status.safety_stop or '-'} | {a.status.task_id or '-'} | wp {a.route[a.index] if a.task and a.index<len(a.route) else '-'}" for r,a in self.agents.items()}
        return commands,status,zones,{r:[p.x,p.y] for r,p in self.poses.items()}
    @property
    def done(self):return not self.scheduler.queue and all(a.task is None for a in self.agents.values())
