"""Conservative stationary-obstacle ACC; no subtraction of leader braking distance."""
import math
from robot.motion_profile import safe_speed, stopping_distance


class AdaptiveCruise:
    def __init__(self,config):self.c=config

    def evaluate(self,robot,direction,poses,velocities,limits,now,local_gap):
        speed=math.hypot(*velocities.get(robot,(0.,0.)))
        reaction=self.c.get('reaction_time_s',.25)
        margin=self.c['safety_margin_m']
        own=poses[robot]
        gap=local_gap;leader=None;closing=0.
        norm=math.hypot(*direction)
        if norm>1e-9:
            ux,uy=direction[0]/norm,direction[1]/norm
            for other,p in poses.items():
                if other==robot:continue
                dx,dy=p.x-own.x,p.y-own.y
                along=dx*ux+dy*uy;side=abs(dx*uy-dy*ux)
                width=2*self.c['radius_m']+own.uncertainty_m+p.uncertainty_m
                if along<=0 or side>=width:continue
                # Circle intersection with a swept corridor, not centre distance alone.
                clearance=along-math.sqrt(max(0.,width*width-side*side))
                clearance-=speed*max(0.,now-p.measured_s)
                if clearance<gap:
                    gap=clearance;leader=other
                    other_v=velocities.get(other,(0.,0.))
                    closing=speed-(other_v[0]*ux+other_v[1]*uy)
        margin+=own.uncertainty_m
        limit=safe_speed(gap,limits['brake'],reaction,margin)
        headway=self.c.get('time_headway_s',.8)
        if leader:limit=min(limit,max(0.,(gap-margin)/headway))
        return {'speed_limit_mps':limit,'gap_m':gap,'leader':leader,'closing_speed_mps':closing,
                'd_safety_m':stopping_distance(speed,limits['brake'],reaction,margin)}
