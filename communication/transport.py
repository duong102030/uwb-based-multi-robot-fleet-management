import heapq,random
from communication.message import Message
class Transport:
    def __init__(self,config,seed):
        self.rng=random.Random(seed);self.delay=config.get('delay_s',0);self.loss=config.get('loss',0);self.duplicate=config.get('duplicate',0);self.heap=[];self.seq=0;self.counter=0
        if self.delay<0 or not 0<=self.loss<=1 or not 0<=self.duplicate<=1:raise ValueError('Invalid transport impairment')
    def send(self,kind,robot,now,**payload):
        self.seq+=1;m=Message(kind,robot,self.seq,now,payload)
        if self.rng.random()<self.loss:return
        self._enqueue(m,now+self.delay)
        if self.rng.random()<self.duplicate:self._enqueue(m,now+self.delay+.1)
    def _enqueue(self,m,at):
        self.counter+=1;heapq.heappush(self.heap,(at,m.sequence,self.counter,m))
    def receive(self,now):
        result=[]
        while self.heap and self.heap[0][0]<=now+1e-8:result.append(heapq.heappop(self.heap)[3])
        return result
