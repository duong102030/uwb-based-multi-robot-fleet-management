-- Kinematic bridge for CoppeliaSim 4.10. Python exclusively owns stepping.
-- RPC arrays use {x_m, y_m, yaw_rad} and {vx_mps, vy_mps, yaw_rate_radps}.
local sim = require('sim')
local ui = nil
local panel = nil
local robots = {}
local commands = {}
-- Sentinel predates any simulation tick, so startup/reset commands are stale.
local INITIAL_COMMAND_TIMESTAMP_S = -100
local received = INITIAL_COMMAND_TIMESTAMP_S
local settings = {
    dt_s = 0.05, command_timeout_s = 0.3,
    half_length_m = 0.23, half_width_m = 0.22, wheel_radius_m = 0.075
}
local robot_count = 3
local zone_handles = {}
local paths = {}
local WHEEL_ORDER = {'FL', 'FR', 'RL', 'RR'}
local ZONE_IDS = {'X1', 'X2'}
local SCENE_CAPACITY = 10

-- Release only resources owned by this script before configure/reset/cleanup.
local function clear_robot_resources()
    for _, robot in pairs(robots) do
        sim.destroyCollection(robot.collection)
    end
    for _, drawing in pairs(paths) do
        sim.removeDrawingObject(drawing)
    end
    robots = {}
    paths = {}
end

