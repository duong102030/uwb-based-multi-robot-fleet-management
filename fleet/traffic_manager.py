from fleet.reservation_table import ReservationTable
from planning.conflict_detector import wait_cycles
class TrafficManager:
    def __init__(self,emit,timeout=.7):
        self.table=ReservationTable();self.pending={};self.active={};self.finished=set();self.last_heartbeat={};self.emit=emit;self.timeout=timeout;self.max_wait=0;self.disabled=set();self.wait_notified=set()
    def request(self,robot,request,resources,now):
        if request in self.finished:return
        if robot in self.active:
            req,token=self.active[robot]
            if req==request:self.emit('RESERVE_GRANT',robot,request_id=req,token=token)
            return
        if robot not in self.pending:
            self.pending[robot]=(request,frozenset(resources),now);self.emit('RESERVE_REQUEST',robot,request_id=request,resources=sorted(resources))
    def update(self,now):
        for robot in list(self.active):
            if now-self.last_heartbeat.get(robot,now)>self.timeout:
                if any(v.owner==robot and v.state!='BLOCKED' for v in self.table.resources.values()):
                    self.table.block(robot);self.emit('HEARTBEAT_TIMEOUT',robot)
        earlier=set()
        for robot,(req,resources,at) in sorted(list(self.pending.items()),key=lambda p:(p[1][2],p[0])):
            self.max_wait=max(self.max_wait,now-at)
            if resources & (earlier | self.disabled):
                self.notify_wait(robot,req,'CLOSED_EXIT' if resources & self.disabled else 'OLDER_REQUEST')
                earlier.update(resources);continue
            token=self.table.acquire(robot,resources)
            if token:
                self.active[robot]=(req,token);del self.pending[robot];self.last_heartbeat[robot]=now
                self.emit('RESERVE_GRANT',robot,request_id=req,token=token)
            else:
                self.notify_wait(robot,req,'RESOURCE_BUSY');earlier.update(resources)
        waits={r:{self.table.resources[x].owner for x in resources if x in self.table.resources} for r,(_,resources,_) in self.pending.items()}
        for cycle in wait_cycles(waits):self.emit('DEADLOCK',None,cycle=cycle)
    def notify_wait(self,robot,request,reason):
        if request not in self.wait_notified:
            self.wait_notified.add(request);self.emit('RESERVE_WAIT',robot,request_id=request,reason=reason)
    def release(self,robot,token,clear):
        if self.table.release(robot,token,clear):
            req,_=self.active.pop(robot);self.finished.add(req);self.emit('RELEASE',robot,token=token);return True
        return False
