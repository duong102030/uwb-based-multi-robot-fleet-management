from dataclasses import dataclass
@dataclass
class Pose:
    x:float
    y:float
    yaw:float
    measured_s:float
    received_s:float
    source:str
    uncertainty_m:float=0.
    valid:bool=True
    truth_x:float|None=None
    truth_y:float|None=None
class GroundTruth:
    def update(self,truth,now):return Pose(*truth,now,now,'L0',truth_x=truth[0],truth_y=truth[1])
