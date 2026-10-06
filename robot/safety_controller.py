import math
def circle_rect_clearance(x,y,r,box):
    dx=max(abs(x-box['x'])-box['size'][0]/2,0);dy=max(abs(y-box['y'])-box['size'][1]/2,0)
    return math.hypot(dx,dy)-r
class SafetyController:
    def __init__(self,config):self.c=config
    def check(self,pose,now,command,clearance,valid_grant):
        if not pose.valid or now-pose.measured_s>self.c['localization_timeout_s']:return 'LOCALIZATION_STALE'
        if not valid_grant:return 'NO_VALID_GRANT'
        speed=math.hypot(command[0],command[1]);stopping=speed*speed/(2*self.c['acceleration_mps2'])+speed*self.c['dt_s']+self.c['safety_margin_m']
        if speed>0 and clearance<stopping:return 'OBSTACLE'
        return None
