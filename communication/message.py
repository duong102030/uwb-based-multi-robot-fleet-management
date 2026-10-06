from dataclasses import dataclass,field
@dataclass(frozen=True)
class Message:
    type:str
    robot_id:str
    sequence:int
    timestamp_sim_s:float
    payload:dict=field(default_factory=dict)
    def __post_init__(self):
        if self.sequence<0 or self.timestamp_sim_s<0:raise ValueError('Invalid sequence/time')
