"""Exercise live task submission + pause/resume against a running main process.

For CoppeliaSim, launch this tool inside tools/with_sim.py. Uses localhost only.
"""
import argparse
from http.client import HTTPException
import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--backend',choices=['mock','coppelia'],default='mock')
    parser.add_argument('--port',type=int,default=23000)
    parser.add_argument('--dashboard',type=int,default=18080)
    args=parser.parse_args()
    url=f'http://127.0.0.1:{args.dashboard}'
    proc=subprocess.Popen([sys.executable,str(ROOT/'main.py'),'--backend',args.backend,'--scenario','interactive',
                           '--duration','120','--port',str(args.port),'--dashboard',str(args.dashboard)],
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,cwd=ROOT)
    deadline=time.monotonic()+180
    def state():
        with urllib.request.urlopen(url+'/api/state',timeout=2) as response:return json.load(response)
    def post(path,body):
        request=urllib.request.Request(url+path,json.dumps(body).encode(),{'Content-Type':'application/json'})
        with urllib.request.urlopen(request,timeout=2) as response:
            assert response.status==202
            return json.load(response)['command_id']
    try:
        while True:
            if proc.poll() is not None:raise RuntimeError('Controller exited before dashboard ready')
            if time.monotonic()>deadline:raise TimeoutError('Dashboard startup deadline')
            try:
                s=state()
                if s.get('control_enabled'):break
            except (OSError,HTTPException):pass
            time.sleep(.02)
        jobs=[]
        for i,station in enumerate(['Pickup_A','Pickup_B','Station_C'],1):
            jobs.append(post('/api/tasks',{'id':f'HTTP-{i}','robot':f'AMR_{i:02}','stops':[station],'payload_kg':1000 if i==1 else 0}))
        pause=None;resume=None;paused_phase=None;resumed=False;applied=False
        while proc.poll() is None:
            if time.monotonic()>deadline:raise TimeoutError('Interactive test deadline')
            try:s=state()
            except (OSError,HTTPException):
                if proc.poll() is None:time.sleep(.02)
                continue
            if s.get('fault'):raise RuntimeError(s['fault'])
            receipts=s.get('commands',{})
            if any(receipts.get(cid,{}).get('status')=='REJECTED' for cid in jobs):raise RuntimeError('Task rejected')
            applied=applied or all(receipts.get(cid,{}).get('status')=='APPLIED' for cid in jobs)
            if pause is None and applied and any(r['speed_mps']>.1 for r in s['robots'].values()):
                pause=post('/api/pause',{'paused':True})
            if pause and resume is None and receipts.get(pause,{}).get('status')=='APPLIED' and s['time_scale']<=1e-8:
                paused_phase=s['phase_s'];resume=post('/api/pause',{'paused':False})
            if resume and receipts.get(resume,{}).get('status')=='APPLIED' and s['phase_s']>paused_phase+.1:resumed=True
            time.sleep(.02)
        stdout,stderr=proc.communicate(timeout=5)
        if proc.returncode:raise RuntimeError(stderr or stdout)
        metrics=json.loads(stdout[stdout.index('{'):])
        accepted=metrics['accepted'] and metrics['tasks_completed']==3 and applied and resumed
        report={'accepted':accepted,'backend':args.backend,'http_tasks_applied':applied,'pause_resume_verified':resumed,'paused_phase_s':paused_phase,'metrics':metrics}
        (ROOT/f'results/parallel_interactive_{args.backend}.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report,indent=2))
        return 0 if accepted else 2
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.communicate(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.communicate()


if __name__=='__main__':sys.exit(main())
