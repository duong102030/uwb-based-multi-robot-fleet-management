"""Reproducibly build the .ttt and .ttm using the installed simulator API."""
import argparse,json,sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import zmq
from coppeliasim_zmqremoteapi_client import RemoteAPIClient
ROOT=Path(__file__).resolve().parents[1]
def build(port=23000):
    client=RemoteAPIClient(host='127.0.0.1',port=port);client.socket.setsockopt(zmq.LINGER,0);client.socket.setsockopt(zmq.RCVTIMEO,15000)
    sim=client.require('sim')
    if sim.getSimulationState()!=sim.simulation_stopped:raise RuntimeError('Stop simulation before building')
    sim.closeScene()
    world=json.loads((ROOT/'config/warehouse.json').read_text())
    def dummy(name,parent=-1,pos=(0,0,0),size=.04):
        h=sim.createDummy(size);sim.setObjectAlias(h,name);sim.setObjectParent(h,parent,True);sim.setObjectPosition(h,sim.handle_world,list(pos));return h
    def shape(name,size,pos,color,parent,solid=False,kind=None):
        h=sim.createPrimitiveShape(kind or sim.primitiveshape_cuboid,size,0)
        sim.setObjectAlias(h,name);sim.setObjectParent(h,parent,True);sim.setObjectPosition(h,sim.handle_world,pos)
        sim.setShapeColor(h,None,sim.colorcomponent_ambient_diffuse,color)
        sim.setObjectInt32Param(h,sim.shapeintparam_static,1);sim.setObjectInt32Param(h,sim.shapeintparam_respondable,1 if solid else 0)
        flags=(sim.objectspecialproperty_collidable+sim.objectspecialproperty_measurable+sim.objectspecialproperty_detectable_all) if solid else 0
        sim.setObjectSpecialProperty(h,flags)
        return h
    root=dummy('Warehouse')
    env=dummy('Environment',root);walls=dummy('Walls',env);racks=dummy('Racks',root);stations=dummy('Stations',root);traffic=dummy('Traffic',root);nav=dummy('Navigation',root);uwb=dummy('UWB',root);robots=dummy('Robots',root);cams=dummy('Cameras',root)
    shape('Floor',[18,12,.1],[0,0,-.05],[.12,.16,.20],env,True)
    for name,size,p in [('North',[18,.12,.8],[0,6.06,.4]),('South',[18,.12,.8],[0,-6.06,.4]),('West',[.12,12,.8],[-9.06,0,.4]),('East',[.12,12,.8],[9.06,0,.4])]:
        shape('Wall_'+name,size,p,[.38,.45,.51],walls,True)
    for r in world['racks']:
        h=shape(r['id'],r['size'],[r['x'],r['y'],1],[.25,.33,.41],racks,True)
        for z in [.35,1,1.65]:
            shape('Shelf',[4.06,1.24,.07],[r['x'],r['y'],z],[.83,.51,.18],h)
            for dx in [-1.4,0,1.4]:shape('Cargo',[1,.8,.4],[r['x']+dx,r['y'],z+.25],[.60,.43,.27],h)
    for e in world['edges']:
        a,b=[world['nodes'][e[k]] for k in ['from','to']]
        dx,dy=b['x']-a['x'],b['y']-a['y'];length=math.hypot(dx,dy)
        h=shape('Lane_'+e['from']+'_'+e['to'],[length,.055,.004],[(a['x']+b['x'])/2,(a['y']+b['y'])/2,.005],[.40,.51,.55],traffic)
        sim.setObjectOrientation(h,sim.handle_world,[0,0,math.atan2(dy,dx)])
    for z,v in world['zones'].items():shape('ConflictZone_'+z,[2,2,.005],[v['x'],v['y'],.008],[.2,.8,.4],traffic)
    for name,n in world['stations'].items():
        p=world['nodes'][n];shape(name,[.8,.8,.006],[p['x'],p['y'],.012],[.15,.55,.65],stations)
    for name,v in world['nodes'].items():
        dummy(name,nav,[v['x'],v['y'],.025],.06)
        if v['type']=='parking':shape('Parking_'+name,[.75,.65,.005],[v['x'],v['y'],.012],[.25,.28,.32],stations)
    for i,a in enumerate(world['anchors'],1):
        dummy(f'Anchor_{i:02}',uwb,a,.16)
        shape('AnchorPole',[.045,.045,a[2]],[a[0],a[1],a[2]/2],[.35,.8,.95],uwb)
    palette=[[.12,.75,.82],[1,.65,.16],[.72,.38,.94]]
    for i in range(1,11):
        pos=world['nodes'][f'Home_{i:02}'];x,y=pos['x'],pos['y']
        body=shape(f'AMR_{i:02}',[.6,.5,.22],[x,y,.20],palette[(i-1)%3],robots,True)
        sim.setModelProperty(body,0)
        shape('Deck',[.46,.38,.06],[x,y,.34],[.75,.81,.83],body)
        dummy('UWB_Tag',body,[x,y,.36],.06)
        for name,dx,dy in [('FL',.23,.22),('FR',.23,-.22),('RL',-.23,.22),('RR',-.23,-.22)]:
            j=sim.createJoint(sim.joint_revolute_subtype,sim.jointmode_kinematic,0,[.035,.04])
            sim.setObjectAlias(j,'WheelJoint_'+name);sim.setObjectParent(j,body,True);sim.setObjectPosition(j,sim.handle_world,[x+dx,y+dy,.075]);sim.setObjectOrientation(j,sim.handle_world,[math.pi/2,0,0])
            wheel=shape('Wheel_'+name,[.15,.15,.055],[x+dx,y+dy,.075],[.035,.045,.055],j,False,sim.primitiveshape_cylinder)
            sim.setObjectOrientation(wheel,sim.handle_world,[math.pi/2,0,0])
            for k in range(8):
                angle=k*math.pi/4
                roller=shape('Roller',[.035,.035,.08],[x+dx+.065*math.cos(angle),y+dy,.075+.065*math.sin(angle)],[.45,.5,.55],j,False,sim.primitiveshape_cylinder)
                sim.setObjectOrientation(roller,sim.handle_world,[math.pi/4,0,angle])
        for j in range(1,5):
            angle=(j-1)*math.pi/2
            sensor=sim.createProximitySensor(sim.proximitysensor_pyramid,16,1+4,[16,16,1,1,0,0,0,0],[0,1.5,.4,.3,.8,.5,0,0,0,0,0,0,.01,0,0])
            sim.setObjectAlias(sensor,f'Sensor_{j}');sim.setObjectParent(sensor,body,True)
            sim.setObjectPosition(sensor,sim.handle_world,[x+.33*math.cos(angle),y+.33*math.sin(angle),.2])
            sim.setObjectOrientation(sensor,sim.handle_world,[0,math.pi/2,angle])
        dummy(f'Estimate_{i}',uwb,[x,y,.05],.12)
        if i==1:sim.saveModel(body,str(ROOT/'simulation/models/amr.ttm'))
        if i>3:sim.setModelProperty(body,sim.modelproperty_not_visible)
    shape('Obstacle',[.7,.7,.8],[0,0,-5],[.93,.2,.17],root)
    script=sim.createScript(sim.scripttype_customizationscript,(ROOT/'simulation/scripts/fleet_bridge.lua').read_text(),0,'lua')
    sim.setObjectAlias(script,'FleetBridge');sim.setObjectParent(script,root,True);sim.initScript(script)
    # Overview camera, orthographic top-down.
    camera=sim.createVisionSensor(1+4,[1280,800,0,0],[.1,40,21,.15,0,0,.10,.14,.18,0,0])
    sim.setObjectAlias(camera,'Overview');sim.setObjectParent(camera,cams,True)
    sim.setObjectPosition(camera,sim.handle_world,[0,0,18]);sim.setObjectOrientation(camera,sim.handle_world,[math.pi,0,math.pi])
    view=sim.getObject('/DefaultCamera',{'noError':True})
    if view!=-1:
        sim.setObjectPosition(view,sim.handle_world,[13,-16,19])
        # Local camera Z points into warehouse.
        from numpy import array,cross,linalg,column_stack
        z=array([-13,16,-19],dtype=float);z/=linalg.norm(z);xx=cross([0,0,1],z);xx/=linalg.norm(xx);yy=cross(z,xx)
        mat=column_stack([xx,yy,z]);m=[]
        for row in range(3):m.extend([*mat[row], [13,-16,19][row]])
        sim.setObjectMatrix(view,sim.handle_world,m)
    sim.setFloatParam(sim.floatparam_simulation_time_step,.05)
    sim.writeCustomStringData(root,'warehouse_config',json.dumps(world))
    sim.saveScene(str(ROOT/'simulation/warehouse.ttt'))
    print('Built simulation/warehouse.ttt and simulation/models/amr.ttm')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=23000);build(p.parse_args().port)
