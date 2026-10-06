import math
class MecanumController:
    """X roller layout, wheel order FL FR RL RR; rad/s."""
    def __init__(self,radius,half_length,half_width):self.r=radius;self.k=half_length+half_width
    def wheels(self,vx,vy,wz):
        return [(vx-vy-self.k*wz)/self.r,(vx+vy+self.k*wz)/self.r,(vx+vy-self.k*wz)/self.r,(vx-vy+self.k*wz)/self.r]
    def body(self,w):
        a,b,c,d=w;return (self.r*(a+b+c+d)/4,self.r*(-a+b+c-d)/4,self.r*(-a+b-c+d)/(4*self.k))
    @staticmethod
    def world_to_body(vx,vy,yaw):return (math.cos(yaw)*vx+math.sin(yaw)*vy,-math.sin(yaw)*vx+math.cos(yaw)*vy)
