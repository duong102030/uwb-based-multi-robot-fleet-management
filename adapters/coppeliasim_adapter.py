import math,time,json,hashlib
from pathlib import Path
import zmq
from coppeliasim_zmqremoteapi_client import RemoteAPIClient
from adapters.geometry import directional_clearance
ROOT=Path(__file__).resolve().parents[1]
class CoppeliaSimAdapter:
    name='coppelia'
    def __init__(self,world,config,count,port=23000,scene=None):
        self.world=world;self.c=config;self.count=count;self.obstacle=None;self.poses={}
        self.client=RemoteAPIClient(host='127.0.0.1',port=port)
        self.client.socket.setsockopt(zmq.LINGER,0);self.client.socket.setsockopt(zmq.RCVTIMEO,30000);self.client.socket.setsockopt(zmq.SNDTIMEO,30000)
        self.sim=self.client.require('sim')
        if self.sim.getSimulationState()!=self.sim.simulation_stopped:raise RuntimeError('Stop simulation before starting Fleet Manager')
        self.sim.loadScene(str(Path(scene or ROOT/'simulation/warehouse.ttt').resolve()))
        scene_world=json.loads(self.sim.readCustomStringData(self.sim.getObject('/Warehouse'),'warehouse_config'))
        if scene_world!=world:raise RuntimeError('warehouse.json differs from saved scene. Rebuild using tools/build_scene.py')
        self.scene_path=Path(scene or ROOT/'simulation/warehouse.ttt').resolve()
        self.bridge=self.sim.getObject('/Warehouse/FleetBridge')
        deadline=time.monotonic()+5
        while True:
            try:
                self.sim.callScriptFunction('configure',self.bridge,count,config)
                break
            except Exception as exc:
                if 'not initialized' not in str(exc) or time.monotonic()>deadline:raise
                time.sleep(.05)
    def set_rendering(self,enabled):
        self.previous_display=self.sim.getBoolParam(self.sim.boolparam_display_enabled)
        self.sim.setBoolParam(self.sim.boolparam_display_enabled,enabled)
    def start(self):
        self.sim.setStepping(True);self.sim.startSimulation()
    def read(self):
        data=self.sim.callScriptFunction('snapshot',self.bridge)
        self.native_contacts=data.get('collisions',[]);self.now=data['time'];self.poses={r:v['pose'] for r,v in data['robots'].items()};self.sensors={r:v['sensors'] for r,v in data['robots'].items()}
        return self.now,self.poses
    def sensing(self,robot,command):
        # Read real Coppelia proximity volumes; geometric local oracle supplements their blind spots.
        dist=directional_clearance(self.poses[robot],command,self.c['radius_m'],self.world,[p for r,p in self.poses.items() if r!=robot],self.obstacle)
        speed=math.hypot(command[0],command[1]);yaw=self.poses[robot][2]
        if speed:
            for i,d in enumerate(self.sensors[robot]):
                angle=yaw+i*math.pi/2
                if (command[0]*math.cos(angle)+command[1]*math.sin(angle))/speed>.7:dist=min(dist,d)
        return dist
    def step(self,commands,status,zones,estimates):
        self.sim.callScriptFunction('apply',self.bridge,commands,status,zones,estimates);self.sim.step()
    def set_obstacle(self,value):
        self.obstacle=value;self.sim.callScriptFunction('obstacle',self.bridge,value or {})
    def stop(self):
        self.sim.stopSimulation();self.sim.setStepping(False)
        deadline=time.monotonic()+10
        while self.sim.getSimulationState()!=self.sim.simulation_stopped:
            if time.monotonic()>deadline:raise TimeoutError('Simulator did not stop')
            time.sleep(.02)
        if hasattr(self,'previous_display'):self.sim.setBoolParam(self.sim.boolparam_display_enabled,self.previous_display)
    def manifest(self):
        return {'backend':'coppelia','scene_sha256':hashlib.sha256(self.scene_path.read_bytes()).hexdigest(),'version':self.sim.getInt32Param(self.sim.intparam_program_version),'revision':self.sim.getInt32Param(self.sim.intparam_program_revision),'physics_engine':self.sim.getInt32Param(self.sim.intparam_dynamic_engine),'dynamics_engine_index_version':self.sim.getIntArrayProperty(self.sim.handle_scene,'dynamicsEngine'),'local_safety_sensor_model':'proximity+ideal_geometry','motion':'kinematic','dt_s':self.c['dt_s']}
