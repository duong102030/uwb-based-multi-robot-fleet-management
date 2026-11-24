"""Simulation-thread task queue; selection preserves order among eligible tasks."""

from collections import deque


class TaskScheduler:
    """Own pending tasks; RobotAgent owns a task after take removes it."""

    def __init__(self, tasks: list[dict]) -> None:
        """Copy tasks into a deque, rejecting duplicate IDs.

        Args:
            tasks: Task dictionaries with unique id and optional robot assignment.

        Raises:
            ValueError: If task IDs are duplicated.
        """

        task_ids = [task['id'] for task in tasks]

        if len(task_ids) != len(set(task_ids)):
            raise ValueError('Duplicate task IDs')

        self.queue = deque(tasks)

    def take(self, robot: str) -> dict | None:
        """Remove the oldest task eligible for this robot.

        Args:
            robot: Active robot ID; an unassigned task is eligible for any robot.

        Returns:
            The original task dictionary, or None if no pending task is eligible.
        """

        for task in list(self.queue):
            if task.get('robot') in (None, robot):
                self.queue.remove(task)
                return task

        return None
