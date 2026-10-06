import math
from adapters.geometry import directional_clearance
class MockAdapter:
    name='mock'
    def __init__(self,world,config,count):
        self.world=world;self.c=config;self.now=0.;self.poses={}
        for i in range(1,count+1):
            h=world['nodes'][f'Home_{i:02}'];self.poses[f'AMR_{i:02}']=[h['x'],h['y'],0.]
        self.obstacle=None
    def start(self):pass
    def read(self):return self.now,{k:list(v) for k,v in self.poses.items()}
    def sensing(self,robot,command):
        return directional_clearance(self.poses[robot],command,self.c['radius_m'],self.world,[p for r,p in self.poses.items() if r!=robot],self.obstacle)
    def step(self,commands,status,zones,estimates):
        dt=self.c['dt_s']
        for r,c in commands.items():
            p=self.poses[r];p[0]+=c[0]*dt;p[1]+=c[1]*dt;p[2]+=c[2]*dt
        self.now+=dt
    def set_obstacle(self,value):self.obstacle=value
    def stop(self):pass
    def manifest(self):return {'backend':'mock','local_safety_sensor_model':'ideal_geometry','motion':'kinematic','dt_s':self.c['dt_s']}
