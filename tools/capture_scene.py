"""Render the actual CoppeliaSim overview sensor to a PNG (no synthetic mockup)."""
import sys,time,struct,zlib,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coppeliasim_zmqremoteapi_client import RemoteAPIClient
import zmq
ROOT=Path(__file__).resolve().parents[1]
def capture(port):
    c=RemoteAPIClient(host='127.0.0.1',port=port);c.socket.setsockopt(zmq.LINGER,0);c.socket.setsockopt(zmq.RCVTIMEO,15000);s=c.require('sim')
    s.loadScene(str(ROOT/'simulation/warehouse.ttt'));time.sleep(.3)
    cam=s.getObject('/Warehouse/Cameras/Overview');s.handleVisionSensor(cam)
    data,size=s.getVisionSensorImg(cam);w,h=size
    if isinstance(data,str):data=data.encode('latin1')
    rows=b''.join(b'\0'+data[y*w*3:(y+1)*w*3] for y in reversed(range(h)))
    def chunk(name,payload):
        tag=name.encode();return struct.pack('!I',len(payload))+tag+payload+struct.pack('!I',zlib.crc32(tag+payload)&0xffffffff)
    png=b'\x89PNG\r\n\x1a\n'+chunk('IHDR',struct.pack('!2I5B',w,h,8,2,0,0,0))+chunk('IDAT',zlib.compress(rows))+chunk('IEND',b'')
    path=ROOT/'docs/warehouse_overview.png';path.write_bytes(png);print(path)
if __name__=='__main__':capture(int(sys.argv[1]) if len(sys.argv)>1 else 23000)
