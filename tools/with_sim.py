"""Launch an isolated simulator instance for a command, then close that instance."""
import argparse,os,subprocess,time,socket,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DEFAULT='/home/rsc/Documents/Work_for_self/download/CoppeliaSim_Edu_V4_10_0_rev0_Ubuntu24_04'
def main():
    p=argparse.ArgumentParser();p.add_argument('--sim-dir',default=os.environ.get('COPPELIASIM_ROOT',DEFAULT));p.add_argument('--port',type=int,default=23000);p.add_argument('--gui',action='store_true',default=True,help='GUI mode (validated default on this installation)');p.add_argument('command',nargs=argparse.REMAINDER)
    a=p.parse_args();cmd=a.command
    if cmd and cmd[0]=='--':cmd=cmd[1:]
    if not cmd:p.error('Provide command after --')
    try:
        with socket.create_connection(('127.0.0.1',a.port),timeout=.2):raise RuntimeError(f'Port {a.port} already in use; use a separate port')
    except (ConnectionRefusedError,TimeoutError):pass
    (ROOT/'results').mkdir(exist_ok=True)
    with (ROOT/f'results/simulator_{a.port}.log').open('w') as log:
        env=os.environ.copy();env['PATH']=str(ROOT/'.venv/bin')+os.pathsep+env['PATH']
        proc=subprocess.Popen([str(Path(a.sim_dir)/'coppeliaSim.sh'),f'-GzmqRemoteApi.rpcPort={a.port}',f'-GdefaultPython={sys.executable}','-GpreferredSandboxLang=lua','-GzmqRemoteApi.verbose=0'],cwd=a.sim_dir,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            for _ in range(150):
                if proc.poll() is not None:raise RuntimeError(f'Simulator exited: see results/simulator_{a.port}.log')
                try:
                    with socket.create_connection(('127.0.0.1',a.port),timeout=.2):break
                except (ConnectionRefusedError,TimeoutError):time.sleep(.2)
            else:raise RuntimeError('Simulator did not start in 30s')
            return subprocess.call(cmd,cwd=ROOT,env=env)
        finally:
            import signal
            try:os.killpg(proc.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            deadline=time.monotonic()+5
            while time.monotonic()<deadline:
                proc.poll()  # Reap wrapper; the simulator child may still be alive.
                try:os.killpg(proc.pid,0)
                except ProcessLookupError:break
                time.sleep(.05)
            else:
                try:os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:pass
            proc.wait()
if __name__=='__main__':sys.exit(main())
