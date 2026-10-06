from dataclasses import dataclass
@dataclass
class Reservation:
    owner:str
    token:str
    state:str='RESERVED'
class ReservationTable:
    """Atomic bundles prevent hold-and-wait; tokens fence stale/duplicate messages."""
    def __init__(self):self.resources={};self.generation=0
    def acquire(self,robot,resources):
        if any(r in self.resources for r in resources):return None
        self.generation+=1;token=f'{robot}:{self.generation}'
        for r in resources:self.resources[r]=Reservation(robot,token)
        return token
    def enter(self,robot,token,resource):
        r=self.resources.get(resource)
        if not r or (r.owner,r.token)!=(robot,token) or r.state=='BLOCKED':return False
        r.state='OCCUPIED';return True
    def release(self,robot,token,clear):
        owned=[r for r,v in self.resources.items() if (v.owner,v.token)==(robot,token)]
        if not owned or not clear or any(self.resources[r].state=='BLOCKED' for r in owned):return False
        for r in owned:del self.resources[r]
        return True
    def block(self,robot):
        for v in self.resources.values():
            if v.owner==robot:v.state='BLOCKED'
    def valid(self,robot,token):
        owned=[v for v in self.resources.values() if (v.owner,v.token)==(robot,token)]
        return bool(owned) and all(v.state!='BLOCKED' for v in owned)
