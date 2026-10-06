from collections import deque
class TaskScheduler:
    def __init__(self,tasks):
        ids=[t['id'] for t in tasks]
        if len(ids)!=len(set(ids)):raise ValueError('Duplicate task IDs')
        self.queue=deque(tasks)
    def take(self,robot):
        for t in list(self.queue):
            if t.get('robot',robot)==robot:self.queue.remove(t);return t
        return None
