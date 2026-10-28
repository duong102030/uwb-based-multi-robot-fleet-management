"""Central time reservations with a shared progress clock and payload-aware tracking.

All trajectories share phase time. A common slowdown preserves their planned spatial
ordering; faults latch the entire fleet. This is a simulation controller, not a
safety-rated industrial motion controller.
"""
import math
from types import SimpleNamespace
from fleet.fleet_manager import FleetManager
from planning.timed_trajectory import TimedReservations
from robot.adaptive_cruise import AdaptiveCruise
from robot.motion_profile import limits


class ParallelFleet(FleetManager):
    def __init__(self,graph,world,config,scenario,logger):
        super().__init__(graph,world,config,scenario,logger)
        homes={r:(graph.nodes[a.status.home].x,graph.nodes[a.status.home].y) for r,a in self.agents.items()}
        self.reservations=TimedReservations(graph,homes,config)
        self.phase=0.;self.observation_phase=0.;self.scale=0.;self.paused=False;self.fault_reason=None
        self.velocities={r:(0.,0.) for r in self.agents}
        self.accelerations={r:(0.,0.) for r in self.agents}
        self.predicted=dict(homes);self.seen={};self.ready=set();self.last_grant={};self.cruise={}
        self.motion={r:limits(config) for r in self.agents};self.acc=AdaptiveCruise(config)
        self.last_heartbeat={r:0. for r in self.agents};self.task_ids={t['id'] for t in scenario['tasks']}
        self.traffic=SimpleNamespace(table=SimpleNamespace(resources={}),max_wait=0.)

    def submit(self,task):
        if self.fault_reason:raise ValueError('Fleet fault latched; restart the run after inspection')
        if not isinstance(task,dict):raise ValueError('Task must be an object')
        if task.get('robot') not in self.agents:raise ValueError('Unknown robot')
        if not isinstance(task.get('id'),str) or not 1<=len(task['id'])<=80:raise ValueError('Invalid task id')
        if task['id'] in self.task_ids:raise ValueError('Duplicate task id')
        stops=task.get('stops')
        if not isinstance(stops,list) or not 1<=len(stops)<=12:raise ValueError('Choose 1–12 stops')
        for stop in stops:
            if not isinstance(stop,str) or stop not in self.world['stations']:raise ValueError('Unknown station')
        payload=task.get('payload_kg',0)
        if isinstance(payload,bool) or not isinstance(payload,(int,float)):raise ValueError('Invalid payload')
        limits(self.c,payload)
        clean={'id':task['id'],'robot':task['robot'],'stops':list(stops),'payload_kg':payload}
        self.task_ids.add(clean['id']);self.scheduler.queue.append(clean);self.s['tasks'].append(clean)
        self.log.event(self.now,'TASK_SUBMITTED',clean['robot'],task=clean)
        return clean

    def set_paused(self,paused):
        self.paused=paused;self.log.event(self.now,'PAUSE_REQUEST' if paused else 'RESUME_REQUEST',None)

    def _fault(self,reason):
        if self.fault_reason:return
        self.fault_reason=reason
        for r,a in self.agents.items():
            a.status.state='FAULT';a.status.safety_stop=reason
        self.log.event(self.now,'FLEET_FAULT',None,reason=reason)

    def _localize(self,truth,now,dt):
        self.poses={r:self.localization[r].update(p,now) for r,p in truth.items()}
        for r,p in self.poses.items():
            old=self.predicted.get(r)
            vx,vy=self.velocities[r]
            predicted=(old[0]+vx*dt,old[1]+vy*dt) if old else (p.x,p.y)
            if p.valid and self.seen.get(r)!=p.measured_s:
                age=max(0.,now-p.measured_s)
                measured=(p.x+vx*age,p.y+vy*age)
                gain=1. if p.source=='L0' or old is None else .2
                predicted=tuple(predicted[i]+gain*(measured[i]-predicted[i]) for i in range(2))
                self.seen[r]=p.measured_s
            self.predicted[r]=predicted
            if (not p.valid and now>self.c['localization_timeout_s']) or (p.valid and now-p.measured_s>self.c['localization_timeout_s']):
                self._fault('LOCALIZATION_STALE')
            if p.valid and p.uncertainty_m>self.c.get('max_parallel_uncertainty_m',.08):self._fault('LOCALIZATION_UNCERTAIN')

    def _messages(self):
        for m in self.bus.receive(self.now):
            if m.robot_id not in self.agents:continue
            if m.type=='HEARTBEAT':self.last_heartbeat[m.robot_id]=max(self.last_heartbeat[m.robot_id],m.timestamp_sim_s)
            elif m.type=='TRAJECTORY_GRANT':
                a=self.agents[m.robot_id]
                if a.task and m.payload['task_id']==a.task['id'] and m.payload['token']==a.token:self.ready.add(m.robot_id)

    def _assign(self):
        for r,a in self.agents.items():
            if a.task is None:
                task=self.scheduler.take(r)
                if task:
                    self.motion[r]=limits(self.c,task.get('payload_kg',0))
                    a.assign(task,self.now);a.status.state='WAITING'
                    self.log.event(self.now,'TASK_ASSIGN',r,task=task,route=a.route)
            if not a.task or r in self.reservations.plans and getattr(a,'planned_task',None)==a.task['id']:continue
            version=tuple((rid,getattr(agent,'planned_task',None)) for rid,agent in self.agents.items())
            if getattr(a,'failed_plan_version',None)==version:continue
            try:
                plan=self.reservations.reserve(r,a.route,self.phase+.5,self.motion[r],a.services,self.s['service_s'],self.s.get('edge_speed_mps'))
            except ValueError as error:
                a.failed_plan_version=version
                a.status.safety_stop='PLANNING_WAIT'
                # Retry boundedly, preserving FIFO task order for each robot.
                if getattr(a,'planning_error',None)!=str(error):
                    self.log.event(self.now,'PLANNING_WAIT',r,reason=str(error));a.planning_error=str(error)
                continue
            a.planned_task=a.task['id'];a.status.safety_stop=None
            a.token=f"{r}:{a.task['id']}";self.ready.discard(r)
            self.log.event(self.now,'TIMED_GRANT',r,token=a.token,start_phase_s=plan.start,end_phase_s=plan.end,
                           segments=[{'from':s.source,'to':s.target,'start':s.start,'end':s.end,'service':s.service} for s in plan.segments])
        self.traffic.max_wait=self.reservations.max_wait

    def _track(self,r,target,dt):
        old=self.velocities[r];p=self.predicted[r];m=self.motion[r]
        desired=tuple((target[i]-p[i])/dt for i in range(2))
        magnitude=math.hypot(*desired)
        if magnitude>m['speed']:desired=tuple(x*m['speed']/magnitude for x in desired)
        delta=tuple(desired[i]-old[i] for i in range(2));norm=math.hypot(*delta)
        decelerating=sum(old[i]*delta[i] for i in range(2))<0
        bound=(m['brake'] if decelerating else m['acceleration'])*dt
        factor=min(1.,bound/max(norm,1e-12))
        result=tuple(old[i]+factor*delta[i] for i in range(2))
        self.accelerations[r]=tuple((result[i]-old[i])/dt for i in range(2))
        self.velocities[r]=result
        return (*result,0.)

    def tick(self,adapter,truth,now):
        dt=self.c['dt_s'];self.now=now;self.observation_phase=self.phase
        self._localize(truth,now,dt)
        spec=self.s.get('heartbeat_fault')
        if spec and not self.fault_injected:
            p=self.predicted[spec['robot']];z=self.world['zones'][spec['when_in_zone']]
            if abs(p[0]-z['x'])<.6 and abs(p[1]-z['y'])<.6:self.fault_injected=True
        for r in self.agents:
            if not(spec and self.fault_injected and r==spec['robot']):self.bus.send('HEARTBEAT',r,now)
        self._messages()
        if now>self.c['heartbeat_timeout_s'] and any(now-t>self.c['heartbeat_timeout_s'] for t in self.last_heartbeat.values()):self._fault('HEARTBEAT_TIMEOUT')
        if not self.fault_reason:self._assign()
        desired_scale=0. if self.paused or self.fault_reason or any(not p.valid for p in self.poses.values()) else 1.
        for r,a in self.agents.items():
            plan=self.reservations.plans.get(r)
            if not plan or not a.task:continue
            if now-self.last_grant.get(r,-1)>.2:
                self.bus.send('TRAJECTORY_GRANT',r,now,task_id=a.task['id'],token=a.token);self.last_grant[r]=now
            if r not in self.ready and self.phase+self.scale**2/(2*self.c.get('phase_slew_per_s',.15))+dt>=plan.start:desired_scale=0.
            if self.phase<plan.start:continue
            future=plan.at(self.phase+dt)
            point=plan.at(self.phase)
            direction=((future[0]-point[0])/dt,(future[1]-point[1])/dt)
            p=self.predicted[r]
            if math.dist(p,point)>self.c.get('tracking_envelope_m',.12):self._fault('TRACKING_ENVELOPE');desired_scale=0.
            # Use actual body velocity for sensing when decelerating to a stop.
            sensing=direction if math.hypot(*direction)>1e-5 else self.velocities[r]
            local_gap=adapter.sensing(r,(*sensing,0.))
            # Shared-clock braking is intentionally slower than the actuator brake.
            cruise_limits={**self.motion[r],'brake':self.c.get('coordination_deceleration_mps2',.12)}
            self.cruise[r]=self.acc.evaluate(r,direction,self.poses,self.velocities,cruise_limits,now,local_gap)
            base=math.hypot(*direction)
            if base>1e-5:desired_scale=min(desired_scale,self.cruise[r]['speed_limit_mps']/base)
        desired_scale=max(0.,min(1.,desired_scale))
        # Scale slew plus smooth quintic references avoids routine instantaneous stops.
        slew=self.c.get('phase_slew_per_s',.15)*dt
        self.scale+=max(-slew,min(slew,desired_scale-self.scale))
        if self.fault_reason:self.scale=0.
        next_phase=self.phase+self.scale*dt
        commands={};zones={}
        for r,a in self.agents.items():
            plan=self.reservations.plans.get(r);old=self.velocities[r]
            if self.fault_reason:
                speed=math.hypot(*old);drop=self.motion[r]['emergency_brake']*dt
                self.velocities[r]=tuple(x*max(0.,1-drop/max(speed,1e-12)) for x in old)
                commands[r]=(*self.velocities[r],0.);continue
            if not plan or not a.task or r not in self.ready or next_phase<plan.start:
                commands[r]=self._track(r,self.predicted[r],dt);a.wait_s+=dt if a.task else 0
                continue
            target=plan.at(next_phase);current=plan.at(self.phase)
            # Feedforward reference + bounded proportional correction of filtered UWB.
            predicted=self.predicted[r];gain=self.c.get('tracking_gain',.8)
            tracking_target=tuple(predicted[i]+(target[i]-current[i])+gain*(current[i]-predicted[i])*dt for i in range(2))
            commands[r]=self._track(r,tracking_target,dt)
            seg=plan.segment(self.phase)
            a.status.state='SERVICING' if seg and seg.service else 'NAVIGATING'
            a.status.safety_stop='PAUSED' if self.paused else ('ACC_LIMIT' if desired_scale<.99 else None)
            if self.phase>=plan.end and math.dist(predicted,plan.home)<self.c['arrival_tolerance_m'] and math.hypot(*self.velocities[r])<.03:
                self.finish(a);a.status.safety_stop=None;a.planned_task=None;self.ready.discard(r);self.cruise.pop(r,None)
            for z,v in self.world['zones'].items():
                if abs(predicted[0]-v['x'])<v['half_size']+self.c['radius_m'] and abs(predicted[1]-v['y'])<v['half_size']+self.c['radius_m']:
                    entry=zones.setdefault(z,{'owner':r,'state':'OCCUPIED'})
                    if r not in entry['owner']:entry['owner']+=', '+r
        self.phase=next_phase
        if self.fault_reason:
            self.traffic.table.resources={'fleet':SimpleNamespace(owner='fleet',state='BLOCKED')}
            zones={z:{'owner':'fleet','state':'BLOCKED'} for z in self.world['zones']}
        status={r:f'{a.status.state} | {a.status.safety_stop or "-"} | {a.status.task_id or "-"}' for r,a in self.agents.items()}
        return commands,status,zones,{r:[p.x,p.y] for r,p in self.poses.items()}

    def reservation_valid(self,robot,truth):
        plan=self.reservations.plans.get(robot)
        expected=plan.at(self.observation_phase) if plan else self.reservations.homes[robot]
        return math.dist(truth[:2],expected)<=self.c.get('tracking_envelope_m',.12)
