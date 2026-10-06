from dataclasses import dataclass
@dataclass
class RobotStatus:
    robot_id:str
    home:str
    state:str='IDLE'
    task_id:str|None=None
    heartbeat_s:float=0.
    safety_stop:str|None=None