-- configure(count, config): activate count models and set SI timing/geometry.
-- Repeated calls replace collections/drawings; inactive robots receive no commands.
function configure(count, config)
    clear_robot_resources()
    robot_count = count
    settings = config
    commands = {}
    received = INITIAL_COMMAND_TIMESTAMP_S
    sim.setFloatParam(sim.floatparam_simulation_time_step, config.dt_s)
    for index = 1, SCENE_CAPACITY do
        local robot_id = string.format('AMR_%02d', index)
        local robot_path = '/Warehouse/Robots/' .. robot_id
        local handle = sim.getObject(robot_path)
        sim.setModelProperty(handle, index <= count and 0 or sim.modelproperty_not_visible)
        local estimate = sim.getObject('/Warehouse/UWB/Estimate_' .. index)
        sim.setObjectInt32Param(estimate, sim.objintparam_visibility_layer, index <= count and 1 or 0)
        if index <= count then
            local sensors = {}
            for sensor_index = 1, 4 do
                sensors[sensor_index] = sim.getObject(robot_path .. '/Sensor_' .. sensor_index)
            end
            local wheels = {}
            for _, wheel_name in ipairs(WHEEL_ORDER) do
                wheels[#wheels + 1] = sim.getObject(robot_path .. '/WheelJoint_' .. wheel_name)
            end
            local collection = sim.createCollection(0)
            sim.addItemToCollection(collection, sim.handle_tree, sim.getObject('/Warehouse/Racks'), 0)
            sim.addItemToCollection(collection, sim.handle_tree, sim.getObject('/Warehouse/Environment/Walls'), 0)
            sim.addItemToCollection(collection, sim.handle_single, sim.getObject('/Warehouse/Obstacle'), 0)
            for peer_index = 1, count do
                if peer_index ~= index then
                    local peer_path = '/Warehouse/Robots/' .. string.format('AMR_%02d', peer_index)
                    sim.addItemToCollection(collection, sim.handle_single, sim.getObject(peer_path), 0)
                end
            end
            robots[robot_id] = {
                handle = handle, sensors = sensors, wheels = wheels,
                collection = collection, estimate = estimate
            }
            paths[robot_id] = sim.addDrawingObject(sim.drawing_lines, 2, 0, -1, 5000, {0.2, 0.8, 0.9})
        end
    end
    for _, zone_id in ipairs(ZONE_IDS) do
        zone_handles[zone_id] = sim.getObject('/Warehouse/Traffic/ConflictZone_' .. zone_id)
    end
end

-- Initialize owned collections/drawings and the panel before accepting bridge RPCs.
function sysCall_init()
    configure(robot_count, settings)
    -- Bind the UI dependency at the panel's simulator initialization lifecycle.
    ui = require('simUI')
    panel = ui.create('<ui title="Warehouse Fleet — Python controller" closeable="false" resizable="true" placement="absolute" position="30,80"><label text="Run: python main.py --backend coppelia" id="1"/><label text="Waiting for Fleet Manager" id="2"/><label text="X1 / X2" id="3"/></ui>')
end

-- snapshot(): return simulation seconds, world poses, sensor distances and contacts.
-- Python decodes the Lua one-based pose/sensor arrays into zero-based sequences.
function snapshot()
    local output = {time = sim.getSimulationTime(), robots = {}, collisions = {}}
    for robot_id, robot in pairs(robots) do
        local position = sim.getObjectPosition(robot.handle, sim.handle_world)
        local orientation = sim.getObjectOrientation(robot.handle, sim.handle_world)
        local distances = {}
        for index, sensor in ipairs(robot.sensors) do
            local result, distance = sim.checkProximitySensor(sensor, robot.collection)
            distances[index] = result > 0 and distance or 99
        end
        output.robots[robot_id] = {pose = {position[1], position[2], orientation[3]}, sensors = distances}
        local collided, pair = sim.checkCollision(robot.handle, robot.collection)
        if collided > 0 then
            output.collisions[#output.collisions + 1] = {robot_id, sim.getObjectAlias(pair[2], 1)}
        end
    end
    return output
end

-- apply: replace world-velocity commands and comparison estimates for the next step.
-- Missing robot commands mean zero. Reject malformed commands before any update.
function apply(next_commands, status, zones, estimates)
    for _, command in pairs(next_commands) do
        for index = 1, 3 do
            local value = command[index]
            if type(value) ~= 'number' or value ~= value or math.abs(value) == math.huge then
                error('Motion commands must contain finite world velocities')
            end
        end
    end
    commands = next_commands
    received = sim.getSimulationTime()
    local text = ''
    for index = 1, robot_count do
        local robot_id = string.format('AMR_%02d', index)
        text = text .. robot_id .. '  ' .. (status[robot_id] or '') .. '\n'
        if estimates[robot_id] then
            local estimate = estimates[robot_id]
            sim.setObjectPosition(robots[robot_id].estimate, sim.handle_world, {estimate[1], estimate[2], 0.05})
        end
    end
    if panel then
        ui.setLabelText(panel, 2, text)
        local zone_text = ''
        local colors = {
            FREE = {0.2, 0.8, 0.4}, RESERVED = {1, 0.7, 0.15},
            OCCUPIED = {0.95, 0.2, 0.2}, BLOCKED = {0.35, 0.35, 0.4}
        }
        for _, zone_id in ipairs(ZONE_IDS) do
            local state = zones[zone_id] and zones[zone_id].state or 'FREE'
            local owner = zones[zone_id] and zones[zone_id].owner or '-'
            sim.setShapeColor(zone_handles[zone_id], nil, sim.colorcomponent_ambient_diffuse, colors[state])
            zone_text = zone_text .. zone_id .. ': ' .. state .. ' / ' .. owner .. '   '
        end
        ui.setLabelText(panel, 3, zone_text)
    end
end

-- Place a vertical cylinder with the scenario's XY radius (meters).
-- Rescale the existing shape so native sensor/collision collections retain its handle.
function obstacle(spec)
    local handle = sim.getObject('/Warehouse/Obstacle')
    if spec.x then
        local radius_m = spec.radius_m
        if type(radius_m) ~= 'number' or not (radius_m > 0 and radius_m < math.huge) then
            error('Obstacle radius_m must be positive and finite')
        end
        local _, shape_type, dimensions = sim.getShapeGeomInfo(handle)
        if shape_type ~= sim.primitiveshape_cylinder then
            error('Saved Warehouse/Obstacle must be a vertical cylinder')
        end
        local radial_scale = 2 * radius_m / dimensions[1]
        sim.scaleObject(handle, radial_scale, radial_scale, 1, 0)
        sim.setObjectPosition(handle, sim.handle_world, {spec.x, spec.y, dimensions[3] / 2})
        sim.setObjectSpecialProperty(handle, sim.objectspecialproperty_collidable + sim.objectspecialproperty_measurable + sim.objectspecialproperty_detectable_all)
    else
        sim.setObjectPosition(handle, sim.handle_world, {0, 0, -5})
        sim.setObjectSpecialProperty(handle, 0)
    end
end

function sysCall_actuation()
    local step_s = sim.getSimulationTimeStep()
    -- Simulation age follows actuation even when wall-clock execution is paused.
    local is_fresh = sim.getSimulationTime() - received <= settings.command_timeout_s
    for robot_id, robot in pairs(robots) do
        local command = is_fresh and commands[robot_id] or {0, 0, 0}
        command = command or {0, 0, 0}
        local position = sim.getObjectPosition(robot.handle, sim.handle_world)
        local orientation = sim.getObjectOrientation(robot.handle, sim.handle_world)
        local next_position = {
            position[1] + command[1] * step_s,
            position[2] + command[2] * step_s, position[3]
        }
        sim.setObjectPosition(robot.handle, sim.handle_world, next_position)
        sim.setObjectOrientation(robot.handle, sim.handle_world, {0, 0, orientation[3] + command[3] * step_s})
        -- World→body rotation, X-roller mecanum order FL, FR, RL, RR.
        local body_vx = math.cos(orientation[3]) * command[1] + math.sin(orientation[3]) * command[2]
        local body_vy = -math.sin(orientation[3]) * command[1] + math.cos(orientation[3]) * command[2]
        local wheel_offset_m = settings.half_length_m + settings.half_width_m
        local yaw_term = wheel_offset_m * command[3]
        local wheel_rates = {
            (body_vx - body_vy - yaw_term) / settings.wheel_radius_m,
            (body_vx + body_vy + yaw_term) / settings.wheel_radius_m,
            (body_vx + body_vy - yaw_term) / settings.wheel_radius_m,
            (body_vx - body_vy + yaw_term) / settings.wheel_radius_m
        }
        for index, wheel in ipairs(robot.wheels) do
            sim.setJointPosition(wheel, sim.getJointPosition(wheel) + wheel_rates[index] * step_s)
        end
        if paths[robot_id] and (command[1] ~= 0 or command[2] ~= 0) then
            sim.addDrawingObjectItem(paths[robot_id], {
                position[1], position[2], 0.025, next_position[1], next_position[2], 0.025
            })
        end
    end
end

-- Release only this script's panel, collections and drawing handles at teardown.
function sysCall_cleanup()
    if panel then
        ui.destroy(panel)
        panel = nil
    end
    clear_robot_resources()
    commands = {}
end

-- No idle stepping or motion: main.py exclusively owns simulation advancement.
function sysCall_nonSimulation()
end

-- Clear prior-run commands and reset their simulation-time freshness sentinel.
function sysCall_beforeSimulation()
    commands = {}
    received = INITIAL_COMMAND_TIMESTAMP_S
end
