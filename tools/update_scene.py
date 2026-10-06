"""Refresh the Lua bridge in an existing generated scene."""
import sys,time
import zmq
from pathlib import Path
from coppeliasim_zmqremoteapi_client import RemoteAPIClient
ROOT=Path(__file__).resolve().parents[1]
c=RemoteAPIClient(host='127.0.0.1',port=int(sys.argv[1]) if len(sys.argv)>1 else 23000)
c.socket.setsockopt(zmq.LINGER,0);c.socket.setsockopt(zmq.RCVTIMEO,15000)
s=c.require('sim');s.loadScene(str(ROOT/'simulation/warehouse.ttt'));time.sleep(.3)
h=s.getObject('/Warehouse/FleetBridge');s.setStringProperty(h,'code',(ROOT/'simulation/scripts/fleet_bridge.lua').read_text());s.initScript(h);time.sleep(.3)
if s.getIntProperty(h,'scriptState')!=2:raise RuntimeError('Bridge init failed')
import math
s.setObjectOrientation(s.getObject('/Warehouse/Cameras/Overview'),s.handle_world,[math.pi,0,math.pi])
for i in range(1,11):
    body=s.getObject('/Warehouse/Robots/'+f'AMR_{i:02}')
    tag=s.getObject('/Warehouse/Robots/'+f'AMR_{i:02}'+'/UWB_Tag')
    p=s.getObjectPosition(body,s.handle_world)
    s.setObjectPosition(tag,s.handle_world,[p[0],p[1],.36])
    if i==1:s.saveModel(body,str(ROOT/'simulation/models/amr.ttm'))
view=s.getObject('/DefaultCamera',{'noError':True})
if view!=-1:
    from numpy import array,cross,linalg,column_stack
    z=array([-13,16,-19],dtype=float);z/=linalg.norm(z);xx=cross([0,0,1],z);xx/=linalg.norm(xx);yy=cross(z,xx)
    mat=column_stack([xx,yy,z]);m=[]
    for row in range(3):m.extend([*mat[row],[13,-16,19][row]])
    s.setObjectMatrix(view,s.handle_world,m)
s.saveScene(str(ROOT/'simulation/warehouse.ttt'))
print('Scene Lua bridge updated')
