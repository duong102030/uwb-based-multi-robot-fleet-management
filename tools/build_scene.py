"""Reproducibly build the .ttt and .ttm using the installed simulator API."""

from pathlib import Path
import argparse
import json
import math
import sys

# Direct execution requires checkout imports before loading project helpers.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from numpy import array, cross, linalg, column_stack

from config.validation import load_json, validate_scene_configuration
from tools.simulator_client import open_simulator_client
from tools.simulator_paths import simulator_path

ROOT = Path(__file__).resolve().parents[1]


def build(port: int = 23000) -> None:
    """Replace the stopped scene and regenerate warehouse.ttt and amr.ttm.

    Args:
        port: Existing CoppeliaSim localhost RPC port.

    Raises:
        ValueError: If geometry/robot configuration fails preflight.
        RuntimeError: If simulation is running; no scene is closed in this case.
        Exception: RPC/file errors propagate after owned client cleanup.

    A successful build replaces generated assets and unsaved scene contents.
    It is not the code-only updater; use update_scene.py for Lua-only changes.
    """

    world = load_json(ROOT / 'config/warehouse.json')
    robot_config = load_json(ROOT / 'config/robots.json')
    validate_scene_configuration(world, robot_config, 10)

    with open_simulator_client(port) as client:
        sim = client.require('sim')

        if sim.getSimulationState() != sim.simulation_stopped:
            raise RuntimeError('Stop simulation before building')

        sim.closeScene()

        def dummy(name, parent=-1, pos=(0, 0, 0), size=0.04):
            """Create and parent one named world-frame dummy.

            Args:
                name: Scene object alias.
                parent: Parent handle; -1 denotes no parent.
                pos: World [x_m, y_m, z_m].
                size: Display size in meters.

            Returns:
                Created dummy handle; mutates the current generated scene.
            """

            h = sim.createDummy(size)
            sim.setObjectAlias(h, name)
            sim.setObjectParent(h, parent, True)
            sim.setObjectPosition(h, sim.handle_world, list(pos))
            return h

        def shape(name, size, pos, color, parent, solid=False, kind=None):
            """Create a named static primitive and set scene collision/sensor flags.

            Args:
                name: Scene alias.
                size: Primitive dimensions in meters.
                pos: World [x_m, y_m, z_m].
                color: RGB components in [0, 1].
                parent: Parent object handle.
                solid: Enable collision, measurement and detection properties.
                kind: Optional simulator primitive enum; defaults to cuboid.

            Returns:
                Created shape handle, owned by the current generated scene.
            """

            h = sim.createPrimitiveShape(kind or sim.primitiveshape_cuboid, size, 0)
            sim.setObjectAlias(h, name)
            sim.setObjectParent(h, parent, True)
            sim.setObjectPosition(h, sim.handle_world, pos)
            sim.setShapeColor(h, None, sim.colorcomponent_ambient_diffuse, color)
            sim.setObjectInt32Param(h, sim.shapeintparam_static, 1)
            sim.setObjectInt32Param(h, sim.shapeintparam_respondable, 1 if solid else 0)
            flags = (
                (
                    sim.objectspecialproperty_collidable + sim.objectspecialproperty_measurable
                    + sim.objectspecialproperty_detectable_all
                )
                if solid
                else 0
            )
            sim.setObjectSpecialProperty(h, flags)
            return h
        root = dummy('Warehouse')
        env = dummy('Environment', root)
        walls = dummy('Walls', env)
        racks = dummy('Racks', root)
        stations = dummy('Stations', root)
        traffic = dummy('Traffic', root)
        nav = dummy('Navigation', root)
        uwb = dummy('UWB', root)
        robots = dummy('Robots', root)
        cams = dummy('Cameras', root)
        warehouse_width_m, warehouse_height_m = world['size']
        wall_thickness_m = 0.12
        half_x_m, half_y_m = (warehouse_width_m / 2, warehouse_height_m / 2)
        shape(
            'Floor',
            [warehouse_width_m, warehouse_height_m, 0.1],
            [0, 0, -0.05],
            [0.12, 0.16, 0.2],
            env,
            True,
        )
        wall_specs = [
            (
                'North',
                [warehouse_width_m, wall_thickness_m, 0.8],
                [0, half_y_m + wall_thickness_m / 2, 0.4],
            ),
            (
                'South',
                [warehouse_width_m, wall_thickness_m, 0.8],
                [0, -half_y_m - wall_thickness_m / 2, 0.4],
            ),
            (
                'West',
                [wall_thickness_m, warehouse_height_m, 0.8],
                [-half_x_m - wall_thickness_m / 2, 0, 0.4],
            ),
            (
                'East',
                [wall_thickness_m, warehouse_height_m, 0.8],
                [half_x_m + wall_thickness_m / 2, 0, 0.4],
            ),
        ]

        for name, size, position in wall_specs:
            shape('Wall_' + name, size, position, [0.38, 0.45, 0.51], walls, True)

        for r in world['racks']:
            h = shape(r['id'], r['size'], [r['x'], r['y'], 1], [0.25, 0.33, 0.41], racks, True)

            for z in [0.35, 1, 1.65]:
                shape('Shelf', [4.06, 1.24, 0.07], [r['x'], r['y'], z], [0.83, 0.51, 0.18], h)

                for dx in [-1.4, 0, 1.4]:
                    shape('Cargo', [1, 0.8, 0.4], [r['x'] + dx, r['y'], z + 0.25], [0.6, 0.43, 0.27], h)

        for e in world['edges']:
            a, b = [world['nodes'][e[k]] for k in ['from', 'to']]
            dx, dy = (b['x'] - a['x'], b['y'] - a['y'])
            length = math.hypot(dx, dy)
            h = shape(
                'Lane_' + e['from'] + '_' + e['to'],
                [length, 0.055, 0.004],
                [(a['x'] + b['x']) / 2, (a['y'] + b['y']) / 2, 0.005],
                [0.4, 0.51, 0.55],
                traffic,
            )
            sim.setObjectOrientation(h, sim.handle_world, [0, 0, math.atan2(dy, dx)])

        for zone_id, zone in world['zones'].items():
            diameter_m = 2 * zone['half_size']
            shape(
                'ConflictZone_' + zone_id,
                [diameter_m, diameter_m, 0.005],
                [zone['x'], zone['y'], 0.008],
                [0.2, 0.8, 0.4],
                traffic,
            )

        for name, n in world['stations'].items():
            p = world['nodes'][n]
            shape(name, [0.8, 0.8, 0.006], [p['x'], p['y'], 0.012], [0.15, 0.55, 0.65], stations)

        for name, v in world['nodes'].items():
            dummy(name, nav, [v['x'], v['y'], 0.025], 0.06)

            if v.get('type', 'junction') == 'parking':
                shape(
                    'Parking_' + name,
                    [0.75, 0.65, 0.005],
                    [v['x'], v['y'], 0.012],
                    [0.25, 0.28, 0.32],
                    stations,
                )

        for i, a in enumerate(world['anchors'], 1):
            dummy(f'Anchor_{i:02}', uwb, a, 0.16)
            shape(
                'AnchorPole',
                [0.045, 0.045, a[2]],
                [a[0], a[1], a[2] / 2],
                [0.35, 0.8, 0.95],
                uwb,
            )

        # Remaining dimensions/colors preserve the authored kinematic scene geometry.
        palette = [[0.12, 0.75, 0.82], [1, 0.65, 0.16], [0.72, 0.38, 0.94]]

        for i in range(1, 11):
            pos = world['nodes'][f'Home_{i:02}']
            x, y = (pos['x'], pos['y'])
            body = shape(f'AMR_{i:02}', [0.6, 0.5, 0.22], [x, y, 0.2], palette[(i - 1) % 3], robots, True)
            sim.setModelProperty(body, 0)
            shape('Deck', [0.46, 0.38, 0.06], [x, y, 0.34], [0.75, 0.81, 0.83], body)
            dummy('UWB_Tag', body, [x, y, 0.36], 0.06)

            for name, dx, dy in [('FL', 0.23, 0.22), ('FR', 0.23, -0.22), ('RL', -0.23, 0.22), ('RR', -0.23, -0.22)]:
                j = sim.createJoint(sim.joint_revolute_subtype, sim.jointmode_kinematic, 0, [0.035, 0.04])
                sim.setObjectAlias(j, 'WheelJoint_' + name)
                sim.setObjectParent(j, body, True)
                sim.setObjectPosition(j, sim.handle_world, [x + dx, y + dy, 0.075])
                sim.setObjectOrientation(j, sim.handle_world, [math.pi / 2, 0, 0])
                wheel = shape(
                    'Wheel_' + name,
                    [0.15, 0.15, 0.055],
                    [x + dx, y + dy, 0.075],
                    [0.035, 0.045, 0.055],
                    j,
                    False,
                    sim.primitiveshape_cylinder,
                )
                sim.setObjectOrientation(wheel, sim.handle_world, [math.pi / 2, 0, 0])

                for k in range(8):
                    angle = k * math.pi / 4
                    roller = shape(
                        'Roller',
                        [0.035, 0.035, 0.08],
                        [x + dx + 0.065 * math.cos(angle), y + dy, 0.075 + 0.065 * math.sin(angle)],
                        [0.45, 0.5, 0.55],
                        j,
                        False,
                        sim.primitiveshape_cylinder,
                    )
                    sim.setObjectOrientation(roller, sim.handle_world, [math.pi / 4, 0, angle])

            for j in range(1, 5):
                angle = (j - 1) * math.pi / 2
                # Preserve the existing simulator positional sensor-parameter arrays.
                sensor = sim.createProximitySensor(
                    sim.proximitysensor_pyramid,
                    16,
                    1 + 4,
                    [16, 16, 1, 1, 0, 0, 0, 0],
                    [0, 1.5, 0.4, 0.3, 0.8, 0.5, 0, 0, 0, 0, 0, 0, 0.01, 0, 0],
                )
                sim.setObjectAlias(sensor, f'Sensor_{j}')
                sim.setObjectParent(sensor, body, True)
                sim.setObjectPosition(
                    sensor,
                    sim.handle_world,
                    [x + 0.33 * math.cos(angle), y + 0.33 * math.sin(angle), 0.2],
                )
                sim.setObjectOrientation(sensor, sim.handle_world, [0, math.pi / 2, angle])

            dummy(f'Estimate_{i}', uwb, [x, y, 0.05], 0.12)

            if i == 1:
                sim.saveModel(body, simulator_path(ROOT / 'simulation/models/amr.ttm'))

            if i > 3:
                sim.setModelProperty(body, sim.modelproperty_not_visible)

        # Park below the floor until FleetBridge sets the scenario radius in meters.
        shape(
            'Obstacle', [0.7, 0.7, 0.8], [0, 0, -5], [0.93, 0.2, 0.17],
            root, kind=sim.primitiveshape_cylinder,
        )
        script = sim.createScript(
            sim.scripttype_customizationscript,
            (ROOT / 'simulation/scripts/fleet_bridge.lua').read_text(encoding="utf-8"),
            0,
            'lua',
        )
        sim.setObjectAlias(script, 'FleetBridge')
        sim.setObjectParent(script, root, True)
        sim.initScript(script)
        # Saved overview sensor uses the original scene's orthographic setup.
        camera = sim.createVisionSensor(
            1 + 4,
            [1280, 800, 0, 0],
            [0.1, 40, 21, 0.15, 0, 0, 0.1, 0.14, 0.18, 0, 0],
        )
        sim.setObjectAlias(camera, 'Overview')
        sim.setObjectParent(camera, cams, True)
        sim.setObjectPosition(camera, sim.handle_world, [0, 0, 18])
        sim.setObjectOrientation(camera, sim.handle_world, [math.pi, 0, math.pi])
        view = sim.getObject('/DefaultCamera', {'noError': True})

        if view != -1:
            sim.setObjectPosition(view, sim.handle_world, [13, -16, 19])
            # Local camera Z points into the warehouse; normalize an orthogonal basis.
            z = array([-13, 16, -19], dtype=float)
            z /= linalg.norm(z)
            xx = cross([0, 0, 1], z)
            xx /= linalg.norm(xx)
            yy = cross(z, xx)
            mat = column_stack([xx, yy, z])
            m = []

            for row in range(3):
                m.extend([*mat[row], [13, -16, 19][row]])

            sim.setObjectMatrix(view, sim.handle_world, m)

        sim.setFloatParam(sim.floatparam_simulation_time_step, robot_config['dt_s'])
        sim.writeCustomStringData(root, 'warehouse_config', json.dumps(world))
        sim.saveScene(simulator_path(ROOT / 'simulation/warehouse.ttt'))
        print('Built simulation/warehouse.ttt and simulation/models/amr.ttm')

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--port', type=int, default=23000)
    build(p.parse_args().port)
