"""Seeded UWB measurement simulation; XY estimation never uses evaluator truth."""

import heapq
import math
import random

import numpy as np

from config.validation import validate_localization_config, require_number
from localization.ground_truth import Pose


class UWBSimulator:
    """Known tag height; yaw explicitly comes from simulator, never UWB."""

    def __init__(self, config, anchors, height, seed):
        """Validate geometry and initialize seeded simulation-time measurement delivery.

        Args:
            config: Localization mode/noise/delay/dropout/NLOS settings.
            anchors: At least three finite world [x_m, y_m, z_m] anchors of XY rank two.
            height: Known tag world height in meters.
            seed: Pseudorandom seed for reproducible measurements.

        Raises:
            ValueError: For unsupported settings, nonfinite/degenerate anchors or height.
        """

        validate_localization_config(config)
        require_number(height, 'tag_height_m')
        anchors_array = np.asarray(anchors, dtype=float)

        if (
            anchors_array.ndim != 2
            or anchors_array.shape[1] != 3
            or len(anchors_array) < 3
            or not np.isfinite(anchors_array).all()
        ):
            raise ValueError('Anchors must be finite XYZ vectors')
        if np.linalg.matrix_rank(anchors_array[1:, :2] - anchors_array[0, :2]) < 2:
            raise ValueError('Anchor XY geometry must have rank two')

        self.c = config
        self.anchors = np.array(anchors)
        self.height = height

        self.rng = random.Random(seed)
        self.queue = []

        self.last = None
        self.next_s = 0.0
        self.seq = 0

        for key in ['sigma_m', 'delay_s', 'update_s']:
            if config.get(key, 0) < 0:
                raise ValueError(f'Negative {key}')

    def multilaterate(self, ranges):
        """Estimate world XY and uncertainty from 3D ranges at known tag height.

        Args:
            ranges: One measured range in meters per configured anchor, in anchor order.

        Returns:
            (x_m, y_m, uncertainty_m) from linear least squares followed by five
            Gauss-Newton updates. Uncertainty combines geometry-scaled noise/residual.

        Raises:
            ValueError: For incompatible input array shapes.
            numpy.linalg.LinAlgError: If least-squares computation fails.
        """

        anchor_positions = self.anchors
        # Known tag height removes the vertical range term before solving the planar position.
        horizontal_range_squared_m2 = np.asarray(ranges) ** 2 - (anchor_positions[:, 2] - self.height) ** 2
        linear_system = 2 * (anchor_positions[1:, :2] - anchor_positions[0, :2])
        rhs = (
            (
                horizontal_range_squared_m2[0] - horizontal_range_squared_m2[1:]
                + np.sum(anchor_positions[1:, :2] ** 2, axis=1)
            )
            - np.sum(anchor_positions[0, :2] ** 2)
        )
        xy = np.linalg.lstsq(linear_system, rhs, rcond=None)[0]

        # Refine the planar solution against measured 3D ranges, without evaluator position
        # corrections.
        for _ in range(5):
            delta = xy - anchor_positions[:, :2]
            predicted_ranges_m = np.sqrt(np.sum(delta ** 2, axis=1) + (anchor_positions[:, 2] - self.height) ** 2)
            range_jacobian = delta / predicted_ranges_m[:, None]
            position_step_m = np.linalg.lstsq(range_jacobian, np.asarray(ranges) - predicted_ranges_m, rcond=None)[0]
            xy += position_step_m

        residual = float(np.sqrt(np.mean((predicted_ranges_m - np.asarray(ranges)) ** 2)))
        range_sigma_m = self.c.get('sigma_m', 0.03)
        uncertainty_m = (
            float(
                (
                    3 * range_sigma_m
                    * np.sqrt(np.trace(np.linalg.pinv(range_jacobian.T @ range_jacobian)))
                ),
            )
            + residual
        )

        return (float(xy[0]), float(xy[1]), uncertainty_m)

    def update(self, truth, now):
        """Generate and deliver measurements on the simulation clock.

        Args:
            truth: World [x_m, y_m, yaw_rad] sensor-generation input. XY truth is stored
                on Pose only for the independent evaluator; yaw is explicit simulator input.
            now: Current simulation timestamp in seconds.

        Returns:
            Latest delivered Pose, possibly stale/invalid. Before first delivery,
            returns an invalid placeholder. Does not correct an estimate from truth.
        """

        if now + 1e-08 >= self.next_s:
            self.next_s = now + self.c.get('update_s', 0.1)

            if self.rng.random() >= self.c.get('dropout', 0):
                range_sigma_m = self.c.get('sigma_m', 0.03)
                mode = self.c['mode']

                if mode == 'L1':
                    x = truth[0] + self.rng.gauss(0, range_sigma_m)
                    y = truth[1] + self.rng.gauss(0, range_sigma_m)
                    uncertainty_m = 3 * range_sigma_m
                else:
                    ranges = []

                    for index, anchor_position in enumerate(self.anchors):
                        range_m = (
                            math.sqrt(
                                (
                                    (
                                        (truth[0] - anchor_position[0]) ** 2
                                        + (truth[1] - anchor_position[1]) ** 2
                                    )
                                    + (self.height - anchor_position[2]) ** 2
                                ),
                            )
                            + self.rng.gauss(0, range_sigma_m)
                        )

                        if mode == 'L3':
                            if index == 0:
                                range_m += self.c.get('nlos_bias_m', 0)

                            if self.rng.random() < self.c.get('outlier_probability', 0):
                                range_m += self.c.get('outlier_m', 0)

                        ranges.append(range_m)

                    x, y, uncertainty_m = self.multilaterate(ranges)

                self.seq += 1
                delivery_sim_s = now + self.c.get('delay_s', 0)
                measurement_pose = Pose(
                    x,
                    y,
                    truth[2],
                    now,
                    delivery_sim_s,
                    mode,
                    uncertainty_m,
                    uncertainty_m <= self.c.get('max_uncertainty_m', 0.25),
                    truth[0],
                    truth[1],
                )
                heapq.heappush(self.queue, (delivery_sim_s, self.seq, measurement_pose))

        # Release delayed measurements by simulation delivery time, retaining their original
        # measurement age.
        while self.queue and self.queue[0][0] <= now + 1e-08:
            self.last = heapq.heappop(self.queue)[2]

        return self.last or Pose(0, 0, truth[2], 0, now, self.c['mode'], valid=False)
