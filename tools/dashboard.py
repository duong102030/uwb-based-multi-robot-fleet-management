"""Local dashboard; HTTP threads enqueue commands, simulation thread owns fleet state."""
import json
import math
import queue
import threading
import uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


class Dashboard:
    def __init__(self,port):
        self.lock=threading.Lock();self.data={};self.commands=queue.Queue(maxsize=128);self.receipts={};dashboard=self
        class Handler(BaseHTTPRequestHandler):
            def reply(self,status,body):
                body=json.dumps(body,allow_nan=False).encode()
                self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
            def do_GET(self):
                if self.path=='/api/state':
                    with dashboard.lock:body={**dashboard.data,'commands':dict(dashboard.receipts)}
                    self.reply(200,body)
                elif self.path=='/':
                    body=(Path(__file__).resolve().parents[1]/'dashboard/index.html').read_bytes()
                    self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
                else:self.send_error(404)
            def do_POST(self):
                if self.path not in ('/api/tasks','/api/pause'):self.reply(404,{'error':'Unknown endpoint'});return
                origin=self.headers.get('Origin')
                if origin and urlsplit(origin).netloc!=self.headers.get('Host'):
                    self.reply(403,{'error':'Cross-origin command rejected'});return
                if self.headers.get('Content-Type','').split(';')[0]!='application/json':
                    self.reply(415,{'error':'Use application/json'});return
                try:
                    length=int(self.headers.get('Content-Length','0'))
                    if not 0<length<=8192:raise ValueError('Command body must be 1–8192 bytes')
                    body=json.loads(self.rfile.read(length))
                    if not isinstance(body,dict):raise ValueError('Command must be an object')
                    if self.path=='/api/pause' and type(body.get('paused')) is not bool:raise ValueError('paused must be boolean')
                    with dashboard.lock:
                        if not dashboard.data.get('control_enabled'):raise ValueError('Use a timed coordination scenario')
                    cid=uuid.uuid4().hex
                    with dashboard.lock:
                        if len(dashboard.receipts)>=256:dashboard.receipts.pop(next(iter(dashboard.receipts)))
                        dashboard.receipts[cid]={'status':'QUEUED'}
                    try:dashboard.commands.put_nowait((cid,self.path,body))
                    except queue.Full:
                        with dashboard.lock:dashboard.receipts.pop(cid,None)
                        self.reply(429,{'error':'Command queue full'});return
                    self.reply(202,{'command_id':cid,'status':'QUEUED'})
                except (ValueError,TypeError,UnicodeError) as error:self.reply(400,{'error':str(error)})
            def log_message(self,*args):pass
        self.server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        print(f'Dashboard: http://127.0.0.1:{self.server.server_port}',flush=True)

    def drain(self,fleet):
        for _ in range(128):
            try:cid,path,body=self.commands.get_nowait()
            except queue.Empty:break
            try:
                if not hasattr(fleet,'submit'):raise ValueError('Live control requires timed coordination')
                if path=='/api/tasks':result=fleet.submit(body)
                else:fleet.set_paused(body['paused']);result={'paused':body['paused']}
                receipt={'status':'APPLIED','result':result}
            except (ValueError,KeyError,TypeError) as error:receipt={'status':'REJECTED','error':str(error)}
            with self.lock:self.receipts[cid]=receipt

    def update(self,now,truth,fleet,zones,world):
        robots={}
        for r,a in fleet.agents.items():
            p=fleet.poses[r];velocity=getattr(fleet,'velocities',{}).get(r,a.nav.velocity)
            robots[r]={'pose':[p.x,p.y,p.yaw],'ground_truth':truth[r],
                       'source':p.source,'age_s':max(0.,now-p.measured_s),'valid':p.valid,'uncertainty_m':p.uncertainty_m,
                       'velocity':velocity,'speed_mps':math.hypot(*velocity),'payload_kg':(a.task or {}).get('payload_kg',0),
                       'state':a.status.state,'safety':a.status.safety_stop,'task':a.status.task_id,'waiting_s':a.wait_s,
                       'route':a.route,'cruise':getattr(fleet,'cruise',{}).get(r,{})}
        with self.lock:
            self.data={'time_s':now,'phase_s':getattr(fleet,'observation_phase',now),'time_scale':getattr(fleet,'scale',1),
                       'paused':getattr(fleet,'paused',False),'fault':getattr(fleet,'fault_reason',None),
                       'control_enabled':hasattr(fleet,'submit'),'robots':robots,'zones':zones,'warehouse':world,
                       'completed':len(fleet.completed),'total':len(fleet.s['tasks']),
                       'queue':list(fleet.scheduler.queue)}

    def close(self):self.server.shutdown();self.server.server_close();self.thread.join(timeout=2)
