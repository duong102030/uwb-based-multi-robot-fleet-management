"""Pose boundary records and explicitly selected L0 truth localization."""

from dataclasses import dataclass


@dataclass
class Pose:
    """Represent an estimate in the warehouse world frame and simulation clock.

    Attributes:
        x, y: Estimated world coordinates in meters.
        yaw: Heading in radians; current UWB modes obtain yaw from the simulator.
        measured_s, received_s: Measurement and receipt simulation timestamps.
        source: Selected localization mode or INVALID display snapshot label.
        uncertainty_m: Nonnegative position uncertainty radius in meters.
        valid: Estimator validity; numerical validation is checked separately.
        truth_x, truth_y: Optional measurement-time evaluator reference in meters.
            Navigation must not use these fields to correct an estimate.
    """

    x: float
    y: float
    yaw: float
    measured_s: float
    received_s: float
    source: str
    uncertainty_m: float = 0.
    valid: bool = True
    truth_x: float | None = None
    truth_y: float | None = None


class GroundTruth:
    """Provide L0 pose feedback only when the scenario explicitly selects L0."""

    def update(self, truth: list | tuple, now: float) -> Pose:
        """Wrap simulator truth as a fresh L0 estimate.

        Args:
            truth: World [x_m, y_m, yaw_rad] from the validated adapter snapshot.
            now: Measurement/receipt time in simulation seconds.

        Returns:
            A valid zero-uncertainty L0 pose with evaluator reference coordinates.
        """

        return Pose(*truth, now, now, 'L0', truth_x=truth[0], truth_y=truth[1])
