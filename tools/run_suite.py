import argparse,subprocess,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCENARIOS=['tc01_single','tc02_x1','tc03_fifo','tc04_head_on','tc05_obstacle','tc06_uwb_l1','tc06_uwb_l2','tc06_uwb_l3','tc06_uwb_bad','tc07_transport','tc08_heartbeat','tc10_exit_blocked','tc12_aging','fleet10']
def main():
    p=argparse.ArgumentParser();p.add_argument('--backend',choices=['mock','coppelia'],default='mock');p.add_argument('--seeds',nargs='+',type=int,default=[42]);p.add_argument('--scenarios',nargs='+',default=SCENARIOS);p.add_argument('--report');p.add_argument('--port',type=int,default=23000);a=p.parse_args();report=[]
    for scenario in a.scenarios:
        for seed in a.seeds:
            proc=subprocess.run([sys.executable,str(ROOT/'main.py'),'--backend',a.backend,'--scenario',scenario,'--seed',str(seed),'--port',str(a.port)],capture_output=True,text=True)
            try:
                data=json.loads(proc.stdout);report.append({'scenario':scenario,'seed':seed,'exit_code':proc.returncode,**data})
                print(f"{scenario} seed={seed}: {'PASS' if data['accepted'] else 'FAIL'} completed={data['tasks_completed']}/{data['tasks_total']} collisions={data['collision_count']} violations={data['reservation_violations']}",flush=True)
            except json.JSONDecodeError:
                report.append({'scenario':scenario,'seed':seed,'accepted':False,'exit_code':proc.returncode,'error':proc.stderr or proc.stdout});print(f'{scenario}: ERROR {proc.stderr[-1500:]}',flush=True)
    Path(a.report or ROOT/'results'/f'suite_{a.backend}.json').write_text(json.dumps(report,indent=2))
    return 0 if all(r['accepted'] for r in report) else 2
if __name__=='__main__':sys.exit(main())
