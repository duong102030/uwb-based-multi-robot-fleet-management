import json,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
class Dashboard:
    def __init__(self,port):
        self.lock=threading.Lock();self.data={};dashboard=self
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path=='/api/state':
                    with dashboard.lock:body=json.dumps(dashboard.data).encode()
                    content='application/json'
                elif self.path=='/':
                    body=(Path(__file__).resolve().parents[1]/'dashboard/index.html').read_bytes();content='text/html; charset=utf-8'
                else:self.send_error(404);return
                self.send_response(200);self.send_header('Content-Type',content);self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
            def log_message(self,*args):pass
        self.server=ThreadingHTTPServer(('127.0.0.1',port),Handler);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        print(f'Dashboard: http://127.0.0.1:{port}',flush=True)
    def update(self,now,truth,fleet,zones,world):
        with self.lock:self.data={'time_s':now,'robots':{r:{'pose':p,'state':fleet.agents[r].status.state,'safety':fleet.agents[r].status.safety_stop,'task':fleet.agents[r].status.task_id,'waiting_s':fleet.agents[r].wait_s} for r,p in truth.items()},'zones':zones,'warehouse':world,'completed':len(fleet.completed),'total':len(fleet.s['tasks'])}
    def close(self):self.server.shutdown();self.server.server_close()
