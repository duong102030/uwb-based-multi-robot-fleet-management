"""Check saved scene idle behavior and simulation-time command watchdog."""
import json,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from adapters.coppeliasim_adapter import CoppeliaSimAdapter
ROOT=Path(__file__).resolve().parents[1]
w=json.loads((ROOT/'config/warehouse.json').read_text());cfg=json.loads((ROOT/'config/robots.json').read_text())
a=CoppeliaSimAdapter(w,cfg,3,int(sys.argv[1]) if len(sys.argv)>1 else 23000);a.set_rendering(False)
try:
    bridge_matches=a.sim.getStringProperty(a.bridge,'code')==(ROOT/'simulation/scripts/fleet_bridge.lua').read_text()
    a.start();_,initial=a.read()
    for _ in range(10):a.sim.step()
    _,idle=a.read()
    assert idle==initial,'Saved scene must stay idle without Fleet Manager'
    a.sim.callScriptFunction('apply',a.bridge,{'AMR_01':[.65,0,0]}, {}, {}, {})
    for _ in range(20):a.sim.step()
    _,end=a.read();x=end['AMR_01'][0]
    for _ in range(10):a.sim.step()
    _,later=a.read()
    assert .10<x-initial['AMR_01'][0]<.25,'Watchdog stopping distance outside configured interval'
    assert later['AMR_01']==end['AMR_01'],'Stale command must remain stopped'
    report={'accepted':True,'bridge_source_matches':bridge_matches,'idle_without_controller':True,'watchdog_stops_stale_command':True,'watchdog_travel_m':x-initial['AMR_01'][0],'config_timeout_s':cfg['command_timeout_s'],'software':a.manifest()}
    (ROOT/'results/scene_checks.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
finally:a.stop()
