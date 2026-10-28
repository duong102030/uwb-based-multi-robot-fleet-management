import math
from robot.safety_controller import circle_rect_clearance
def clearance(pose,radius,world,others,obstacle=None):
    x,y=pose[:2]
    values=[9-abs(x)-radius,6-abs(y)-radius]
    values += [circle_rect_clearance(x,y,radius,r) for r in world['racks']]
    values += [math.hypot(x-p[0],y-p[1])-2*radius for p in others]
    if obstacle:values.append(math.hypot(x-obstacle['x'],y-obstacle['y'])-radius-obstacle['radius_m'])
    return min(values)
def directional_clearance(pose,command,radius,world,others,obstacle=None):
    speed=math.hypot(command[0],command[1])
    if speed<1e-9:return 99.
    # Independent local sensor oracle in mock; simulator also reads physical proximity sensors.
    ux,uy=command[0]/speed,command[1]/speed
    for i in range(201):
        d=i*.04
        if clearance((pose[0]+ux*d,pose[1]+uy*d),radius,world,others,obstacle)<=0:return max(0,d-.04)
    return 8.0
