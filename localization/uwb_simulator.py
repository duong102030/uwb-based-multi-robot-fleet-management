import math,random,heapq
import numpy as np
from localization.ground_truth import Pose
class UWBSimulator:
    """Known tag height; yaw explicitly comes from simulator, never UWB."""
    def __init__(self,config,anchors,height,seed):
        self.c=config;self.anchors=np.array(anchors);self.height=height;self.rng=random.Random(seed);self.queue=[];self.last=None;self.next_s=0.;self.seq=0
        for key in ['sigma_m','delay_s','update_s']:
            if config.get(key,0)<0:raise ValueError(f'Negative {key}')
    def multilaterate(self,ranges):
        a=self.anchors;horizontal=np.asarray(ranges)**2-(a[:,2]-self.height)**2
        mat=2*(a[1:,:2]-a[0,:2]);rhs=horizontal[0]-horizontal[1:]+np.sum(a[1:,:2]**2,axis=1)-np.sum(a[0,:2]**2)
        xy=np.linalg.lstsq(mat,rhs,rcond=None)[0]
        for _ in range(5):
            delta=xy-a[:,:2];pred=np.sqrt(np.sum(delta**2,axis=1)+(a[:,2]-self.height)**2);jac=delta/pred[:,None]
            step=np.linalg.lstsq(jac,np.asarray(ranges)-pred,rcond=None)[0];xy+=step
        residual=float(np.sqrt(np.mean((pred-np.asarray(ranges))**2)))
        sigma=self.c.get('sigma_m',.03);uncertainty=float(3*sigma*np.sqrt(np.trace(np.linalg.pinv(jac.T@jac))))+residual
        return float(xy[0]),float(xy[1]),uncertainty
    def update(self,truth,now):
        if now+1e-8>=self.next_s:
            self.next_s=now+self.c.get('update_s',.1)
            if self.rng.random()>=self.c.get('dropout',0):
                sigma=self.c.get('sigma_m',.03);mode=self.c['mode']
                if mode=='L1':x=truth[0]+self.rng.gauss(0,sigma);y=truth[1]+self.rng.gauss(0,sigma);uncertainty=3*sigma
                else:
                    ranges=[]
                    for index,a in enumerate(self.anchors):
                        d=math.sqrt((truth[0]-a[0])**2+(truth[1]-a[1])**2+(self.height-a[2])**2)+self.rng.gauss(0,sigma)
                        if mode=='L3':
                            if index==0:d+=self.c.get('nlos_bias_m',0)
                            if self.rng.random()<self.c.get('outlier_probability',0):d+=self.c.get('outlier_m',0)
                        ranges.append(d)
                    x,y,uncertainty=self.multilaterate(ranges)
                self.seq+=1;at=now+self.c.get('delay_s',0)
                p=Pose(x,y,truth[2],now,at,mode,uncertainty,uncertainty<=self.c.get('max_uncertainty_m',.25),truth[0],truth[1])
                heapq.heappush(self.queue,(at,self.seq,p))
        while self.queue and self.queue[0][0]<=now+1e-8:self.last=heapq.heappop(self.queue)[2]
        return self.last or Pose(0,0,truth[2],0,now,self.c['mode'],valid=False)
