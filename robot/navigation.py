import math
class Navigation:
    def __init__(self,config):self.config=config;self.velocity=(0.,0.)
    def stop(self):self.velocity=(0.,0.);return (0.,0.,0.)
    def command(self,pose,target,dt,speed):
        dx,dy=target[0]-pose.x,target[1]-pose.y;d=math.hypot(dx,dy)
        if d<=self.config['arrival_tolerance_m']:return self.stop(),True
        vmax=min(speed,self.config['max_speed_mps'],1.5*d);desired=(vmax*dx/d,vmax*dy/d);old=self.velocity
        delta=math.hypot(desired[0]-old[0],desired[1]-old[1]);factor=min(1,self.config['acceleration_mps2']*dt/max(delta,1e-9))
        self.velocity=tuple(old[i]+factor*(desired[i]-old[i]) for i in range(2))
        return (*self.velocity,0.),False
