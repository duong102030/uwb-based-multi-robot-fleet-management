import argparse,json,time,sys
from pathlib import Path
from datetime import datetime,timezone
from planning.graph import Graph
from fleet.fleet_manager import FleetManager
from tools.run_logger import RunLogger
ROOT=Path(__file__).resolve().parent
def run(args):
    world=json.loads((ROOT/'config/warehouse.json').read_text());config=json.loads((ROOT/'config/robots.json').read_text())
    path=Path(args.scenario)
    if not path.exists():path=ROOT/'config/scenarios'/f'{args.scenario}.json'
    scenario=json.loads(path.read_text())
    if args.seed is not None:scenario['seed']=args.seed
    if args.duration is not None:scenario['duration_s']=args.duration
    config.update(scenario.get('robot_overrides',{}))
    count=scenario['robots']
    if not 1<=count<=10:raise ValueError('Robot count must be 1..10')
    graph=Graph(world)
    for t in scenario['tasks']:
        if t.get('robot') and t['robot'] not in {f'AMR_{i:02}' for i in range(1,count+1)}:raise ValueError('Task assigned to unavailable robot')
        for stop in t['stops']:graph.resolve(stop)
    if args.backend=='mock':
        from adapters.mock_adapter import MockAdapter
        adapter=MockAdapter(world,config,count)
    else:
        from adapters.coppeliasim_adapter import CoppeliaSimAdapter
        adapter=CoppeliaSimAdapter(world,config,count,args.port)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=Path(args.output or ROOT/'results'/f"{stamp}_{scenario['name']}_{args.backend}_s{scenario['seed']}")
    log=RunLogger(out,world,config,scenario,adapter.manifest())
    if scenario.get('coordination')=='timed':
        from fleet.parallel_fleet import ParallelFleet
        fleet=ParallelFleet(graph,world,config,scenario,log)
    else:fleet=FleetManager(graph,world,config,scenario,log)
    dashboard=None
    obstacle=None;now=0.;error=None
    try:
        if args.dashboard:
            from tools.dashboard import Dashboard
            dashboard=Dashboard(args.dashboard)
        if args.backend=='coppelia':adapter.set_rendering(args.realtime or args.render)
        adapter.start()
        while True:
            now,truth=adapter.read()
            if now>=scenario['duration_s']:break
            spec=scenario.get('obstacle')
            active=spec if spec and spec['start_s']<=now<spec['end_s'] else None
            if active!=obstacle:adapter.set_obstacle(active);obstacle=active;log.event(now,'OBSTACLE_ON' if active else 'OBSTACLE_OFF',None)
            if dashboard:dashboard.drain(fleet)
            commands,status,zones,est=fleet.tick(adapter,truth,now)
            log.observe(now,truth,fleet,commands,obstacle,getattr(adapter,'native_contacts',[]))
            if dashboard:dashboard.update(now,truth,fleet,zones,world)
            if fleet.done and not scenario.get('interactive',False):break
            adapter.step(commands,status,zones,est)
            if args.realtime:time.sleep(config['dt_s'])
    except BaseException as exc:
        error=exc;log.event(now,'RUN_ABORTED',None,reason=str(exc))
    finally:
        try:adapter.stop()
        except BaseException as stop_error:
            log.event(now,'STOP_FAILED',None,reason=str(stop_error))
            if error is None:error=stop_error
        finally:
            metrics=log.finish(fleet,now,scenario.get('expected_fault',False))
            if error:metrics['accepted']=False;metrics['error']=str(error);(out/'metrics.json').write_text(json.dumps(metrics,indent=2))
            if dashboard:dashboard.close()
    print(json.dumps({'results':str(out),**metrics},ensure_ascii=False,indent=2))
    if error:raise error
    return 0 if metrics['accepted'] else 2
def parser():
    p=argparse.ArgumentParser(description='UWB warehouse fleet simulation')
    p.add_argument('--backend',choices=['coppelia','mock'],default='coppelia');p.add_argument('--scenario',default='demo')
    p.add_argument('--port',type=int,default=23000);p.add_argument('--seed',type=int);p.add_argument('--duration',type=float);p.add_argument('--output');p.add_argument('--realtime',action='store_true');p.add_argument('--render',action='store_true');p.add_argument('--dashboard',type=int,metavar='PORT')
    return p
if __name__=='__main__':sys.exit(run(parser().parse_args()))
